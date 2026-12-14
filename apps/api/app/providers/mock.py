"""Deterministic offline mock providers for development and testing."""

from datetime import UTC, datetime, timedelta

from app.core.errors import UnsupportedTickerError
from app.domain.macro.regime import enforce_macro_separation
from app.schemas.research import (
    AgentFindingInput,
    CompanyContext,
    DisagreementItem,
    MetricItem,
    RawEvidenceItem,
    ResearchMode,
    SpecialistOutput,
    SynthesisOutput,
)

_UNSUPPORTED_EXCHANGE_SUFFIXES = (".NS", ".BO", ".L", ".TO", ".HK", ".AX", ".DE", ".PA", ".T")

_DEMO_COMPANIES: dict[str, CompanyContext] = {
    "DEMO": CompanyContext(
        symbol="DEMO",
        name="DEMO Holdings Inc. (Illustrative Fixture)",
        exchange="NASDAQ",
        currency="USD",
        sector="Enterprise Software & Cloud",
        is_demo=True,
    ),
    "AAPL": CompanyContext(
        symbol="AAPL",
        name="Apple Inc. (DEMO DATA Fixture)",
        exchange="NASDAQ",
        currency="USD",
        sector="Consumer Technology & Services",
        is_demo=True,
    ),
    "MSFT": CompanyContext(
        symbol="MSFT",
        name="Microsoft Corporation (DEMO DATA Fixture)",
        exchange="NASDAQ",
        currency="USD",
        sector="Cloud Infrastructure & Productivity Software",
        is_demo=True,
    ),
    "NVDA": CompanyContext(
        symbol="NVDA",
        name="NVIDIA Corporation (DEMO DATA Fixture)",
        exchange="NASDAQ",
        currency="USD",
        sector="Semiconductors & Accelerated Computing",
        is_demo=True,
    ),
    "GOOGL": CompanyContext(
        symbol="GOOGL",
        name="Alphabet Inc. (DEMO DATA Fixture)",
        exchange="NASDAQ",
        currency="USD",
        sector="Digital Platforms & Cloud",
        is_demo=True,
    ),
}

# Deterministic reference timestamp so fixtures are reproducible in tests while staying recent
_FIXTURE_NOW = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)


def _reference_now() -> datetime:
    return _FIXTURE_NOW


