"""LangGraph parallel research orchestrator.

Topology:
  initialize_run -> resolve_company
    ├─(parallel fan-out)─> market_intelligence
    ├─(parallel fan-out)─> news_sentiment
    └─(parallel fan-out)─> macroeconomic_context -> macro_regime_inference
    ──(fan-in join)──> validate_and_normalize
      ├─(all failed)──> fail_run
      └─(>=1 ok)──────> research_synthesis -> calculate_reliability -> persist_report
"""

from __future__ import annotations

import asyncio
import logging
import operator
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.errors import AppError
from app.core.logging import redact_secrets, run_id_ctx
from app.domain.evidence.validator import ValidationResult, validate_and_normalize_evidence
from app.domain.macro.regime import build_observed_indicators, enforce_macro_separation
from app.domain.reliability.engine import calculate_reliability
from app.prompts.macro import MACRO_PROMPT_VERSION
from app.providers.factory import ProviderBundle
from app.schemas.research import (
    AgentType,
    CompanyContext,
    MacroContextAnalysis,
    ReliabilitySummary,
    ResearchMode,
    SpecialistOutput,
    SynthesisOutput,
)

logger = logging.getLogger(__name__)

EventCallback = Callable[[str, str, str, AgentType | None, dict[str, Any]], Awaitable[None]]


def _merge_specialist_outputs(
    existing: list[SpecialistOutput],
    incoming: list[SpecialistOutput],
) -> list[SpecialistOutput]:
    """Idempotent reducer merging specialist outputs by agent key."""
    order = {"market": 0, "news": 1, "macro": 2}
    merged: dict[str, SpecialistOutput] = {item.agent: item for item in existing}
    for item in incoming:
        merged[item.agent] = item
    return sorted(merged.values(), key=lambda item: order.get(item.agent, 99))


class ResearchGraphState(TypedDict, total=False):
    """Typed LangGraph state shared across nodes."""

    run_id: str
    ticker: str
    research_question: str
    mode: ResearchMode
    company: CompanyContext | None
    specialist_outputs: Annotated[list[SpecialistOutput], _merge_specialist_outputs]
    agent_warnings: Annotated[list[str], operator.add]
    macro_raw_output: SpecialistOutput | None
    macro_started_ts: float | None
    macro_analysis: MacroContextAnalysis | None
    validation: ValidationResult | None
    synthesis: SynthesisOutput | None
    reliability: ReliabilitySummary | None
    coverage_percent: int
    error_code: str | None
    error_message: str | None
    cancelled: bool


@dataclass(slots=True)
class OrchestratorConfig:
    """Execution bounds and persistence/event hooks."""

    run_timeout_seconds: int = 240
    agent_timeout_seconds: int = 45
    agent_max_retries: int = 1
    reference_time: datetime | None = None
    macro_prompt_version: str = MACRO_PROMPT_VERSION
    macro_regime_inference_enabled: bool = True
    macro_min_indicators_for_regime: int = 2
    macro_stale_days_threshold: int = 45


