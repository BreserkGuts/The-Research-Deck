"""Live provider adapters for Finnhub (market & news), FRED (macro), and Gemini (synthesis)."""

from __future__ import annotations

import asyncio
import json
import logging
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import ProviderNotConfiguredError, UnsupportedTickerError
from app.core.logging import redact_secrets
from app.domain.macro.regime import (
    enforce_macro_separation,
    infer_macro_regime_deterministic,
    validate_and_sanitize_model_regime_output,
)
from app.prompts.macro import (
    MACRO_SYSTEM_PROMPT,
    SYNTHESIS_MACRO_BOUNDARY_RULE,
    build_macro_regime_user_prompt,
)
from app.schemas.research import (
    AgentFindingInput,
    CompanyContext,
    CredibilityTier,
    InferredMacroRegime,
    InferredMacroRegimeLLMOutput,
    MacroDataStatus,
    MetricItem,
    ObservedMacroIndicator,
    RawEvidenceItem,
    ResearchMode,
    SpecialistOutput,
    SynthesisOutput,
)

logger = logging.getLogger(__name__)

_UNSUPPORTED_EXCHANGE_SUFFIXES = (".NS", ".BO", ".L", ".TO", ".HK", ".AX", ".DE", ".PA", ".T")
_REPUTABLE_PUBLISHERS = (
    "reuters",
    "bloomberg",
    "cnbc",
    "wsj",
    "wall street journal",
    "financial times",
    "ft",
    "marketwatch",
    "barron",
    "yahoo",
    "seeking alpha",
    "associated press",
    "ap news",
)
_POSITIVE_KEYWORDS = (
    "beat",
    "beats",
    "surge",
    "surges",
    "growth",
    "record",
    "upgrade",
    "upgraded",
    "strong",
    "rally",
    "rallies",
    "outperform",
    "expand",
    "partnership",
    "approval",
)
_NEGATIVE_KEYWORDS = (
    "miss",
    "misses",
    "drop",
    "drops",
    "fall",
    "falls",
    "decline",
    "downgrade",
    "downgraded",
    "lawsuit",
    "probe",
    "investigation",
    "cut",
    "cuts",
    "weak",
    "slump",
    "risk",
    "delay",
)


def _classify_publisher_tier(publisher: str) -> CredibilityTier:
    lowered = publisher.strip().lower()
    if any(name in lowered for name in _REPUTABLE_PUBLISHERS):
        return "reputable_secondary"
    return "secondary"


def _classify_headline_sentiment(text: str) -> str:
    lowered = text.lower()
    pos = sum(1 for kw in _POSITIVE_KEYWORDS if kw in lowered)
    neg = sum(1 for kw in _NEGATIVE_KEYWORDS if kw in lowered)
    if pos > neg:
        return "positive"
    if neg > pos:
        return "negative"
    return "neutral"


def _to_float(value: Any) -> float | None:
    if value is None or value == "" or value == "." or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