class MockMarketDataProvider:
    """Offline market intelligence provider returning deterministic DEMO DATA."""

    async def resolve_company(self, ticker: str) -> CompanyContext:
        normalized = ticker.strip().upper()
        for suffix in _UNSUPPORTED_EXCHANGE_SUFFIXES:
            if normalized.endswith(suffix):
                raise UnsupportedTickerError(
                    normalized,
                    "MVP scope supports US-listed equities only; non-US exchange suffixes are not supported.",
                )

        if normalized in _DEMO_COMPANIES:
            return _DEMO_COMPANIES[normalized]

        if len(normalized.replace(".", "").replace("-", "")) > 6:
            raise UnsupportedTickerError(
                normalized,
                "Symbol does not match a supported US-listed equity ticker.",
            )

        return CompanyContext(
            symbol=normalized,
            name=f"{normalized} Corp. (DEMO DATA Fixture)",
            exchange="NYSE",
            currency="USD",
            sector="US Public Equities (Illustrative)",
            is_demo=True,
        )

    async def fetch_market_intelligence(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        now = _reference_now()
        sym = company.symbol
        ev1 = RawEvidenceItem(
            local_id="mkt-filing-10q",
            url=f"https://demo-data.researchdesk.local/sec/{sym}/10-q",
            title=f"DEMO DATA — {sym} Illustrative Quarterly Filing Summary (Form 10-Q)",
            publisher="DEMO SEC Filing Mirror",
            source_type="sec_filing",
            published_at=now - timedelta(days=14),
            retrieved_at=now,
            credibility_tier="primary",
            origin_key=f"sec-10q-{sym}-2026q3",
            snippet=(
                f"DEMO DATA: Illustrative filing snapshot for {company.name}. "
                "Shows steady operating margin and recurring services mix; figures are synthetic."
            ),
            is_demo=True,
            metadata={"period": "FY2026 Q3 (Demo)", "currency": company.currency},
        )
        ev2 = RawEvidenceItem(
            local_id="mkt-valuation-snapshot",
            url=f"https://demo-data.researchdesk.local/market/{sym}/fundamentals",
            title=f"DEMO DATA — {sym} Illustrative Valuation & Balance Sheet Snapshot",
            publisher="DEMO Market Feed",
            source_type="market_data",
            published_at=now - timedelta(days=1),
            retrieved_at=now,
            credibility_tier="institutional",
            origin_key=f"mkt-fundamentals-{sym}-20261209",
            snippet=(
                f"DEMO DATA: Illustrative multi-period fundamental ratios for {sym} "
                "used strictly for educational research walkthroughs."
            ),
            is_demo=True,
            metadata={"mode": mode},
        )

        findings = [
            AgentFindingInput(
                heading=f"DEMO DATA — Operating margin & revenue profile ({sym})",
                body=(
                    f"DEMO DATA: Illustrative financial records for {company.name} indicate "
                    "11.4% year-over-year revenue expansion with a 24.8% operating margin. "
                    "In plain terms, operating margin measures how much profit remains from each "
                    "dollar of sales after core operating costs."
                ),
                claim_type="fact",
                evidence_refs=["mkt-filing-10q", "mkt-valuation-snapshot"],
                importance="high",
                confidence_label="high",
            ),
            AgentFindingInput(
                heading="DEMO DATA — Valuation multiple vs. historical range",
                body=(
                    "DEMO DATA: The illustrative forward P/E multiple of 26.5x sits slightly "
                    "above a 5-year demo median of 23.0x. A higher P/E means learners should "
                    "examine whether expected earnings growth justifies the valuation premium."
                ),
                claim_type="interpretation",
                evidence_refs=["mkt-valuation-snapshot"],
                importance="medium",
                confidence_label="medium",
            ),
        ]

        if mode == "deep":
            findings.append(
                AgentFindingInput(
                    heading="DEMO DATA — Balance sheet liquidity & free cash flow",
                    body=(
                        f"DEMO DATA: Deep-mode inspection for {sym} notes a 1.6x current ratio "
                        "and positive free cash flow conversion, offering cushion against rate "
                        "volatility while capital expenditures remain elevated."
                    ),
                    claim_type="fact",
                    evidence_refs=["mkt-filing-10q"],
                    importance="medium",
                    confidence_label="high",
                )
            )

        metrics = [
            MetricItem(
                name="revenue_growth_yoy",
                label="Revenue Growth (YoY)",
                value=11.4,
                unit="percent",
                period="TTM (DEMO)",
                as_of=now - timedelta(days=14),
                explanation=(
                    "Percentage change in total sales over the trailing twelve months "
                    "compared with the prior year."
                ),
                is_demo=True,
            ),
            MetricItem(
                name="operating_margin",
                label="Operating Margin",
                value=24.8,
                unit="percent",
                period="TTM (DEMO)",
                as_of=now - timedelta(days=14),
                explanation=(
                    "Operating income divided by revenue; shows core business profitability "
                    "before taxes and interest."
                ),
                is_demo=True,
            ),
            MetricItem(
                name="forward_pe",
                label="Forward P/E Ratio",
                value=26.5,
                unit="multiple",
                period="NTM (DEMO)",
                as_of=now - timedelta(days=1),
                explanation=(
                    "Share price divided by estimated next-12-month earnings per share; "
                    "indicates how much investors pay per dollar of expected earnings."
                ),
                is_demo=True,
            ),
            MetricItem(
                name="dividend_yield",
                label="Dividend Yield",
                value=None,
                unit="percent",
                period="TTM (DEMO)",
                as_of=None,
                explanation=(
                    "Annual dividend per share divided by price. Left null when unavailable "
                    "rather than assumed zero."
                ),
                is_demo=True,
            ),
        ]

        return SpecialistOutput(
            agent="market",
            status="completed",
            summary=(
                f"DEMO DATA: {company.name} shows illustrative steady top-line growth (11.4% YoY) "
                "and solid operating profitability, trading at a modest valuation premium."
            ),
            findings=findings,
            metrics=metrics,
            limitations=[
                "DEMO DATA: All financial metrics are deterministic educational fixtures, not live quotes.",
                "Dividend yield field is unavailable in this demo snapshot and preserved as null.",
            ],
            source_ids=["mkt-filing-10q", "mkt-valuation-snapshot"],
            raw_evidence=[ev1, ev2],
        )


class MockNewsProvider:
    """Offline news & sentiment provider returning deterministic DEMO DATA."""

    async def fetch_news_sentiment(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        now = _reference_now()
        sym = company.symbol

        ev_primary = RawEvidenceItem(
            local_id="news-earnings-press",
            url=f"https://demo-data.researchdesk.local/news/{sym}/q3-release",
            title=f"DEMO DATA — {sym} Announces Product Expansion & Enterprise Contracts",
            publisher="DEMO Wire Service",
            source_type="press_release",
            published_at=now - timedelta(days=3),
            retrieved_at=now,
            credibility_tier="reputable_secondary",
            origin_key=f"wire-{sym}-expansion-202612",
            snippet=(
                f"DEMO DATA: Synthetic news report highlighting enterprise contract wins for {sym} "
                "alongside cautious commentary on near-term hardware input costs."
            ),
            is_demo=True,
            metadata={"sentiment_rubric": "balanced_catalyst"},
        )
        # Deliberate syndicated duplicate sharing origin_key to test deduplication
        ev_syndicated = RawEvidenceItem(
            local_id="news-syndicated-repost",
            url=f"https://demo-data.researchdesk.local/aggregator/{sym}/repost",
            title=f"DEMO DATA — [Syndicated] {sym} Announces Product Expansion & Enterprise Contracts",
            publisher="DEMO Aggregator Blog",
            source_type="news_article",
            published_at=now - timedelta(days=2),
            retrieved_at=now,
            credibility_tier="secondary",
            origin_key=f"wire-{sym}-expansion-202612",
            snippet=(
                f"DEMO DATA: Synthetic news report highlighting enterprise contract wins for {sym} "
                "alongside cautious commentary on near-term hardware input costs."
            ),
            is_demo=True,
            metadata={"syndicated": True},
        )
        ev_skeptic = RawEvidenceItem(
            local_id="news-supply-note",
            url=f"https://demo-data.researchdesk.local/analysis/{sym}/supply-constraints",
            title=f"DEMO DATA — Independent Commentary Flags Margin Pressure Risk for {sym}",
            publisher="DEMO Industry Digest",
            source_type="industry_commentary",
            published_at=now - timedelta(days=6),
            retrieved_at=now,
            credibility_tier="reputable_secondary",
            origin_key=f"digest-{sym}-margin-202612",
            snippet=(
                f"DEMO DATA: Analysts debate whether component cost inflation could compress "
                f"{sym} gross margins over the next two quarters."
            ),
            is_demo=True,
            metadata={"sentiment_rubric": "cautious_commentary"},
        )

        findings = [
            AgentFindingInput(
                heading="DEMO DATA — Enterprise demand catalysts",
                body=(
                    f"DEMO DATA: Recent press disclosures for {sym} emphasize multi-year enterprise "
                    "adoption, supporting recurring revenue visibility."
                ),
                claim_type="fact",
                evidence_refs=["news-earnings-press"],
                importance="high",
                confidence_label="medium",
            ),
            AgentFindingInput(
                heading="DEMO DATA — Divergent commentary on near-term margin pressure",
                body=(
                    f"DEMO DATA: While corporate releases highlight customer momentum, independent "
                    f"industry commentary warns that component costs may weigh on {sym} margins."
                ),
                claim_type="interpretation",
                evidence_refs=["news-supply-note"],
                contradicting_refs=["news-earnings-press"],
                importance="high",
                confidence_label="medium",
            ),
        ]

        raw_list = [ev_primary, ev_syndicated, ev_skeptic]
        if mode == "quick":
            # Include syndicated copy in both modes so deduplication behavior is always exercised
            pass

        return SpecialistOutput(
            agent="news",
            status="completed",
            summary=(
                f"DEMO DATA: Coverage for {sym} reflects constructive enterprise demand catalysts "
                "offset by cautious industry commentary around input-cost pressure."
            ),
            findings=findings,
            metrics=[
                MetricItem(
                    name="news_sentiment_balance",
                    label="Documented Sentiment Score",
                    value=0.25,
                    unit="index (-1 to +1)",
                    period="Last 14d (DEMO)",
                    as_of=now - timedelta(days=2),
                    explanation=(
                        "Rubric-based balance of positive vs. cautious catalysts across unique "
                        "news origins after removing syndicated duplicates."
                    ),
                    is_demo=True,
                )
            ],
            limitations=[
                "DEMO DATA: Articles are synthetic educational fixtures; full third-party text is omitted.",
                "One syndicated repost shares the same origin and is deduplicated before scoring.",
            ],
            source_ids=[item.local_id for item in raw_list],
            raw_evidence=raw_list,
        )


class MockMacroProvider:
    """Offline macroeconomic provider returning deterministic DEMO DATA."""

    async def fetch_macro_context(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        now = _reference_now()
        ev_rates = RawEvidenceItem(
            local_id="macro-rates-series",
            url="https://demo-data.researchdesk.local/macro/us/policy-rate",
            title="DEMO DATA — US Policy Rate & Treasury Yield Context",
            publisher="DEMO Central Bank Statistical Series",
            source_type="macro_release",
            published_at=now - timedelta(days=10),
            retrieved_at=now,
            credibility_tier="primary",
            origin_key="macro-us-rates-2026q4",
            snippet=(
                "DEMO DATA: Illustrative US policy rate held near 4.25% with moderate disinflation "
                "trend; higher-for-longer rates raise discount rates on growth multiples."
            ),
            is_demo=True,
            metadata={"geography": "United States", "period": "Q4 2026 (Demo)"},
        )
        ev_gdp = RawEvidenceItem(
            local_id="macro-cpi-gdp",
            url="https://demo-data.researchdesk.local/macro/us/inflation-gdp",
            title="DEMO DATA — US Core Inflation & Real GDP Growth Release",
            publisher="DEMO Economic Statistics Bureau",
            source_type="macro_release",
            published_at=now - timedelta(days=18),
            retrieved_at=now,
            credibility_tier="primary",
            origin_key="macro-us-cpi-202611",
            snippet=(
                "DEMO DATA: Illustrative US Core CPI at 2.6% YoY and real GDP growth at 2.1% "
                "annualized, signaling steady but moderating domestic demand."
            ),
            is_demo=True,
            metadata={"geography": "United States", "period": "Nov 2026 (Demo)"},
        )

        findings = [
            AgentFindingInput(
                heading="DEMO DATA — Observed US interest rate series",
                body=(
                    "DEMO DATA: Observed US policy rate fixture stands at 4.25% (Q4 2026, United States). "
                    "This finding reports the observed indicator series only."
                ),
                claim_type="fact",
                evidence_refs=["macro-rates-series"],
                importance="high",
                confidence_label="high",
            ),
            AgentFindingInput(
                heading="DEMO DATA — Observed US inflation & real GDP growth",
                body=(
                    "DEMO DATA: Observed US Core CPI stands at 2.6% YoY (Nov 2026) and US real GDP growth "
                    "at 2.1% annualized (Q3 2026)."
                ),
                claim_type="fact",
                evidence_refs=["macro-cpi-gdp"],
                importance="high",
                confidence_label="high",
            ),
            AgentFindingInput(
                heading="DEMO DATA — Inferred macro regime: Restrictive Policy / Moderating Inflation",
                body=(
                    f"DEMO DATA (Interpretation): Taken together, 4.25% policy rates, 2.6% Core CPI, and "
                    f"2.1% real GDP growth indicate a restrictive policy / moderating inflation regime for "
                    f"{company.sector or 'US equities'}. Regime classification is interpretive and does not "
                    "guarantee company-level outcomes."
                ),
                claim_type="interpretation",
                evidence_refs=["macro-rates-series", "macro-cpi-gdp"],
                importance="medium",
                confidence_label="medium",
            ),
        ]

        output = SpecialistOutput(
            agent="macro",
            status="completed",
            summary=(
                "DEMO DATA: Observed US macro indicators show 4.25% policy rate, 2.6% Core CPI, "
                "and 2.1% real GDP growth; inferred regime is Restrictive Policy / Moderating Inflation."
            ),
            findings=findings,
            metrics=[
                MetricItem(
                    name="us_policy_rate",
                    label="US Policy Rate",
                    value=4.25,
                    unit="percent",
                    period="Q4 2026 (DEMO)",
                    as_of=now - timedelta(days=10),
                    explanation=(
                        "Benchmark central bank overnight rate; influences borrowing costs and "
                        "how future earnings are discounted."
                    ),
                    is_demo=True,
                ),
                MetricItem(
                    name="us_core_cpi_yoy",
                    label="US Core CPI (YoY)",
                    value=2.6,
                    unit="percent",
                    period="Nov 2026 (DEMO)",
                    as_of=now - timedelta(days=18),
                    explanation=(
                        "Consumer inflation excluding volatile food and energy prices; "
                        "tracked closely for monetary policy direction."
                    ),
                    is_demo=True,
                ),
                MetricItem(
                    name="us_real_gdp_growth",
                    label="US Real GDP Growth",
                    value=2.1,
                    unit="percent",
                    period="Q3 2026 (DEMO)",
                    as_of=now - timedelta(days=18),
                    explanation=(
                        "Inflation-adjusted annualized pace of US economic output growth."
                    ),
                    is_demo=True,
                ),
            ],
            limitations=[
                "DEMO DATA: Macro indicators are synthetic educational values scoped to the United States.",
            ],
            source_ids=["macro-rates-series", "macro-cpi-gdp"],
            raw_evidence=[ev_rates, ev_gdp],
        )
        separated, _ = enforce_macro_separation(
            output,
            company=company,
            reference_time=now,
        )
        return separated


class MockLLMProvider:
    """Deterministic synthesis generator that reconciles specialist outputs offline."""

    async def synthesize_research(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
        specialist_outputs: list[SpecialistOutput],
        validation_warnings: list[str],
    ) -> SynthesisOutput:
        completed = [item for item in specialist_outputs if item.status == "completed"]
        failed = [item for item in specialist_outputs if item.status != "completed"]

        if not completed:
            return SynthesisOutput(
                outlook="insufficient_evidence",
                executive_summary=(
                    f"DEMO DATA: Research synthesis for {company.symbol} could not be completed "
                    "because all specialist agents failed or returned no validated evidence."
                ),
                bull_case=[],
                base_case=[],
                bear_case=[],
                key_risks=["All specialist research branches failed to return evidence."],
                disagreements=[],
                limitations=validation_warnings
                + ["No specialist outputs were available for synthesis."],
            )

        completed_names = ", ".join(item.agent for item in completed)
        partial_note = ""
        if failed:
            failed_names = ", ".join(item.agent for item in failed)
            partial_note = f" Note: this is a partial report because the {failed_names} branch(es) did not complete."

        outlook: str = "mixed"
        if len(completed) == 1:
            outlook = "cautious"

        disagreements: list[DisagreementItem] = []
        completed_agents = {item.agent for item in completed}
        if "market" in completed_agents and "news" in completed_agents:
            disagreements.append(
                DisagreementItem(
                    topic="Near-term margin trajectory vs. valuation premium",
                    perspectives=[
                        "Market Intelligence notes strong trailing 24.8% operating margin and 11.4% revenue growth.",
                        "News & Sentiment flags industry commentary warning of component cost pressure over upcoming quarters.",
                    ],
                    summary=(
                        "Trailing fundamentals appear resilient, while forward commentary introduces "
                        "margin uncertainty relative to a 26.5x forward P/E multiple."
                    ),
                )
            )

        limitations = list(validation_warnings)
        for item in completed:
            limitations.extend(item.limitations)
        for item in failed:
            limitations.append(
                f"Specialist '{item.agent}' failed ({item.error_code or 'UNAVAILABLE'}); findings omitted."
            )

        # Deduplicate limitations while preserving order
        seen_limits: set[str] = set()
        unique_limitations: list[str] = []
        for lim in limitations:
            if lim not in seen_limits:
                seen_limits.add(lim)
                unique_limitations.append(lim)

        return SynthesisOutput(
            outlook=outlook,  # type: ignore[arg-type]
            executive_summary=(
                f"DEMO DATA — Educational Research Synthesis for {company.name} ({company.symbol}) "
                f"[{mode.upper()} mode]: Based on completed specialist work ({completed_names}), "
                f"illustrative evidence points to constructive enterprise demand and steady margins, "
                f"balanced against valuation premium and input-cost caution.{partial_note} "
                "This synthesis organizes evidence for learning and is not investment advice."
            ),
            bull_case=[
                f"DEMO DATA: Sustained enterprise adoption supports double-digit revenue growth for {company.symbol}.",
                "DEMO DATA: High operating margin provides flexibility if US real GDP growth holds near 2.1%.",
            ],
            base_case=[
                f"DEMO DATA: {company.symbol} delivers moderate revenue expansion with stable margins while valuation consolidates.",
                "DEMO DATA: Benchmark policy rates near 4.25% keep market focus on cash-flow durability.",
            ],
            bear_case=[
                "DEMO DATA: Component cost inflation compresses gross margins faster than enterprise contracts offset.",
                "DEMO DATA: Higher-for-longer interest rates pressure above-average forward P/E multiples.",
            ],
            key_risks=[
                "DEMO DATA: Input-cost inflation and margin sensitivity.",
                "DEMO DATA: Valuation compression under restrictive monetary policy.",
                "DEMO DATA: Synthetic fixture boundary — live filings and quotes are not connected in mock mode.",
            ],
            disagreements=disagreements,
            limitations=unique_limitations,
            methodology_version="1.0",
        )
