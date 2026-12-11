"""Tests for LangGraph parallel execution, partial failures, and retry behavior."""

import uuid

import pytest

from app.orchestration.graph import OrchestratorConfig, ResearchOrchestrator
from app.providers.factory import ProviderBundle
from app.providers.mock import (
    MockLLMProvider,
    MockMacroProvider,
    MockMarketDataProvider,
    MockNewsProvider,
)
from app.schemas.research import CompanyContext, ResearchMode, SpecialistOutput


class _FailingNewsProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def fetch_news_sentiment(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        self.calls += 1
        raise RuntimeError("Simulated news provider outage")


class _FailingMarketProvider(MockMarketDataProvider):
    async def fetch_market_intelligence(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        raise RuntimeError("Simulated market provider outage")


class _FailingMacroProvider:
    async def fetch_macro_context(
        self,
        company: CompanyContext,
        question: str,
        mode: ResearchMode,
    ) -> SpecialistOutput:
        raise RuntimeError("Simulated macro provider outage")


@pytest.mark.asyncio
async def test_orchestrator_all_success_mock_flow() -> None:
    events: list[tuple[str, str | None]] = []

    async def capture(event_type, status, message, agent, payload) -> None:
        events.append((event_type, agent))

    bundle = ProviderBundle(
        market=MockMarketDataProvider(),
        news=MockNewsProvider(),
        macro=MockMacroProvider(),
        llm=MockLLMProvider(),
        mode="mock",
    )
    orch = ResearchOrchestrator(providers=bundle, emit_event=capture)
    state = await orch.run(
        run_id=uuid.uuid4(),
        ticker="DEMO",
        research_question="What are the primary drivers and risks for DEMO?",
        mode="quick",
    )

    assert state.get("error_code") is None
    assert state["coverage_percent"] == 100
    assert state["reliability"].overall_score is not None
    assert 0 <= state["reliability"].overall_score <= 100
    assert state["synthesis"].outlook == "mixed"
    assert ("run.started", None) in events
    assert ("evidence.validated", None) in events
    assert ("reliability.calculated", None) in events


@pytest.mark.asyncio
async def test_orchestrator_partial_failure_retries_and_completes() -> None:
    failing_news = _FailingNewsProvider()
    bundle = ProviderBundle(
        market=MockMarketDataProvider(),
        news=failing_news,
        macro=MockMacroProvider(),
        llm=MockLLMProvider(),
        mode="mock",
    )
    orch = ResearchOrchestrator(
        providers=bundle,
        config=OrchestratorConfig(agent_max_retries=1),
    )
    state = await orch.run(
        run_id=uuid.uuid4(),
        ticker="AAPL",
        research_question="How resilient is AAPL under macro uncertainty?",
        mode="quick",
    )

    # Retry exhaustion: 1 initial + 1 retry = 2 calls
    assert failing_news.calls == 2
    assert state.get("error_code") is None
    assert state["coverage_percent"] == 67
    assert any("partial report" in state["synthesis"].executive_summary.lower() for _ in [1])
    failed_outputs = [o for o in state["specialist_outputs"] if o.status == "failed"]
    assert len(failed_outputs) == 1
    assert failed_outputs[0].agent == "news"


@pytest.mark.asyncio
async def test_orchestrator_all_specialists_fail_marks_run_failed() -> None:
    bundle = ProviderBundle(
        market=_FailingMarketProvider(),
        news=_FailingNewsProvider(),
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
        ticker="DEMO",
        research_question="Should fail cleanly when all specialists fail",
        mode="quick",
    )
    assert state.get("error_code") is not None
    assert state.get("synthesis") is None