class LiveMarketDataProvider:
    """Live US equity market & fundamentals adapter backed by Finnhub."""

    _BASE_URL = "https://finnhub.io/api/v1"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _require_key(self) -> str:
        key = self._settings.market_data_api_key.strip()
        if not key:
            raise ProviderNotConfiguredError("market data", "MARKET_DATA_API_KEY")
        return key

    async def resolve_company(self, ticker: str) -> CompanyContext:
        key = self._require_key()
        normalized = ticker.strip().upper()
        for suffix in _UNSUPPORTED_EXCHANGE_SUFFIXES:
            if normalized.endswith(suffix):
                raise UnsupportedTickerError(
                    normalized,
                    "MVP scope supports US-listed equities only; non-US exchange suffixes are not supported.",
                )

        async with httpx.AsyncClient(base_url=self._BASE_URL, timeout=20.0) as client:
            resp = await client.get("/stock/profile2", params={"symbol": normalized, "token": key})
            resp.raise_for_status()
            profile = resp.json()

        if not isinstance(profile, dict) or not profile.get("name"):
            raise UnsupportedTickerError(
                normalized,
                f"Ticker '{normalized}' was not found on supported US exchanges via Finnhub.",
            )

        return CompanyContext(
            symbol=str(profile.get("ticker") or normalized).upper(),
            name=str(profile["name"]),
            exchange=str(profile.get("exchange") or "US"),
            currency=str(profile.get("currency") or "USD"),
            sector=str(profile.get("finnhubIndustry")) if profile.get("finnhubIndustry") else None,
            is_demo=False,
        )

    async def fetch_market_intelligence(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        key = self._require_key()
        sym = company.symbol
        now = datetime.now(UTC)

        async with httpx.AsyncClient(base_url=self._BASE_URL, timeout=20.0) as client:
            quote_resp, metric_resp = await asyncio.gather(
                client.get("/quote", params={"symbol": sym, "token": key}),
                client.get("/stock/metric", params={"symbol": sym, "metric": "all", "token": key}),
            )
            quote_resp.raise_for_status()
            metric_resp.raise_for_status()
            quote = quote_resp.json() or {}
            metric_payload = metric_resp.json() or {}

        metrics_data = metric_payload.get("metric") if isinstance(metric_payload, dict) else {}
        if not isinstance(metrics_data, dict):
            metrics_data = {}

        quote_ts = quote.get("t")
        quote_as_of = (
            datetime.fromtimestamp(int(quote_ts), tz=UTC)
            if isinstance(quote_ts, (int, float)) and quote_ts > 0
            else now
        )

        price = _to_float(quote.get("c"))
        pct_change = _to_float(quote.get("dp"))
        pe_ttm = _to_float(metrics_data.get("peTTM"))
        ps_ttm = _to_float(metrics_data.get("psTTM"))
        gross_margin = _to_float(metrics_data.get("grossMarginTTM"))
        op_margin = _to_float(metrics_data.get("operatingMarginTTM"))
        rev_growth = _to_float(metrics_data.get("revenueGrowthTTMYoy"))
        mkt_cap = _to_float(metrics_data.get("marketCapitalization"))
        beta = _to_float(metrics_data.get("beta"))

        metric_items: list[MetricItem] = [
            MetricItem(
                name="share_price",
                label="Last Share Price",
                value=price,
                unit="USD",
                period="Latest Quote",
                as_of=quote_as_of,
                explanation="Most recent market trade price reported by Finnhub.",
                is_demo=False,
            ),
            MetricItem(
                name="daily_change_pct",
                label="Daily Price Change",
                value=pct_change,
                unit="%",
                period="1D",
                as_of=quote_as_of,
                explanation="Percentage change versus the prior trading session close.",
                is_demo=False,
            ),
            MetricItem(
                name="market_cap_musd",
                label="Market Capitalization",
                value=round(mkt_cap, 2) if mkt_cap is not None else None,
                unit="USD M",
                period="Latest",
                as_of=now,
                explanation="Total equity market value in millions of USD.",
                is_demo=False,
            ),
            MetricItem(
                name="pe_ttm",
                label="P/E Ratio (TTM)",
                value=round(pe_ttm, 2) if pe_ttm is not None else None,
                unit="x",
                period="TTM",
                as_of=now,
                explanation="Trailing twelve-month price-to-earnings multiple.",
                is_demo=False,
            ),
            MetricItem(
                name="gross_margin_ttm",
                label="Gross Margin (TTM)",
                value=round(gross_margin, 2) if gross_margin is not None else None,
                unit="%",
                period="TTM",
                as_of=now,
                explanation="Share of revenue retained after direct cost of goods sold.",
                is_demo=False,
            ),
            MetricItem(
                name="operating_margin_ttm",
                label="Operating Margin (TTM)",
                value=round(op_margin, 2) if op_margin is not None else None,
                unit="%",
                period="TTM",
                as_of=now,
                explanation="Operating income as a percentage of trailing twelve-month revenue.",
                is_demo=False,
            ),
            MetricItem(
                name="revenue_growth_yoy",
                label="Revenue Growth (YoY TTM)",
                value=round(rev_growth, 2) if rev_growth is not None else None,
                unit="%",
                period="TTM YoY",
                as_of=now,
                explanation="Year-over-year trailing twelve-month revenue growth rate.",
                is_demo=False,
            ),
        ]
        if mode == "deep":
            metric_items.extend(
                [
                    MetricItem(
                        name="ps_ttm",
                        label="Price / Sales (TTM)",
                        value=round(ps_ttm, 2) if ps_ttm is not None else None,
                        unit="x",
                        period="TTM",
                        as_of=now,
                        explanation="Market capitalization relative to trailing twelve-month revenue.",
                        is_demo=False,
                    ),
                    MetricItem(
                        name="beta",
                        label="Equity Beta",
                        value=round(beta, 2) if beta is not None else None,
                        unit="ratio",
                        period="5Y Monthly",
                        as_of=now,
                        explanation="Historical sensitivity of stock returns relative to the broader market.",
                        is_demo=False,
                    ),
                ]
            )

        ev_quote = RawEvidenceItem(
            local_id="mkt-finnhub-quote",
            url=f"https://finnhub.io/quote/{sym}",
            title=f"{sym} Real-Time Market Quote (Finnhub)",
            publisher="Finnhub Market Data",
            source_type="market_data",
            published_at=quote_as_of,
            retrieved_at=now,
            credibility_tier="institutional",
            origin_key=f"finnhub-quote-{sym}-{quote_as_of.strftime('%Y%m%d')}",
            snippet=(
                f"{company.name} ({sym}) last traded at ${price:.2f} ({pct_change:+.2f}% 1D)."
                if price is not None and pct_change is not None
                else f"Latest Finnhub quote snapshot for {company.name} ({sym})."
            ),
            is_demo=False,
        )
        ev_metrics = RawEvidenceItem(
            local_id="mkt-finnhub-fundamentals",
            url=f"https://finnhub.io/stock/{sym}",
            title=f"{sym} Trailing Fundamentals & Valuation Multiples (Finnhub)",
            publisher="Finnhub Fundamentals",
            source_type="market_data",
            published_at=now,
            retrieved_at=now,
            credibility_tier="institutional",
            origin_key=f"finnhub-metrics-{sym}-{now.strftime('%Y%m%d')}",
            snippet=(
                f"P/E (TTM): {pe_ttm if pe_ttm is not None else 'N/A'}x, "
                f"Gross Margin: {gross_margin if gross_margin is not None else 'N/A'}%, "
                f"Operating Margin: {op_margin if op_margin is not None else 'N/A'}%, "
                f"YoY Revenue Growth: {rev_growth if rev_growth is not None else 'N/A'}%."
            ),
            is_demo=False,
        )

        findings = [
            AgentFindingInput(
                heading="Current market pricing & daily move",
                body=(
                    f"{company.name} ({sym}) traded at ${price:.2f} with a {pct_change:+.2f}% daily move."
                    if price is not None and pct_change is not None
                    else f"Latest quote data was retrieved for {company.name} ({sym})."
                ),
                claim_type="fact",
                evidence_refs=["mkt-finnhub-quote"],
                importance="high",
                confidence_label="high" if price is not None else "low",
            ),
            AgentFindingInput(
                heading="Profitability, growth & valuation snapshot",
                body=(
                    f"Trailing fundamentals show P/E of {pe_ttm if pe_ttm is not None else 'N/A'}x, "
                    f"gross margin of {gross_margin if gross_margin is not None else 'N/A'}%, "
                    f"operating margin of {op_margin if op_margin is not None else 'N/A'}%, "
                    f"and YoY revenue growth of {rev_growth if rev_growth is not None else 'N/A'}%."
                ),
                claim_type="fact",
                evidence_refs=["mkt-finnhub-fundamentals"],
                importance="high",
                confidence_label="high" if metrics_data else "low",
            ),
        ]

        limitations: list[str] = []
        if pe_ttm is None or op_margin is None:
            limitations.append(
                "Some trailing fundamental ratios were unavailable from Finnhub for this ticker."
            )

        return SpecialistOutput(
            agent="market",
            status="completed",
            summary=(
                f"Retrieved live Finnhub quote and trailing fundamental ratios for {company.name} ({sym})."
            ),
            findings=findings,
            metrics=metric_items,
            limitations=limitations,
            source_ids=["mkt-finnhub-quote", "mkt-finnhub-fundamentals"],
            raw_evidence=[ev_quote, ev_metrics],
        )


class LiveNewsProvider:
    """Live company news & catalyst sentiment adapter backed by Finnhub."""

    _BASE_URL = "https://finnhub.io/api/v1"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _require_key(self) -> str:
        key = self._settings.news_api_key.strip()
        if not key:
            raise ProviderNotConfiguredError("news", "NEWS_API_KEY")
        return key

    async def fetch_news_sentiment(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        key = self._require_key()
        sym = company.symbol
        now = datetime.now(UTC)
        lookback_days = 30 if mode == "deep" else 14
        to_date = now.date()
        from_date = (now - timedelta(days=lookback_days)).date()

        async with httpx.AsyncClient(base_url=self._BASE_URL, timeout=20.0) as client:
            resp = await client.get(
                "/company-news",
                params={
                    "symbol": sym,
                    "from": from_date.isoformat(),
                    "to": to_date.isoformat(),
                    "token": key,
                },
            )
            resp.raise_for_status()
            articles = resp.json()

        if not isinstance(articles, list):
            articles = []

        max_articles = 10 if mode == "deep" else 6
        raw_evidence: list[RawEvidenceItem] = []
        pos_refs: list[str] = []
        neg_refs: list[str] = []
        neu_refs: list[str] = []

        for idx, art in enumerate(articles):
            if len(raw_evidence) >= max_articles:
                break
            if not isinstance(art, dict):
                continue
            url = str(art.get("url") or "").strip()
            headline = str(art.get("headline") or "").strip()
            if not url.startswith(("http://", "https://")) or not headline:
                continue

            publisher = str(art.get("source") or "Finnhub News").strip()
            summary_text = str(art.get("summary") or "").strip()
            epoch = art.get("datetime")
            published_at = (
                datetime.fromtimestamp(int(epoch), tz=UTC)
                if isinstance(epoch, (int, float)) and epoch > 0
                else None
            )
            local_id = f"news-finnhub-{idx + 1}"
            sentiment = _classify_headline_sentiment(f"{headline} {summary_text}")
            if sentiment == "positive":
                pos_refs.append(local_id)
            elif sentiment == "negative":
                neg_refs.append(local_id)
            else:
                neu_refs.append(local_id)

            raw_evidence.append(
                RawEvidenceItem(
                    local_id=local_id,
                    url=url,
                    title=headline,
                    publisher=publisher,
                    source_type="news_article",
                    published_at=published_at,
                    retrieved_at=now,
                    credibility_tier=_classify_publisher_tier(publisher),
                    snippet=summary_text[:320] if summary_text else headline,
                    is_demo=False,
                    metadata={"sentiment": sentiment},
                )
            )

        total = len(raw_evidence)
        findings: list[AgentFindingInput] = []
        limitations: list[str] = []

        if total > 0:
            findings.append(
                AgentFindingInput(
                    heading="Recent news volume & headline sentiment balance",
                    body=(
                        f"Analyzed {total} recent articles for {sym} over the past {lookback_days} days: "
                        f"{len(pos_refs)} constructive, {len(neg_refs)} cautious/negative, and {len(neu_refs)} neutral."
                    ),
                    claim_type="interpretation",
                    evidence_refs=[ev.local_id for ev in raw_evidence[:4]],
                    contradicting_refs=neg_refs[:2] if pos_refs and neg_refs else [],
                    importance="high",
                    confidence_label="medium",
                )
            )
            if neg_refs:
                findings.append(
                    AgentFindingInput(
                        heading="Cautious or risk-focused coverage",
                        body=(
                            f"{len(neg_refs)} article(s) highlighted potential headwinds, competitive pressure, "
                            "or execution risks in recent headlines."
                        ),
                        claim_type="fact",
                        evidence_refs=neg_refs[:3],
                        importance="medium",
                        confidence_label="medium",
                    )
                )
        else:
            limitations.append(
                f"No recent company news articles were returned by Finnhub for {sym} between {from_date} and {to_date}."
            )
            findings.append(
                AgentFindingInput(
                    heading="Limited recent news flow",
                    body=f"No Finnhub company-news articles were found for {sym} in the {lookback_days}-day window.",
                    claim_type="fact",
                    evidence_refs=[],
                    importance="low",
                    confidence_label="low",
                )
            )

        return SpecialistOutput(
            agent="news",
            status="completed",
            summary=(
                f"Reviewed {total} live Finnhub news articles for {company.name} ({sym}) "
                f"({len(pos_refs)} positive, {len(neg_refs)} negative, {len(neu_refs)} neutral)."
            ),
            findings=findings,
            metrics=[],
            limitations=limitations,
            source_ids=[ev.local_id for ev in raw_evidence],
            raw_evidence=raw_evidence,
        )


class LiveMacroProvider:
    """Live US macroeconomic context adapter backed by the St. Louis Fed FRED API."""

    _BASE_URL = "https://api.stlouisfed.org/fred"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _require_key(self) -> str:
        key = self._settings.macro_data_api_key.strip()
        if not key:
            raise ProviderNotConfiguredError("macroeconomic data", "MACRO_DATA_API_KEY")
        return key

    async def _fetch_series(
        self,
        client: httpx.AsyncClient,
        series_id: str,
        api_key: str,
        limit: int = 2,
    ) -> list[dict[str, Any]]:
        resp = await client.get(
            "/series/observations",
            params={
                "series_id": series_id,
                "api_key": api_key,
                "file_type": "json",
                "sort_order": "desc",
                "limit": limit,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, dict):
            raise ValueError(f"Malformed FRED payload for series {series_id}")
        observations = payload.get("observations")
        if observations is None:
            return []
        if not isinstance(observations, list):
            raise ValueError(f"Malformed FRED observations list for series {series_id}")
        return [obs for obs in observations if isinstance(obs, dict)]

    @staticmethod
    def _parse_fred_date(date_val: Any) -> datetime | None:
        date_str = str(date_val or "").strip()
        if not date_str:
            return None
        try:
            return datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            return None

    @classmethod
    def _latest_valid(cls, observations: list[dict[str, Any]]) -> tuple[float | None, datetime | None]:
        for obs in observations:
            val = _to_float(obs.get("value"))
            if val is not None:
                return val, cls._parse_fred_date(obs.get("date"))
        return None, None

    async def fetch_macro_context(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        key = self._require_key()
        now = datetime.now(UTC)

        series_specs = [
            ("FEDFUNDS", 3),
            ("DGS10", 5),
            ("UNRATE", 3),
            ("CPIAUCSL", 14),
            ("A191RL1Q225SBEA", 3),
        ]

        async with httpx.AsyncClient(base_url=self._BASE_URL, timeout=20.0) as client:
            results = await asyncio.gather(
                *(
                    self._fetch_series(client, series_id, key, limit=limit)
                    for series_id, limit in series_specs
                ),
                return_exceptions=True,
            )

        series_obs: dict[str, list[dict[str, Any]]] = {}
        limitations: list[str] = []
        failed_series = 0
        for (series_id, _), res in zip(series_specs, results, strict=True):
            if isinstance(res, BaseException):
                failed_series += 1
                limitations.append(
                    f"FRED series {series_id} could not be retrieved ({type(res).__name__}); left null."
                )
                series_obs[series_id] = []
            else:
                series_obs[series_id] = res

        if failed_series == len(series_specs):
            raise RuntimeError("FRED macroeconomic data service failed across all requested series.")

        fed_rate, fed_dt = self._latest_valid(series_obs["FEDFUNDS"])
        ten_yr, ten_yr_dt = self._latest_valid(series_obs["DGS10"])
        unrate, unrate_dt = self._latest_valid(series_obs["UNRATE"])
        gdp_qoq, gdp_dt = self._latest_valid(series_obs["A191RL1Q225SBEA"])

        # Compute YoY CPI inflation from the latest observation and the one 12 months earlier
        cpi_yoy: float | None = None
        cpi_dt: datetime | None = None
        valid_cpi = [
            (_to_float(o.get("value")), o.get("date"))
            for o in series_obs["CPIAUCSL"]
            if _to_float(o.get("value")) is not None
        ]
        if len(valid_cpi) >= 13 and valid_cpi[0][0] is not None and valid_cpi[12][0]:
            latest_cpi, latest_date = valid_cpi[0]
            prior_cpi = valid_cpi[12][0]
            if latest_cpi is not None and prior_cpi:
                cpi_yoy = round(((latest_cpi - prior_cpi) / prior_cpi) * 100.0, 2)
                cpi_dt = self._parse_fred_date(latest_date)

        metrics = [
            MetricItem(
                name="fed_funds_rate",
                label="Effective Fed Funds Rate",
                value=round(fed_rate, 2) if fed_rate is not None else None,
                unit="%",
                period="Monthly",
                as_of=fed_dt if fed_rate is not None else None,
                explanation="Benchmark US overnight policy interest rate (FRED: FEDFUNDS).",
                is_demo=False,
            ),
            MetricItem(
                name="us_10y_treasury",
                label="10-Year US Treasury Yield",
                value=round(ten_yr, 2) if ten_yr is not None else None,
                unit="%",
                period="Daily",
                as_of=ten_yr_dt if ten_yr is not None else None,
                explanation="Long-term risk-free benchmark yield used in equity discounting (FRED: DGS10).",
                is_demo=False,
            ),
            MetricItem(
                name="us_cpi_yoy",
                label="US CPI Inflation (YoY)",
                value=cpi_yoy,
                unit="%",
                period="YoY",
                as_of=cpi_dt if cpi_yoy is not None else None,
                explanation="Annualized consumer price inflation computed from FRED series CPIAUCSL.",
                is_demo=False,
            ),
            MetricItem(
                name="us_unemployment_rate",
                label="US Unemployment Rate",
                value=round(unrate, 2) if unrate is not None else None,
                unit="%",
                period="Monthly",
                as_of=unrate_dt if unrate is not None else None,
                explanation="Share of the US labor force unemployed (FRED: UNRATE).",
                is_demo=False,
            ),
            MetricItem(
                name="us_real_gdp_growth",
                label="US Real GDP Growth (SAAR)",
                value=round(gdp_qoq, 2) if gdp_qoq is not None else None,
                unit="%",
                period="Quarterly",
                as_of=gdp_dt if gdp_qoq is not None else None,
                explanation="Quarter-over-quarter annualized real US GDP growth (FRED: A191RL1Q225SBEA).",
                is_demo=False,
            ),
        ]

        raw_evidence: list[RawEvidenceItem] = []
        findings: list[AgentFindingInput] = []

        if fed_rate is not None or ten_yr is not None:
            raw_evidence.append(
                RawEvidenceItem(
                    local_id="macro-fred-rates",
                    url="https://fred.stlouisfed.org/series/FEDFUNDS",
                    title="Federal Funds & 10-Year Treasury Rates (FRED)",
                    publisher="Federal Reserve Bank of St. Louis (FRED)",
                    source_type="macro_release",
                    published_at=ten_yr_dt or fed_dt,
                    retrieved_at=now,
                    credibility_tier="primary",
                    origin_key=f"fred-rates-{(ten_yr_dt or fed_dt or now).strftime('%Y%m%d')}",
                    snippet=(
                        f"Effective Fed Funds Rate: {f'{fed_rate:.2f}%' if fed_rate is not None else 'N/A'}; "
                        f"10Y Treasury Yield: {f'{ten_yr:.2f}%' if ten_yr is not None else 'N/A'}."
                    ),
                    is_demo=False,
                    metadata={"geography": "United States"},
                )
            )
            findings.append(
                AgentFindingInput(
                    heading="Observed US interest rate series (FRED)",
                    body=(
                        f"Observed Effective Fed Funds Rate: {f'{fed_rate:.2f}%' if fed_rate is not None else 'Not available (null)'}; "
                        f"Observed 10-Year US Treasury yield: {f'{ten_yr:.2f}%' if ten_yr is not None else 'Not available (null)'}."
                    ),
                    claim_type="fact",
                    evidence_refs=["macro-fred-rates"],
                    importance="high",
                    confidence_label="high" if (fed_rate is not None and ten_yr is not None) else "medium",
                )
            )

        if cpi_yoy is not None or unrate is not None or gdp_qoq is not None:
            raw_evidence.append(
                RawEvidenceItem(
                    local_id="macro-fred-inflation-growth",
                    url="https://fred.stlouisfed.org/series/CPIAUCSL",
                    title="US CPI Inflation, Unemployment & Real GDP Growth (FRED)",
                    publisher="Federal Reserve Bank of St. Louis (FRED)",
                    source_type="macro_release",
                    published_at=cpi_dt or gdp_dt or unrate_dt,
                    retrieved_at=now,
                    credibility_tier="primary",
                    origin_key=f"fred-macro-{(cpi_dt or gdp_dt or unrate_dt or now).strftime('%Y%m%d')}",
                    snippet=(
                        f"US CPI YoY: {f'{cpi_yoy:.2f}%' if cpi_yoy is not None else 'N/A'}, "
                        f"Unemployment: {f'{unrate:.2f}%' if unrate is not None else 'N/A'}, "
                        f"Real GDP Growth (SAAR): {f'{gdp_qoq:.2f}%' if gdp_qoq is not None else 'N/A'}."
                    ),
                    is_demo=False,
                    metadata={"geography": "United States"},
                )
            )
            findings.append(
                AgentFindingInput(
                    heading="Observed US inflation, labor & GDP series (FRED)",
                    body=(
                        f"Observed US CPI inflation: {f'{cpi_yoy:.2f}% YoY' if cpi_yoy is not None else 'Not available (null)'}; "
                        f"Unemployment: {f'{unrate:.2f}%' if unrate is not None else 'Not available (null)'}; "
                        f"Real GDP growth (SAAR): {f'{gdp_qoq:.2f}%' if gdp_qoq is not None else 'Not available (null)'}."
                    ),
                    claim_type="fact",
                    evidence_refs=["macro-fred-inflation-growth"],
                    importance="high",
                    confidence_label=(
                        "high"
                        if (cpi_yoy is not None and unrate is not None and gdp_qoq is not None)
                        else "medium"
                    ),
                )
            )

        if not raw_evidence:
            limitations.append(
                "FRED returned zero valid macroeconomic observations across all requested series."
            )

        summary_parts = [
            f"Fed Funds {fed_rate:.2f}%" if fed_rate is not None else "Fed Funds N/A",
            f"10Y Treasury {ten_yr:.2f}%" if ten_yr is not None else "10Y Treasury N/A",
            f"CPI YoY {cpi_yoy:.2f}%" if cpi_yoy is not None else "CPI YoY N/A",
        ]
        output = SpecialistOutput(
            agent="macro",
            status="completed",
            summary=f"Retrieved live US macroeconomic observations from FRED ({', '.join(summary_parts)}).",
            findings=findings,
            metrics=metrics,
            limitations=limitations,
            source_ids=[ev.local_id for ev in raw_evidence],
            raw_evidence=raw_evidence,
        )
        separated, _ = enforce_macro_separation(
            output,
            company=company,
            reference_time=now,
            stale_days_threshold=self._settings.macro_stale_days_threshold,
            min_indicators_for_regime=self._settings.macro_min_indicators_for_regime,
            prompt_version=self._settings.macro_prompt_version,
        )
        return separated


class LiveGeminiLLMProvider:
    """Server-side Gemini structured synthesis adapter."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _candidate_models(self) -> list[str]:
        preferred = (self._settings.gemini_model or "").strip()
        candidates = [preferred, "gemini-2.5-flash", "gemini-2.5-flash-lite"]
        return list(dict.fromkeys(m for m in candidates if m))

    async def _generate_with_model_fallback(
        self,
        client: Any,
        contents: str,
        config: Any,
    ) -> Any:
        last_exc: Exception | None = None
        for model_name in self._candidate_models():
            try:
                return await asyncio.to_thread(
                    client.models.generate_content,
                    model=model_name,
                    contents=contents,
                    config=config,
                )
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                if "404" in msg or "not found" in msg or "not_found" in msg:
                    logger.warning(
                        "Gemini model '%s' unavailable (%s); trying fallback model.",
                        model_name,
                        redact_secrets(str(exc)),
                    )
                    continue
                raise
        assert last_exc is not None
        raise last_exc

    async def infer_macro_regime(
        self,
        *,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
        observed_indicators: list[ObservedMacroIndicator],
        data_status: MacroDataStatus,
        limitations: list[str],
        min_indicators_for_regime: int = 2,
    ) -> tuple[InferredMacroRegime, list[str]]:
        """Infer macro regime with Gemini under MACRO_SYSTEM_PROMPT and validate separation."""
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            regime = infer_macro_regime_deterministic(
                observed_indicators,
                company=company,
                min_indicators_for_regime=min_indicators_for_regime,
                prompt_version=self._settings.macro_prompt_version,
                inference_source="fallback_rules",
            )
            return regime, ["Gemini API key unavailable; used deterministic macro regime rules."]

        user_prompt = build_macro_regime_user_prompt(
            symbol=company.symbol,
            company_name=company.name,
            sector=company.sector,
            question=question,
            mode=mode,
            observed_indicators=[ind.model_dump(mode="json") for ind in observed_indicators],
            data_status=data_status,
            min_indicators_for_regime=min_indicators_for_regime,
            limitations=limitations,
        )

        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            response = await self._generate_with_model_fallback(
                client,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=MACRO_SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=InferredMacroRegimeLLMOutput,
                    temperature=0.1,
                ),
            )
            return validate_and_sanitize_model_regime_output(
                response.text or "",
                observed_indicators,
                company=company,
                min_indicators_for_regime=min_indicators_for_regime,
                prompt_version=self._settings.macro_prompt_version,
            )
        except Exception as exc:
            safe_err = redact_secrets(str(exc)) or type(exc).__name__
            logger.warning("Gemini macro regime inference failed; falling back to rules: %s", safe_err)
            regime = infer_macro_regime_deterministic(
                observed_indicators,
                company=company,
                min_indicators_for_regime=min_indicators_for_regime,
                prompt_version=self._settings.macro_prompt_version,
                inference_source="fallback_rules",
                extra_caveats=[f"LLM macro regime inference unavailable ({safe_err}); used deterministic rules."],
            )
            return regime, [f"LLM macro regime inference fell back to deterministic rules ({safe_err})."]

    async def synthesize_research(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
        specialist_outputs: list[SpecialistOutput],
        validation_warnings: list[str],
    ) -> SynthesisOutput:
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            raise ProviderNotConfiguredError("Gemini LLM", "GEMINI_API_KEY")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        compact_inputs = [
            {
                "agent": item.agent,
                "status": item.status,
                "summary": item.summary,
                "findings": [f.model_dump() for f in item.findings],
                "metrics": [m.model_dump(mode="json") for m in item.metrics],
                "macro_analysis": (
                    item.macro_analysis.model_dump(mode="json") if item.macro_analysis else None
                ),
                "limitations": item.limitations,
            }
            for item in specialist_outputs
        ]
        prompt = (
            "You are the Research Synthesis agent for The Research Desk (educational equity research).\n"
            "Reconcile the specialist findings below into structured JSON matching SynthesisOutput.\n"
            "Rules:\n"
            "- Never provide buy/sell advice, target prices, or return guarantees.\n"
            "- Preserve disagreements instead of silently picking one side.\n"
            "- Never invent facts not present in the specialist evidence.\n"
            f"{SYNTHESIS_MACRO_BOUNDARY_RULE}\n"
            "- Do not include private chain-of-thought.\n"
            f"Company: {company.symbol} ({company.name})\n"
            f"Mode: {mode}\n"
            f"Question: {question}\n"
            f"Validation warnings: {json.dumps(validation_warnings)}\n"
            f"Specialist outputs: {json.dumps(compact_inputs)}\n"
        )
        response = await self._generate_with_model_fallback(
            client,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SynthesisOutput,
                temperature=0.2,
            ),
        )
        if not response.text:
            raise RuntimeError("Gemini returned an empty synthesis response.")
        logger.info("Gemini structured synthesis completed.")
        return SynthesisOutput.model_validate_json(response.text)
