"""Deterministic unit, negative, boundary, and concurrency tests for macro separation."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.core.logging import redact_secrets
from app.domain.macro.regime import (
    build_observed_indicators,
    enforce_macro_separation,
    infer_macro_regime_deterministic,
    validate_and_sanitize_model_regime_output,
)
from app.orchestration.graph import OrchestratorConfig, ResearchOrchestrator
from app.prompts.macro import (
    MACRO_PROMPT_VERSION,
    MACRO_SYSTEM_PROMPT,
    build_macro_regime_user_prompt,
)
from app.providers.factory import ProviderBundle
from app.providers.live import LiveMacroProvider, _to_float
from app.providers.mock import (
    MockLLMProvider,
    MockMacroProvider,
    MockMarketDataProvider,
    MockNewsProvider,
)
from app.schemas.research import (
    AgentFindingInput,
    CompanyContext,
    MetricItem,
    ObservedMacroIndicator,
    RawEvidenceItem,
    ResearchMode,
    SpecialistOutput,
)


def _sample_company() -> CompanyContext:
    return CompanyContext(
        symbol="DEMO",
        name="DEMO Holdings Inc.",
        exchange="NASDAQ",
        currency="USD",
        sector="Enterprise Software",
        is_demo=True,
    )


def _sample_observed(now: datetime | None = None, *, include_missing: bool = False) -> list[ObservedMacroIndicator]:
    ts = now or datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
    return [
        ObservedMacroIndicator(
            name="fed_funds_rate",
            label="Effective Fed Funds Rate",
            value=4.25,
            unit="%",
            geography="United States",
            period="Monthly",
            as_of=ts - timedelta(days=5),
            status="observed",
            source_ref="macro-fred-rates",
            publisher="FRED",
            is_demo=False,
        ),
        ObservedMacroIndicator(
            name="us_cpi_yoy",
            label="US CPI Inflation (YoY)",
            value=None if include_missing else 2.6,
            unit="%",
            geography="United States",
            period="YoY",
            as_of=None if include_missing else ts - timedelta(days=10),
            status="missing" if include_missing else "observed",
            source_ref="macro-fred-inflation-growth",
            publisher="FRED",
            is_demo=False,
        ),
        ObservedMacroIndicator(
            name="us_real_gdp_growth",
            label="US Real GDP Growth (SAAR)",
            value=None if include_missing else 2.1,
            unit="%",
            geography="United States",
            period="Quarterly",
            as_of=None if include_missing else ts - timedelta(days=15),
            status="missing" if include_missing else "observed",
            source_ref="macro-fred-inflation-growth",
            publisher="FRED",
            is_demo=False,
        ),
    ]


def test_macro_prompt_explicitly_separates_observed_and_regime() -> None:
    assert "OBSERVED INDICATORS (Factual Layer)" in MACRO_SYSTEM_PROMPT
    assert "INFERRED MARKET REGIME (Interpretation / Hypothesis Layer)" in MACRO_SYSTEM_PROMPT
    assert "NEVER fabricate" in MACRO_SYSTEM_PROMPT
    assert "NEVER set `claim_type` to `\"fact\"`" in MACRO_SYSTEM_PROMPT

    user_prompt = build_macro_regime_user_prompt(
        symbol="AAPL",
        company_name="Apple Inc.",
        sector="Technology",
        question="How do rates affect AAPL?",
        mode="quick",
        observed_indicators=[{"name": "fed_funds_rate", "value": 4.25, "status": "observed"}],
        data_status="complete",
        min_indicators_for_regime=2,
        limitations=[],
    )
    assert "INPUT_JSON:" in user_prompt
    assert MACRO_PROMPT_VERSION in user_prompt
    assert "4.25" in user_prompt


@pytest.mark.asyncio
async def test_mock_macro_provider_separates_observed_and_inferred() -> None:
    provider = MockMacroProvider()
    out = await provider.fetch_macro_context(_sample_company(), "Macro risks?", "deep")

    assert out.status == "completed"
    assert out.macro_analysis is not None
    assert out.macro_analysis.separation_enforced is True
    assert out.macro_analysis.data_status == "complete"
    assert len(out.macro_analysis.observed_indicators) == 3
    assert all(ind.status == "observed" and ind.value is not None for ind in out.macro_analysis.observed_indicators)

    regime = out.macro_analysis.inferred_regime
    assert regime is not None
    assert regime.classification == "restrictive_moderating"
    assert regime.claim_type == "interpretation"
    assert regime.confidence_label == "medium"
    assert set(regime.supporting_indicators) == {
        "us_policy_rate",
        "us_core_cpi_yoy",
        "us_real_gdp_growth",
    }
    assert regime.missing_indicators == []

    fact_findings = [f for f in out.findings if f.claim_type == "fact"]
    interp_findings = [f for f in out.findings if f.claim_type == "interpretation"]
    assert len(fact_findings) >= 1
    assert len(interp_findings) >= 1


def test_missing_partial_and_zero_indicators_never_fabricate_values() -> None:
    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
    partial_obs = _sample_observed(now, include_missing=True)

    # Below min_indicators_for_regime=2 -> conservative mixed_uncertain hypothesis at low confidence
    partial_regime = infer_macro_regime_deterministic(
        partial_obs,
        company=_sample_company(),
        min_indicators_for_regime=2,
    )
    assert partial_regime.classification == "mixed_uncertain"
    assert partial_regime.claim_type == "hypothesis"
    assert partial_regime.confidence_label == "low"
    assert partial_regime.supporting_indicators == ["fed_funds_rate"]
    assert set(partial_regime.missing_indicators) == {"us_cpi_yoy", "us_real_gdp_growth"}

    # Zero valid observations -> insufficient_evidence, never guessed
    empty_obs = [ind.model_copy(update={"value": None, "status": "missing"}) for ind in partial_obs]
    zero_regime = infer_macro_regime_deterministic(empty_obs, company=_sample_company())
    assert zero_regime.classification == "insufficient_evidence"
    assert zero_regime.stance == "insufficient_evidence"
    assert zero_regime.confidence_label == "low"
    assert zero_regime.supporting_indicators == []
    assert len(zero_regime.missing_indicators) == 3


def test_stale_indicator_and_non_finite_float_boundaries() -> None:
    assert _to_float("NaN") is None
    assert _to_float("Infinity") is None
    assert _to_float("-inf") is None
    assert _to_float(".") is None
    assert _to_float(True) is None
    assert _to_float("4.25") == 4.25

    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
    out = SpecialistOutput(
        agent="macro",
        status="completed",
        summary="Stale and missing metric check",
        metrics=[
            MetricItem(
                name="fed_funds_rate",
                label="Effective Fed Funds Rate",
                value=4.25,
                unit="%",
                period="Monthly",
                as_of=now - timedelta(days=90),
                is_demo=False,
            ),
            MetricItem(
                name="us_cpi_yoy",
                label="US CPI Inflation (YoY)",
                value=float("nan"),
                unit="%",
                period="YoY",
                as_of=None,
                is_demo=False,
            ),
        ],
    )
    observed, status, warnings = build_observed_indicators(
        out, reference_time=now, stale_days_threshold=45
    )
    assert status == "partial"
    assert observed[0].status == "stale"
    assert observed[1].value is None
    assert observed[1].status == "missing"
    assert len(warnings) == 2


@pytest.mark.parametrize(
    "malformed_payload",
    [
        "not json at all",
        "",
        "[]",
        {"classification": "restrictive_moderating", "label": "X", "stance": "restrictive", "claim_type": "fact", "confidence_label": "high", "summary": "Long enough summary text", "rationale": "Long enough rationale text here.", "supporting_indicators": ["fed_funds_rate"]},
        {"classification": "restrictive_moderating", "label": "X", "stance": "restrictive", "claim_type": "interpretation", "confidence_label": "medium", "summary": "Long enough summary text", "rationale": "Long enough rationale text here.", "supporting_indicators": ["fabricated_indicator"]},
        {"classification": "invalid_enum", "label": "X", "stance": "restrictive", "claim_type": "interpretation", "confidence_label": "medium", "summary": "Long enough summary text", "rationale": "Long enough rationale text here.", "supporting_indicators": ["fed_funds_rate"]},
        {"classification": "restrictive_moderating", "label": "X", "stance": "restrictive", "claim_type": "interpretation", "confidence_label": "medium", "summary": "Long enough summary text", "rationale": "Long enough rationale text here.", "supporting_indicators": []},
    ],
)
def test_malformed_or_ungrounded_model_output_falls_back_cleanly(malformed_payload: Any) -> None:
    observed = _sample_observed()
    regime, warnings = validate_and_sanitize_model_regime_output(
        malformed_payload,
        observed,
        company=_sample_company(),
    )
    assert regime.inference_source == "fallback_rules"
    assert regime.claim_type in {"interpretation", "hypothesis"}
    assert len(warnings) >= 1


def test_enforce_macro_separation_downgrades_conflated_fact_finding() -> None:
    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
    raw = SpecialistOutput(
        agent="macro",
        status="completed",
        summary="Macro summary",
        findings=[
            AgentFindingInput(
                heading="Policy stance & macro regime backdrop",
                body="Current conditions signal a restrictive policy regime for equities.",
                claim_type="fact",  # Conflation bug! Must be downgraded
                evidence_refs=["macro-ev-1"],
                importance="high",
            )
        ],
        metrics=[
            MetricItem(
                name="us_policy_rate",
                label="US Policy Rate",
                value=4.25,
                unit="%",
                period="Q4 2026",
                as_of=now - timedelta(days=5),
                is_demo=True,
            ),
            MetricItem(
                name="us_core_cpi_yoy",
                label="US Core CPI (YoY)",
                value=2.6,
                unit="%",
                period="Nov 2026",
                as_of=now - timedelta(days=5),
                is_demo=True,
            ),
        ],
        raw_evidence=[
            RawEvidenceItem(
                local_id="macro-ev-1",
                url="https://fred.stlouisfed.org/series/FEDFUNDS",
                title="Fed Funds",
                publisher="FRED",
                source_type="macro_release",
                published_at=now - timedelta(days=5),
                retrieved_at=now,
                credibility_tier="primary",
                is_demo=False,
            )
        ],
    )
    enforced, warnings = enforce_macro_separation(raw, company=_sample_company(), reference_time=now)
    assert enforced.macro_analysis is not None
    assert enforced.macro_analysis.separation_enforced is True
    assert any("Downgraded finding" in w for w in warnings)
    # Conflated finding was downgraded; factual observed finding was inserted
    assert any(f.claim_type == "interpretation" for f in enforced.findings)
    assert any(f.claim_type == "fact" for f in enforced.findings)


@pytest.mark.asyncio
async def test_live_macro_provider_partial_and_malformed_fred_without_leaking_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_key = "super_secret_fred_key_999"
    settings = Settings(research_provider_mode="live", macro_data_api_key=secret_key)
    provider = LiveMacroProvider(settings)

    async def fake_get(self: httpx.AsyncClient, url: str, params: dict[str, Any] | None = None, **kwargs: Any) -> httpx.Response:
        series_id = (params or {}).get("series_id")
        req = httpx.Request("GET", f"https://api.stlouisfed.org/fred{url}?series_id={series_id}&api_key={secret_key}")
        if series_id == "FEDFUNDS":
            return httpx.Response(200, request=req, json={"observations": [{"date": "2026-12-01", "value": "4.25"}]})
        if series_id == "DGS10":
            # Simulated single-series HTTP 500 error
            return httpx.Response(500, request=req, text="Upstream failure")
        if series_id == "UNRATE":
            # Malformed non-numeric & bad date
            return httpx.Response(200, request=req, json={"observations": [{"date": "bad-date", "value": "NaN"}, {"date": "2026-11-01", "value": "4.1"}]})
        if series_id == "CPIAUCSL":
            # Malformed JSON structure
            return httpx.Response(200, request=req, json={"observations": "not-a-list"})
        return httpx.Response(200, request=req, json={"observations": [{"date": "2026-10-01", "value": "."}]})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    out = await provider.fetch_macro_context(_sample_company(), "Macro check?", "quick")
    assert out.status == "completed"
    assert out.macro_analysis is not None
    assert out.macro_analysis.data_status == "partial"

    by_name = {m.name: m for m in out.metrics}
    assert by_name["fed_funds_rate"].value == 4.25
    assert by_name["us_unemployment_rate"].value == 4.1
    assert by_name["us_10y_treasury"].value is None
    assert by_name["us_cpi_yoy"].value is None
    assert by_name["us_real_gdp_growth"].value is None

    # Secret key must never appear in limitations, summary, or macro_analysis
    serialized = out.model_dump_json()
    assert secret_key not in serialized

    # Verify redact_secrets catches query-string keys even if not in cached settings
    raw_err = f"Client error for url 'https://api.stlouisfed.org/fred/series/observations?api_key={secret_key}&token=abc123'"
    redacted = redact_secrets(raw_err)
    assert secret_key not in redacted
    assert "abc123" not in redacted


@pytest.mark.asyncio
async def test_live_macro_provider_total_outage_raises_safe_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_key = "another_secret_key_xyz"
    settings = Settings(research_provider_mode="live", macro_data_api_key=secret_key)
    provider = LiveMacroProvider(settings)

    async def failing_get(self: httpx.AsyncClient, url: str, params: dict[str, Any] | None = None, **kwargs: Any) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx.AsyncClient, "get", failing_get)
    with pytest.raises(RuntimeError) as exc_info:
        await provider.fetch_macro_context(_sample_company(), "Macro check?", "quick")
    assert secret_key not in str(exc_info.value)


class _MalformedRegimeLLMProvider(MockLLMProvider):
    """Stub LLM returning a fact-conflating regime output to test orchestrator fallback."""

    async def infer_macro_regime(self, **kwargs: Any) -> tuple[Any, list[str]]:
        observed = kwargs["observed_indicators"]
        return validate_and_sanitize_model_regime_output(
            {
                "classification": "restrictive_moderating",
                "label": "Restrictive",
                "stance": "restrictive",
                "claim_type": "fact",  # Forbidden: must trigger fallback!
                "confidence_label": "high",
                "summary": "Regime presented wrongly as fact.",
                "rationale": "Incorrectly labeled as factual observation.",
                "supporting_indicators": [observed[0].name],
            },
            observed,
            company=kwargs.get("company"),
        )


@pytest.mark.asyncio
async def test_orchestrator_macro_regime_node_and_concurrent_runs() -> None:
    events: list[tuple[str, str | None, dict[str, Any]]] = []

    async def capture(event_type: str, status: str, message: str, agent: str | None, payload: dict[str, Any]) -> None:
        events.append((event_type, agent, payload))

    bundle = ProviderBundle(
        market=MockMarketDataProvider(),
        news=MockNewsProvider(),
        macro=MockMacroProvider(),
        llm=_MalformedRegimeLLMProvider(),
        mode="mock",
    )
    orch = ResearchOrchestrator(
        providers=bundle,
        emit_event=capture,
        config=OrchestratorConfig(agent_max_retries=0),
    )

    state = await orch.run(
        run_id=uuid.uuid4(),
        ticker="DEMO",
        research_question="How does macro interact with DEMO?",
        mode="quick",
    )
    assert state["coverage_percent"] == 100
    assert state["macro_analysis"] is not None
    assert state["macro_analysis"].inferred_regime is not None
    assert state["macro_analysis"].inferred_regime.inference_source == "fallback_rules"
    assert state["macro_analysis"].inferred_regime.claim_type == "interpretation"
    assert any("Rejected model regime output" in w for w in state["validation"].warnings)

    macro_progress = [e for e in events if e[0] == "agent.progress" and e[1] == "macro"]
    macro_completed = [e for e in events if e[0] == "agent.completed" and e[1] == "macro"]
    assert len(macro_progress) == 1
    assert macro_progress[0][2]["data_status"] == "complete"
    assert len(macro_completed) == 1
    assert macro_completed[0][2]["separation_enforced"] is True

    # Concurrent multi-run execution check: zero cross-run state leakage
    tickers = ["DEMO", "AAPL", "MSFT", "NVDA", "GOOGL"]
    concurrent_bundle = ProviderBundle(
        market=MockMarketDataProvider(),
        news=MockNewsProvider(),
        macro=MockMacroProvider(),
        llm=MockLLMProvider(),
        mode="mock",
    )
    concurrent_orch = ResearchOrchestrator(providers=concurrent_bundle)
    results = await asyncio.gather(
        *(
            concurrent_orch.run(
                run_id=uuid.uuid4(),
                ticker=t,
                research_question=f"Evaluate macro exposure and drivers for {t}.",
                mode="quick" if idx % 2 == 0 else "deep",
            )
            for idx, t in enumerate(tickers)
        )
    )
    assert len(results) == len(tickers)
    for expected_ticker, res in zip(tickers, results, strict=True):
        assert res["ticker"] == expected_ticker
        assert res["company"] is not None
        assert res["company"].symbol == expected_ticker
        assert res["coverage_percent"] == 100
        assert len(res["specialist_outputs"]) == 3
        assert res["macro_analysis"] is not None
        assert res["macro_analysis"].separation_enforced is True


class _FailingMacroProvider:
    async def fetch_macro_context(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        raise RuntimeError("Simulated macro outage")


@pytest.mark.asyncio
async def test_orchestrator_macro_failure_preserves_partial_report_without_fabrication() -> None:
    bundle = ProviderBundle(
        market=MockMarketDataProvider(),
        news=MockNewsProvider(),
        macro=_FailingMacroProvider(),
        llm=MockLLMProvider(),
        mode="mock",
    )
    orch = ResearchOrchestrator(
        providers=bundle,
        config=OrchestratorConfig(agent_max_retries=0),
    )
    state = await orch.run(
        run_id=uuid.uuid4(),
        ticker="AAPL",
        research_question="Evaluate AAPL resilience when macro data fails.",
        mode="quick",
    )
    assert state.get("error_code") is None
    assert state["coverage_percent"] == 67
    assert state["macro_analysis"] is not None
    assert state["macro_analysis"].data_status == "unavailable"
    assert state["macro_analysis"].observed_indicators == []
    assert state["macro_analysis"].inferred_regime is None
