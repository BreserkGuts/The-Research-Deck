"""Use-case orchestration service connecting API routes, LangGraph, and repositories."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ProviderNotConfiguredError
from app.core.logging import redact_secrets, run_id_ctx
from app.db.models import ResearchRun, RunEvent
from app.db.session import get_session_factory
from app.domain.reliability.engine import DIMENSION_META
from app.orchestration.graph import OrchestratorConfig, ResearchOrchestrator
from app.providers.factory import ProviderBundle, build_providers
from app.repositories.research_repo import ResearchRepository
from app.schemas.research import (
    AgentExecutionSummary,
    AgentType,
    ClaimEvidenceLink,
    ClaimItem,
    CompanyContext,
    CreateResearchRunRequest,
    CreateResearchRunResponse,
    DisagreementItem,
    EvidenceItem,
    FindingItem,
    MacroContextAnalysis,
    MetricItem,
    ReliabilityDimensionDetail,
    ReliabilitySummary,
    ReportResponse,
    RunEventResponse,
    RunListResponse,
    RunSummaryResponse,
)
from app.services.event_broker import event_broker

logger = logging.getLogger(__name__)

# Track active background tasks and cancellation requests in-process
_ACTIVE_TASKS: dict[uuid.UUID, asyncio.Task[None]] = {}
_CANCELLED_RUNS: set[uuid.UUID] = set()


def _event_to_schema(event: RunEvent) -> RunEventResponse:
    return RunEventResponse(
        id=event.id,
        seq=event.seq,
        run_id=event.run_id,
        event_type=event.event_type,
        status=event.status,
        message=event.message,
        agent_type=event.agent_type,  # type: ignore[arg-type]
        payload=event.payload_json or {},
        created_at=event.created_at,
    )


def _agent_to_summary(agent_row: Any) -> AgentExecutionSummary:
    metrics: list[MetricItem] = []
    macro_analysis: MacroContextAnalysis | None = None
    if agent_row.output_json and isinstance(agent_row.output_json, dict):
        raw_metrics = agent_row.output_json.get("metrics", [])
        metrics = [MetricItem.model_validate(m) for m in raw_metrics]
        raw_macro = agent_row.output_json.get("macro_analysis")
        if raw_macro is not None:
            try:
                macro_analysis = MacroContextAnalysis.model_validate(raw_macro)
            except Exception:
                macro_analysis = None
    return AgentExecutionSummary(
        agent_type=agent_row.agent_type,
        status=agent_row.status,
        started_at=agent_row.started_at,
        completed_at=agent_row.completed_at,
        duration_ms=agent_row.duration_ms,
        summary=agent_row.summary,
        limitations=list(agent_row.limitations or []),
        metrics=metrics,
        macro_analysis=macro_analysis,
        error_code=agent_row.error_code,
    )


class ResearchService:
    """Coordinates run lifecycle, background execution, report mapping, and exports."""

    def __init__(self, repo: ResearchRepository | None = None) -> None:
        self._repo = repo or ResearchRepository()

    def _run_to_summary(self, run: ResearchRun) -> RunSummaryResponse:
        is_demo = bool(run.config_snapshot.get("provider_mode", "mock") == "mock")
        overall_rel = run.reliability_score.overall_score if run.reliability_score else None
        outlook = run.synthesis_report.outlook if run.synthesis_report else None
        order = {"market": 0, "news": 1, "macro": 2, "synthesis": 3}
        agents = sorted(
            [_agent_to_summary(a) for a in run.agent_executions],
            key=lambda item: order.get(item.agent_type, 99),
        )
        return RunSummaryResponse(
            id=run.id,
            ticker=run.ticker,
            company_name=run.company_name,
            exchange=run.exchange,
            currency=run.currency,
            research_question=run.research_question,
            mode=run.mode,  # type: ignore[arg-type]
            status=run.status,  # type: ignore[arg-type]
            coverage_percent=run.coverage_percent,
            is_demo=is_demo,
            overall_reliability=overall_rel,
            outlook=outlook,  # type: ignore[arg-type]
            created_at=run.created_at,
            started_at=run.started_at,
            completed_at=run.completed_at,
            error_code=run.error_code,
            error_message=run.error_message,
            agents=agents,
        )

    def create_run(
        self,
        db: Session,
        request: CreateResearchRunRequest,
        settings: Settings | None = None,
    ) -> CreateResearchRunResponse:
        cfg = settings or get_settings()
        if cfg.research_provider_mode == "live":
            missing = cfg.missing_live_keys()
            if missing:
                raise ProviderNotConfiguredError("research", ", ".join(missing))

        snapshot = {
            "provider_mode": cfg.research_provider_mode,
            "llm_provider": cfg.llm_provider,
            "formula_version": "1.0",
            "macro_prompt_version": cfg.macro_prompt_version,
        }
        run = self._repo.create_run(
            db,
            ticker=request.ticker,
            research_question=request.research_question,
            mode=request.mode,
            config_snapshot=snapshot,
        )
        return CreateResearchRunResponse(
            id=run.id,
            ticker=run.ticker,
            status=run.status,  # type: ignore[arg-type]
            mode=run.mode,  # type: ignore[arg-type]
            created_at=run.created_at,
            stream_url=f"/api/v1/research-runs/{run.id}/stream",
        )

    def schedule_run_execution(
        self,
        run_id: uuid.UUID,
        providers: ProviderBundle | None = None,
        settings: Settings | None = None,
    ) -> asyncio.Task[None]:
        task = asyncio.create_task(
            self.execute_run(run_id=run_id, providers=providers, settings=settings),
            name=f"research-run-{run_id}",
        )
        _ACTIVE_TASKS[run_id] = task
        task.add_done_callback(lambda _t: _ACTIVE_TASKS.pop(run_id, None))
        return task

    async def execute_run(
        self,
        run_id: uuid.UUID,
        providers: ProviderBundle | None = None,
        settings: Settings | None = None,
    ) -> None:
        """Execute a queued run asynchronously using LangGraph and persist outputs."""
        cfg = settings or get_settings()
        bundle = providers or build_providers(cfg)
        session_factory = get_session_factory()
        run_id_ctx.set(str(run_id))

        with session_factory() as db:
            run = self._repo.mark_run_running(db, run_id)
            ticker = run.ticker
            question = run.research_question
            mode = run.mode

        async def emit_event(
            event_type: str,
            status: str,
            message: str,
            agent: AgentType | None,
            payload: dict[str, Any],
        ) -> None:
            with session_factory() as db_sess:
                if agent is not None and event_type in {
                    "agent.started",
                    "agent.completed",
                    "agent.failed",
                }:
                    agent_status = (
                        "running"
                        if event_type == "agent.started"
                        else ("completed" if event_type == "agent.completed" else "failed")
                    )
                    self._repo.mark_agent_state(
                        db_sess,
                        run_id,
                        agent,
                        agent_status,
                        duration_ms=payload.get("duration_ms"),
                        error_code=payload.get("error_code"),
                    )

                event = self._repo.append_event(
                    db_sess,
                    run_id=run_id,
                    event_type=event_type,
                    status=status,
                    message=message,
                    agent_type=agent,
                    payload=payload,
                )
                serialized = _event_to_schema(event).model_dump(mode="json")
            await event_broker.publish(run_id, serialized)

        orchestrator = ResearchOrchestrator(
            providers=bundle,
            emit_event=emit_event,
            is_cancelled=lambda rid: rid in _CANCELLED_RUNS,
            config=OrchestratorConfig(
                run_timeout_seconds=cfg.run_timeout_seconds,
                agent_max_retries=cfg.agent_max_retries,
                macro_prompt_version=cfg.macro_prompt_version,
                macro_regime_inference_enabled=cfg.macro_regime_inference_enabled,
                macro_min_indicators_for_regime=cfg.macro_min_indicators_for_regime,
                macro_stale_days_threshold=cfg.macro_stale_days_threshold,
            ),
        )

        try:
            final_state = await orchestrator.run(
                run_id=run_id,
                ticker=ticker,
                research_question=question,
                mode=mode,  # type: ignore[arg-type]
            )
            with session_factory() as db:
                if run_id in _CANCELLED_RUNS:
                    _CANCELLED_RUNS.discard(run_id)
                    return

                if final_state.get("error_code"):
                    self._repo.mark_run_failed(
                        db,
                        run_id,
                        error_code=str(final_state["error_code"]),
                        error_message=str(
                            final_state.get("error_message") or "Research run failed."
                        ),
                    )
                    return

                company = final_state["company"]
                validation = final_state["validation"]
                synthesis = final_state["synthesis"]
                reliability = final_state["reliability"]
                assert company and validation and synthesis and reliability

                self._repo.persist_completed_run(
                    db,
                    run_id,
                    company=company,
                    specialist_outputs=final_state.get("specialist_outputs", []),
                    evidence=validation.evidence,
                    claims=validation.claims,
                    findings=validation.findings,
                    synthesis=synthesis,
                    reliability=reliability,
                    coverage_percent=int(final_state.get("coverage_percent", 0)),
                )
            await emit_event(
                "run.completed",
                "completed",
                f"Research report ready for {ticker}.",
                None,
                {"coverage_percent": final_state.get("coverage_percent", 0)},
            )
        except TimeoutError:
            err_msg = f"Research run exceeded {cfg.run_timeout_seconds}s timeout."
            with session_factory() as db:
                self._repo.mark_run_failed(db, run_id, "RUN_TIMEOUT", err_msg)
            await emit_event(
                "run.failed",
                "failed",
                err_msg,
                None,
                {"error_code": "RUN_TIMEOUT"},
            )
        except Exception as exc:
            safe_msg = redact_secrets(str(exc)) or "Unexpected orchestration error."
            logger.exception("Run execution failed: %s", safe_msg)
            with session_factory() as db:
                self._repo.mark_run_failed(db, run_id, "ORCHESTRATION_ERROR", safe_msg)
            await emit_event(
                "run.failed",
                "failed",
                safe_msg,
                None,
                {"error_code": "ORCHESTRATION_ERROR"},
            )
        finally:
            _CANCELLED_RUNS.discard(run_id)

    def get_run_summary(self, db: Session, run_id: uuid.UUID) -> RunSummaryResponse:
        run = self._repo.get_run(db, run_id)
        return self._run_to_summary(run)

    def list_runs(
        self,
        db: Session,
        *,
        ticker: str | None = None,
        status: str | None = None,
        limit: int = 20,
        cursor: str | None = None,
    ) -> RunListResponse:
        offset = 0
        if cursor:
            try:
                offset = max(0, int(cursor))
            except ValueError as exc:
                raise AppError("INVALID_CURSOR", "Cursor must be an integer offset.", 400) from exc

        runs, total = self._repo.list_runs(
            db, ticker=ticker, status=status, limit=limit, offset=offset
        )
        next_cursor = str(offset + limit) if (offset + len(runs)) < total else None
        return RunListResponse(
            items=[self._run_to_summary(r) for r in runs],
            next_cursor=next_cursor,
            total=total,
        )

    def list_events(
        self, db: Session, run_id: uuid.UUID, after_seq: int = 0
    ) -> list[RunEventResponse]:
        events = self._repo.list_events(db, run_id, after_seq=after_seq)
        return [_event_to_schema(ev) for ev in events]

    def cancel_run(self, db: Session, run_id: uuid.UUID) -> RunSummaryResponse:
        _CANCELLED_RUNS.add(run_id)
        run = self._repo.cancel_run(db, run_id)
        return self._run_to_summary(run)

    def get_report(self, db: Session, run_id: uuid.UUID) -> ReportResponse:
        run = self._repo.get_run_with_report(db, run_id)
        if (
            run.status != "completed"
            or run.synthesis_report is None
            or run.reliability_score is None
        ):
            raise AppError(
                "REPORT_NOT_READY",
                f"Report for run '{run_id}' is not ready (current status: {run.status}).",
                status_code=409,
            )

        summary = self._run_to_summary(run)
        is_demo = summary.is_demo or any(e.is_demo for e in run.evidence_sources)
        company = CompanyContext(
            symbol=run.ticker,
            name=run.company_name or f"{run.ticker} Corp.",
            exchange=run.exchange or "US",
            currency=run.currency or "USD",
            is_demo=is_demo,
        )

        rel_row = run.reliability_score
        dim_scores = {
            "source_credibility": rel_row.source_credibility_score,
            "freshness": rel_row.freshness_score,
            "evidence_completeness": rel_row.evidence_completeness_score,
            "cross_source_agreement": rel_row.cross_source_agreement_score,
            "data_completeness": rel_row.data_completeness_score,
        }
        dimensions = {
            key: ReliabilityDimensionDetail(
                score=score,
                weight=float(rel_row.weights_json.get(key, 0.0)),
                label=DIMENSION_META[key][0],
                explanation=str(rel_row.explanation_json.get(key, "")),
            )
            for key, score in dim_scores.items()
        }
        reliability = ReliabilitySummary(
            overall_score=rel_row.overall_score,
            formula_version=rel_row.formula_version,
            calculated_at=rel_row.calculated_at,
            dimensions=dimensions,
            inputs=dict(rel_row.inputs_json or {}),
        )

        claims = [
            ClaimItem(
                id=c.id,
                agent_type=c.agent_type,  # type: ignore[arg-type]
                text=c.text,
                claim_type=c.claim_type,  # type: ignore[arg-type]
                confidence_label=c.confidence_label,  # type: ignore[arg-type]
                evidence_ids=[link.evidence_source_id for link in c.evidence_links],
                evidence_links=[
                    ClaimEvidenceLink(
                        evidence_id=link.evidence_source_id,
                        relationship=link.relationship_type,  # type: ignore[arg-type]
                    )
                    for link in c.evidence_links
                ],
            )
            for c in run.claims
        ]

        findings = [
            FindingItem(
                id=f.id,
                agent_type=f.agent_type,  # type: ignore[arg-type]
                heading=f.heading,
                body=f.body,
                importance=f.importance,  # type: ignore[arg-type]
                claim_ids=[uuid.UUID(cid) for cid in (f.claim_ids or [])],
            )
            for f in run.findings
        ]

        evidence = [
            EvidenceItem(
                id=ev.id,
                url=ev.url,
                title=ev.title,
                publisher=ev.publisher,
                source_type=ev.source_type,
                published_at=ev.published_at,
                retrieved_at=ev.retrieved_at,
                credibility_tier=ev.credibility_tier,
                origin_key=ev.origin_key,
                snippet=ev.snippet,
                is_demo=ev.is_demo,
                is_stale=ev.is_stale,
            )
            for ev in run.evidence_sources
        ]

        synth = run.synthesis_report
        disagreements = [
            DisagreementItem.model_validate(item) for item in (synth.disagreements or [])
        ]
        macro_summary = next(
            (a.macro_analysis for a in summary.agents if a.agent_type == "macro" and a.macro_analysis),
            None,
        )

        return ReportResponse(
            run=summary,
            company=company,
            is_demo=is_demo,
            outlook=synth.outlook,  # type: ignore[arg-type]
            executive_summary=synth.executive_summary,
            coverage_percent=run.coverage_percent,
            agents=summary.agents,
            findings=findings,
            claims=claims,
            evidence=evidence,
            bull_case=list(synth.bull_case or []),
            base_case=list(synth.base_case or []),
            bear_case=list(synth.bear_case or []),
            key_risks=list(synth.key_risks or []),
            disagreements=disagreements,
            limitations=list(synth.limitations or []),
            reliability=reliability,
            macro_analysis=macro_summary,
            generated_at=synth.generated_at,
        )

    def export_markdown(self, db: Session, run_id: uuid.UUID) -> str:
        report = self.get_report(db, run_id)
        demo_banner = (
            "> **DEMO DATA NOTICE:** Generated from deterministic offline fixtures, not live market feeds.\n\n"
            if report.is_demo
            else ""
        )
        lines = [
            f"# The Research Desk — {report.company.symbol} ({report.company.name})",
            "",
            demo_banner + f"**Run ID:** `{report.run.id}`  ",
            f"**Mode:** {report.run.mode} | **Status:** {report.run.status} | **Coverage:** {report.coverage_percent}%  ",
            f"**Generated At:** {report.generated_at.astimezone(UTC).strftime('%Y-%m-%d %H:%M UTC')}  ",
            f"**Research Question:** {report.run.research_question}",
            "",
            f"> {report.educational_disclaimer}",
            "",
            "## Executive Summary & Outlook",
            f"- **Outlook Classification:** `{report.outlook}`",
            f"- **Evidence Reliability Score:** `{report.reliability.overall_score}/100` *(Formula v{report.reliability.formula_version} — {report.reliability.disclaimer})*",
            "",
            report.executive_summary,
            "",
            "## Reliability Breakdown",
            "| Dimension | Score | Weight | Explanation |",
            "|---|---:|---:|---|",
        ]
        for dim in report.reliability.dimensions.values():
            lines.append(
                f"| {dim.label} | {dim.score}/100 | {int(dim.weight * 100)}% | {dim.explanation} |"
            )

        lines.extend(["", "## Scenario Considerations (Not Predictions)"])
        for title, items in (
            ("Bull Considerations", report.bull_case),
            ("Base Considerations", report.base_case),
            ("Bear Considerations", report.bear_case),
        ):
            lines.append(f"### {title}")
            if items:
                lines.extend(f"- {item}" for item in items)
            else:
                lines.append("- Not available.")
            lines.append("")

        lines.append("## Specialist Findings")
        for finding in report.findings:
            lines.append(f"### [{finding.agent_type.upper()}] {finding.heading}")
            lines.append(finding.body)
            lines.append("")

        if report.macro_analysis is not None:
            ma = report.macro_analysis
            lines.extend(
                [
                    "## Macroeconomic Separation (Observed Data vs. Inferred Regime)",
                    f"- **Macro Prompt Version:** `v{ma.prompt_version}` | **Data Status:** `{ma.data_status}` | **Separation Enforced:** `{ma.separation_enforced}`",
                    "",
                    "### Observed Macroeconomic Indicators (Factual Provider Data)",
                    "| Indicator | Value | Geography | Period | Status |",
                    "|---|---:|---|---|---|",
                ]
            )
            for ind in ma.observed_indicators:
                val_str = f"{ind.value} {ind.unit}" if ind.value is not None else "Not available"
                lines.append(
                    f"| {ind.label} | {val_str} | {ind.geography} | {ind.period} | `{ind.status}` |"
                )
            lines.append("")
            lines.append("### Inferred Market Regime (Interpretation — Not Observed Fact)")
            if ma.inferred_regime is not None:
                reg = ma.inferred_regime
                lines.extend(
                    [
                        f"- **Regime:** {reg.label} (`{reg.classification}`, stance: `{reg.stance}`)",
                        f"- **Claim Classification:** `{reg.claim_type}` | **Confidence:** `{reg.confidence_label}` | **Source:** `{reg.inference_source}`",
                        f"- **Rationale:** {reg.rationale}",
                        f"- **Supporting Indicators:** {', '.join(reg.supporting_indicators) if reg.supporting_indicators else 'None'}",
                        f"- **Missing Indicators:** {', '.join(reg.missing_indicators) if reg.missing_indicators else 'None'}",
                    ]
                )
                for cav in reg.caveats:
                    lines.append(f"- **Caveat:** {cav}")
            else:
                lines.append("- Inferred market regime unavailable.")
            lines.append("")

        lines.append("## Disagreements & Caveats")
        if report.disagreements:
            for dis in report.disagreements:
                lines.append(f"- **{dis.topic}:** {dis.summary}")
        else:
            lines.append("- No explicit cross-source disagreements flagged.")
        lines.append("")
        lines.append("### Limitations")
        lines.extend(f"- {lim}" for lim in report.limitations)

        lines.extend(["", "## Evidence Sources"])
        for ev in report.evidence:
            pub_str = ev.published_at.isoformat() if ev.published_at else "Unknown"
            lines.append(
                f"- **{ev.title}** ({ev.publisher}, `{ev.source_type}`, tier: `{ev.credibility_tier}`) — "
                f"Published: {pub_str} | Retrieved: {ev.retrieved_at.isoformat()} | {ev.url}"
            )

        return "\n".join(lines) + "\n"