class ResearchOrchestrator:
    """Builds and runs the LangGraph state machine for one research run."""

    def __init__(
        self,
        providers: ProviderBundle,
        emit_event: EventCallback | None = None,
        is_cancelled: Callable[[uuid.UUID], bool] | None = None,
        config: OrchestratorConfig | None = None,
    ) -> None:
        self._providers = providers
        self._emit = emit_event
        self._is_cancelled = is_cancelled
        self._config = config or OrchestratorConfig()
        self._graph = self._compile_graph()

    async def _publish(
        self,
        event_type: str,
        status: str,
        message: str,
        agent: AgentType | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        if self._emit is not None:
            await self._emit(event_type, status, message, agent, payload or {})

    async def _run_with_retry(
        self,
        coro_factory: Callable[[], Awaitable[Any]],
        agent: AgentType,
    ) -> Any:
        attempts = self._config.agent_max_retries + 1
        last_exc: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                return await asyncio.wait_for(
                    coro_factory(),
                    timeout=self._config.agent_timeout_seconds,
                )
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Agent attempt %s/%s failed: %s",
                    attempt,
                    attempts,
                    redact_secrets(str(exc)),
                    extra={"agent": agent, "status": "retrying"},
                )
                if attempt < attempts:
                    await asyncio.sleep(0.05 * attempt)
        assert last_exc is not None
        raise last_exc

    def _compile_graph(self) -> Any:
        builder = StateGraph(ResearchGraphState)
        builder.add_node("initialize_run", self._node_initialize_run)
        builder.add_node("resolve_company", self._node_resolve_company)
        builder.add_node("dispatch_specialists", self._node_dispatch_specialists)
        builder.add_node("market_intelligence", self._node_market)
        builder.add_node("news_sentiment", self._node_news)
        builder.add_node("macroeconomic_context", self._node_macro)
        builder.add_node("macro_regime_inference", self._node_macro_regime)
        builder.add_node("validate_and_normalize", self._node_validate)
        builder.add_node("research_synthesis", self._node_synthesis)
        builder.add_node("calculate_reliability", self._node_reliability)
        builder.add_node("fail_run", self._node_fail)

        builder.add_edge(START, "initialize_run")
        builder.add_edge("initialize_run", "resolve_company")
        builder.add_conditional_edges(
            "resolve_company",
            self._route_after_resolve,
            {
                "fan_out": "dispatch_specialists",
                "fail": "fail_run",
            },
        )
        builder.add_edge("dispatch_specialists", "market_intelligence")
        builder.add_edge("dispatch_specialists", "news_sentiment")
        builder.add_edge("dispatch_specialists", "macroeconomic_context")
        builder.add_edge("macroeconomic_context", "macro_regime_inference")
        builder.add_edge(
            ["market_intelligence", "news_sentiment", "macro_regime_inference"],
            "validate_and_normalize",
        )
        builder.add_conditional_edges(
            "validate_and_normalize",
            self._route_after_validate,
            {
                "synthesize": "research_synthesis",
                "fail": "fail_run",
            },
        )
        builder.add_edge("research_synthesis", "calculate_reliability")
        builder.add_edge("calculate_reliability", END)
        builder.add_edge("fail_run", END)
        return builder.compile()

    def _route_after_resolve(self, state: ResearchGraphState) -> str:
        if state.get("error_code") or state.get("cancelled"):
            return "fail"
        return "fan_out"

    def _route_after_validate(self, state: ResearchGraphState) -> str:
        if state.get("error_code") or state.get("cancelled"):
            return "fail"
        completed = [o for o in state.get("specialist_outputs", []) if o.status == "completed"]
        if not completed:
            return "fail"
        return "synthesize"

    async def _node_initialize_run(self, state: ResearchGraphState) -> dict[str, Any]:
        run_id_ctx.set(state["run_id"])
        await self._publish(
            "run.started",
            "running",
            f"Starting {state['mode']} research pipeline for {state['ticker']}.",
            payload={"ticker": state["ticker"], "mode": state["mode"]},
        )
        return {"cancelled": False, "error_code": None, "error_message": None}

    async def _node_resolve_company(self, state: ResearchGraphState) -> dict[str, Any]:
        try:
            company = await self._run_with_retry(
                lambda: self._providers.market.resolve_company(state["ticker"]),
                agent="market",
            )
            await self._publish(
                "agent.progress",
                "running",
                f"Resolved {company.symbol} ({company.name}, {company.exchange}).",
                payload={"company_name": company.name, "exchange": company.exchange},
            )
            return {"company": company}
        except AppError as exc:
            return {"error_code": exc.code, "error_message": exc.message}
        except Exception as exc:
            return {
                "error_code": "COMPANY_RESOLUTION_FAILED",
                "error_message": redact_secrets(str(exc)) or "Failed to resolve ticker.",
            }

    async def _node_dispatch_specialists(self, _state: ResearchGraphState) -> dict[str, Any]:
        """Fan-out join point that launches the three independent specialist branches."""
        return {}

    async def _execute_specialist(
        self,
        state: ResearchGraphState,
        agent: AgentType,
        coro_factory: Callable[[CompanyContext], Awaitable[SpecialistOutput]],
        label: str,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        company = state.get("company")
        if company is None:
            return {}

        if self._is_cancelled and self._is_cancelled(uuid.UUID(state["run_id"])):
            return {
                "cancelled": True,
                "specialist_outputs": [
                    SpecialistOutput(
                        agent=agent,  # type: ignore[arg-type]
                        status="skipped",
                        summary=f"{label} skipped due to cancellation.",
                        error_code="RUN_CANCELLED",
                    )
                ],
            }

        await self._publish(
            "agent.started",
            "running",
            f"{label} agent started.",
            agent=agent,
        )
        try:
            output: SpecialistOutput = await self._run_with_retry(
                lambda: coro_factory(company),
                agent=agent,
            )
            duration_ms = int((time.perf_counter() - started) * 1000)
            await self._publish(
                "agent.completed",
                "completed",
                f"{label} agent completed.",
                agent=agent,
                payload={"duration_ms": duration_ms, "evidence_count": len(output.raw_evidence)},
            )
            return {"specialist_outputs": [output]}
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            err_code = exc.code if isinstance(exc, AppError) else f"{agent.upper()}_AGENT_ERROR"
            safe_msg = redact_secrets(str(exc)) or f"{label} specialist failed."
            logger.error(
                "Specialist agent failed: %s",
                safe_msg,
                extra={"agent": agent, "duration_ms": duration_ms, "status": "failed"},
            )
            await self._publish(
                "agent.failed",
                "failed",
                f"{label} agent failed: {safe_msg}",
                agent=agent,
                payload={"error_code": err_code, "duration_ms": duration_ms},
            )
            return {
                "specialist_outputs": [
                    SpecialistOutput(
                        agent=agent,  # type: ignore[arg-type]
                        status="failed",
                        summary=f"{label} data unavailable due to provider/execution error.",
                        limitations=[f"{label} unavailable: {safe_msg}"],
                        error_code=err_code,
                    )
                ]
            }

    async def _node_market(self, state: ResearchGraphState) -> dict[str, Any]:
        return await self._execute_specialist(
            state,
            "market",
            lambda company: self._providers.market.fetch_market_intelligence(
                company, state["research_question"], state["mode"]
            ),
            "Market Intelligence",
        )

    async def _node_news(self, state: ResearchGraphState) -> dict[str, Any]:
        return await self._execute_specialist(
            state,
            "news",
            lambda company: self._providers.news.fetch_news_sentiment(
                company, state["research_question"], state["mode"]
            ),
            "News & Sentiment",
        )

    def _effective_reference_time(self) -> datetime | None:
        if self._config.reference_time is not None:
            return self._config.reference_time
        if self._providers.mode == "mock":
            # Align mock reference clock with deterministic fixture clock (2026-12-10T12:00:00Z)
            return datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
        return None

    async def _node_macro(self, state: ResearchGraphState) -> dict[str, Any]:
        started = time.perf_counter()
        company = state.get("company")
        if company is None:
            return {}

        if self._is_cancelled and self._is_cancelled(uuid.UUID(state["run_id"])):
            skipped_output = SpecialistOutput(
                agent="macro",
                status="skipped",
                summary="Macroeconomic Context skipped due to cancellation.",
                error_code="RUN_CANCELLED",
                macro_analysis=MacroContextAnalysis(
                    prompt_version=self._config.macro_prompt_version,
                    data_status="unavailable",
                    observed_indicators=[],
                    inferred_regime=None,
                    separation_enforced=True,
                    warnings=["Macroeconomic Context skipped due to cancellation."],
                ),
            )
            return {
                "cancelled": True,
                "specialist_outputs": [skipped_output],
                "macro_raw_output": skipped_output,
                "macro_analysis": skipped_output.macro_analysis,
            }

        await self._publish(
            "agent.started",
            "running",
            "Macroeconomic Context agent started.",
            agent="macro",
        )
        try:
            raw_output: SpecialistOutput = await self._run_with_retry(
                lambda: self._providers.macro.fetch_macro_context(
                    company, state["research_question"], state["mode"]
                ),
                agent="macro",
            )
            if raw_output.status != "completed":
                duration_ms = int((time.perf_counter() - started) * 1000)
                failed_analysis = MacroContextAnalysis(
                    prompt_version=self._config.macro_prompt_version,
                    data_status="unavailable",
                    observed_indicators=[],
                    inferred_regime=None,
                    separation_enforced=True,
                    warnings=list(raw_output.limitations),
                )
                normalized = raw_output.model_copy(update={"macro_analysis": failed_analysis})
                await self._publish(
                    "agent.failed",
                    "failed",
                    f"Macroeconomic Context agent failed: {normalized.summary}",
                    agent="macro",
                    payload={"error_code": normalized.error_code or "MACRO_AGENT_ERROR", "duration_ms": duration_ms},
                )
                return {
                    "specialist_outputs": [normalized],
                    "macro_raw_output": normalized,
                    "macro_analysis": failed_analysis,
                }

            ref_time = self._effective_reference_time()
            observed, data_status, obs_warnings = build_observed_indicators(
                raw_output,
                reference_time=ref_time,
                stale_days_threshold=self._config.macro_stale_days_threshold,
            )
            observed_count = sum(1 for ind in observed if ind.value is not None and ind.status != "missing")
            missing_count = len(observed) - observed_count
            await self._publish(
                "agent.progress",
                "running",
                (
                    f"Observed {observed_count}/{len(observed)} macro indicator(s) ({data_status}); "
                    "evaluating inferred market regime separately."
                ),
                agent="macro",
                payload={
                    "observed_count": observed_count,
                    "missing_count": missing_count,
                    "data_status": data_status,
                },
            )
            return {
                "macro_raw_output": raw_output,
                "macro_started_ts": started,
                "agent_warnings": obs_warnings,
            }
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            err_code = exc.code if isinstance(exc, AppError) else "MACRO_AGENT_ERROR"
            safe_msg = redact_secrets(str(exc)) or "Macroeconomic Context specialist failed."
            logger.error(
                "Specialist agent failed: %s",
                safe_msg,
                extra={"agent": "macro", "duration_ms": duration_ms, "status": "failed"},
            )
            await self._publish(
                "agent.failed",
                "failed",
                f"Macroeconomic Context agent failed: {safe_msg}",
                agent="macro",
                payload={"error_code": err_code, "duration_ms": duration_ms},
            )
            failed_analysis = MacroContextAnalysis(
                prompt_version=self._config.macro_prompt_version,
                data_status="unavailable",
                observed_indicators=[],
                inferred_regime=None,
                separation_enforced=True,
                warnings=[f"Macroeconomic Context unavailable: {safe_msg}"],
            )
            failed_output = SpecialistOutput(
                agent="macro",
                status="failed",
                summary="Macroeconomic Context data unavailable due to provider/execution error.",
                limitations=[f"Macroeconomic Context unavailable: {safe_msg}"],
                error_code=err_code,
                macro_analysis=failed_analysis,
            )
            return {
                "specialist_outputs": [failed_output],
                "macro_raw_output": failed_output,
                "macro_analysis": failed_analysis,
                "agent_warnings": [f"Macroeconomic Context unavailable: {safe_msg}"],
            }

    async def _node_macro_regime(self, state: ResearchGraphState) -> dict[str, Any]:
        """Infer and validate macro market regime separately from observed indicators."""
        macro_raw = state.get("macro_raw_output")
        if macro_raw is None or macro_raw.status != "completed":
            return {}

        company = state.get("company")
        ref_time = self._effective_reference_time()
        started = state.get("macro_started_ts") or time.perf_counter()
        extra_warnings: list[str] = []

        observed, data_status, _ = build_observed_indicators(
            macro_raw,
            reference_time=ref_time,
            stale_days_threshold=self._config.macro_stale_days_threshold,
        )

        working_output = macro_raw
        infer_fn = getattr(self._providers.llm, "infer_macro_regime", None)
        if (
            self._config.macro_regime_inference_enabled
            and callable(infer_fn)
            and company is not None
        ):
            try:
                candidate_regime, llm_warnings = await asyncio.wait_for(
                    infer_fn(
                        company=company,
                        question=state["research_question"],
                        mode=state["mode"],
                        observed_indicators=observed,
                        data_status=data_status,
                        limitations=macro_raw.limitations,
                        min_indicators_for_regime=self._config.macro_min_indicators_for_regime,
                    ),
                    timeout=self._config.agent_timeout_seconds,
                )
                extra_warnings.extend(llm_warnings)
                working_output = macro_raw.model_copy(
                    update={
                        "macro_analysis": MacroContextAnalysis(
                            prompt_version=self._config.macro_prompt_version,
                            data_status=data_status,
                            observed_indicators=observed,
                            inferred_regime=candidate_regime,
                            separation_enforced=True,
                            warnings=list(llm_warnings),
                        )
                    }
                )
            except Exception as exc:
                safe_err = redact_secrets(str(exc)) or type(exc).__name__
                extra_warnings.append(
                    f"Macro regime inference step encountered an error ({safe_err}); using deterministic fallback."
                )

        separated, sep_warnings = enforce_macro_separation(
            working_output,
            company=company,
            reference_time=ref_time,
            stale_days_threshold=self._config.macro_stale_days_threshold,
            min_indicators_for_regime=self._config.macro_min_indicators_for_regime,
            prompt_version=self._config.macro_prompt_version,
        )
        all_warnings = list(dict.fromkeys([*extra_warnings, *sep_warnings]))
        if separated.macro_analysis is not None and all_warnings:
            merged_analysis = separated.macro_analysis.model_copy(
                update={"warnings": list(dict.fromkeys([*separated.macro_analysis.warnings, *all_warnings]))}
            )
            separated = separated.model_copy(update={"macro_analysis": merged_analysis})

        duration_ms = int((time.perf_counter() - started) * 1000)
        regime_cls = (
            separated.macro_analysis.inferred_regime.classification
            if separated.macro_analysis and separated.macro_analysis.inferred_regime
            else None
        )
        await self._publish(
            "agent.completed",
            "completed",
            "Macroeconomic Context agent completed.",
            agent="macro",
            payload={
                "duration_ms": duration_ms,
                "evidence_count": len(separated.raw_evidence),
                "data_status": separated.macro_analysis.data_status if separated.macro_analysis else "unavailable",
                "regime_classification": regime_cls,
                "separation_enforced": True,
            },
        )
        return {
            "specialist_outputs": [separated],
            "macro_analysis": separated.macro_analysis,
            "agent_warnings": all_warnings,
        }

    async def _node_validate(self, state: ResearchGraphState) -> dict[str, Any]:
        outputs = state.get("specialist_outputs", [])
        completed = [o for o in outputs if o.status == "completed"]
        if not completed:
            first_err = next((o.error_code for o in outputs if o.error_code), "ALL_AGENTS_FAILED")
            return {
                "error_code": first_err,
                "error_message": "All three specialist research agents failed; no report can be synthesized.",
            }

        ref_time = self._effective_reference_time()

        # Defense in depth: ensure macro outputs always obey observation/inference separation
        normalized_outputs: list[SpecialistOutput] = []
        macro_analysis = state.get("macro_analysis")
        extra_warnings = list(state.get("agent_warnings", []))
        for item in outputs:
            if item.agent == "macro":
                checked, chk_warnings = enforce_macro_separation(
                    item,
                    company=state.get("company"),
                    reference_time=ref_time,
                    stale_days_threshold=self._config.macro_stale_days_threshold,
                    min_indicators_for_regime=self._config.macro_min_indicators_for_regime,
                    prompt_version=self._config.macro_prompt_version,
                )
                normalized_outputs.append(checked)
                macro_analysis = checked.macro_analysis
                extra_warnings.extend(chk_warnings)
            else:
                normalized_outputs.append(item)

        validation = validate_and_normalize_evidence(normalized_outputs, reference_time=ref_time)
        for warning in extra_warnings:
            if warning not in validation.warnings:
                validation.warnings.append(warning)

        coverage_percent = round((len(completed) / 3) * 100)
        await self._publish(
            "evidence.validated",
            "running",
            (
                f"Validated {len(validation.evidence)} unique evidence source(s) "
                f"and {len(validation.claims)} claim(s) ({coverage_percent}% specialist coverage)."
            ),
            payload={
                "evidence_count": len(validation.evidence),
                "duplicates_removed": validation.duplicates_removed,
                "rejected_records": validation.rejected_records,
                "coverage_percent": coverage_percent,
                "macro_data_status": macro_analysis.data_status if macro_analysis else "unavailable",
                "macro_separation_enforced": bool(macro_analysis and macro_analysis.separation_enforced),
            },
        )
        return {
            "specialist_outputs": normalized_outputs,
            "macro_analysis": macro_analysis,
            "validation": validation,
            "coverage_percent": coverage_percent,
        }

    async def _node_synthesis(self, state: ResearchGraphState) -> dict[str, Any]:
        company = state["company"]
        assert company is not None
        validation = state["validation"]
        assert validation is not None
        await self._publish(
            "synthesis.started",
            "running",
            "Reconciling specialist findings into structured research memo.",
            agent="synthesis",
        )
        started = time.perf_counter()
        try:
            synthesis = await self._run_with_retry(
                lambda: self._providers.llm.synthesize_research(
                    company=company,
                    question=state["research_question"],
                    mode=state["mode"],
                    specialist_outputs=state.get("specialist_outputs", []),
                    validation_warnings=validation.warnings,
                ),
                agent="synthesis",
            )
            duration_ms = int((time.perf_counter() - started) * 1000)
            await self._publish(
                "agent.completed",
                "completed",
                "Research Synthesis completed.",
                agent="synthesis",
                payload={"outlook": synthesis.outlook, "duration_ms": duration_ms},
            )
            return {"synthesis": synthesis}
        except Exception as exc:
            err_code = exc.code if isinstance(exc, AppError) else "SYNTHESIS_FAILED"
            safe_msg = redact_secrets(str(exc)) or "Synthesis generation failed."
            await self._publish(
                "agent.failed",
                "failed",
                f"Research Synthesis failed: {safe_msg}",
                agent="synthesis",
                payload={"error_code": err_code},
            )
            return {"error_code": err_code, "error_message": safe_msg}

    async def _node_reliability(self, state: ResearchGraphState) -> dict[str, Any]:
        validation = state["validation"]
        assert validation is not None
        ref_time = self._config.reference_time
        if ref_time is None and self._providers.mode == "mock":
            ref_time = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)

        reliability = calculate_reliability(
            evidence=validation.evidence,
            claims=validation.claims,
            specialist_outputs=state.get("specialist_outputs", []),
            reference_time=ref_time,
        )
        await self._publish(
            "reliability.calculated",
            "running",
            f"Calculated deterministic evidence reliability: {reliability.overall_score}/100.",
            payload={
                "overall_score": reliability.overall_score,
                "formula_version": reliability.formula_version,
            },
        )
        return {"reliability": reliability}

    async def _node_fail(self, state: ResearchGraphState) -> dict[str, Any]:
        err_code = state.get("error_code") or "RUN_FAILED"
        err_msg = state.get("error_message") or "Research run could not be completed."
        await self._publish(
            "run.failed",
            "failed",
            err_msg,
            payload={"error_code": err_code},
        )
        return {"error_code": err_code, "error_message": err_msg}

    async def run(
        self,
        run_id: uuid.UUID,
        ticker: str,
        research_question: str,
        mode: ResearchMode,
    ) -> ResearchGraphState:
        """Execute the full research graph within the configured run timeout."""
        initial_state: ResearchGraphState = {
            "run_id": str(run_id),
            "ticker": ticker,
            "research_question": research_question,
            "mode": mode,
            "specialist_outputs": [],
            "agent_warnings": [],
            "coverage_percent": 0,
        }
        return await asyncio.wait_for(
            self._graph.ainvoke(initial_state),
            timeout=self._config.run_timeout_seconds,
        )
