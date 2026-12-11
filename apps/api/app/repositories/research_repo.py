"""Transactional persistence queries for research runs, outputs, and events."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import InvalidStateTransitionError, RunNotFoundError
from app.db.models import (
    AgentExecution,
    Claim,
    ClaimEvidence,
    EvidenceSource,
    ReliabilityScore,
    ResearchFinding,
    ResearchRun,
    RunEvent,
    SynthesisReport,
)
from app.schemas.research import (
    AgentType,
    ClaimItem,
    CompanyContext,
    FindingItem,
    ReliabilitySummary,
    SpecialistOutput,
    SynthesisOutput,
    ValidatedEvidenceItem,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ResearchRepository:
    """Repository encapsulating all SQLAlchemy read/write operations."""

    def create_run(
        self,
        db: Session,
        ticker: str,
        research_question: str,
        mode: str,
        config_snapshot: dict[str, Any],
    ) -> ResearchRun:
        run = ResearchRun(
            ticker=ticker.upper(),
            research_question=research_question,
            mode=mode,
            status="queued",
            coverage_percent=0,
            config_snapshot=config_snapshot,
        )
        db.add(run)
        db.flush()

        for agent_type in ("market", "news", "macro", "synthesis"):
            db.add(
                AgentExecution(
                    run_id=run.id,
                    agent_type=agent_type,
                    status="pending",
                    limitations=[],
                )
            )

        db.add(
            RunEvent(
                run_id=run.id,
                seq=1,
                event_type="run.queued",
                status="queued",
                message=f"Research run queued for {run.ticker} ({run.mode} mode).",
                agent_type=None,
                payload_json={"ticker": run.ticker, "mode": run.mode},
            )
        )
        db.commit()
        db.refresh(run)
        return run

    def append_event(
        self,
        db: Session,
        run_id: uuid.UUID,
        event_type: str,
        status: str,
        message: str,
        agent_type: AgentType | None = None,
        payload: dict[str, Any] | None = None,
    ) -> RunEvent:
        current_max = db.scalar(select(func.max(RunEvent.seq)).where(RunEvent.run_id == run_id))
        next_seq = (current_max or 0) + 1
        event = RunEvent(
            run_id=run_id,
            seq=next_seq,
            event_type=event_type,
            status=status,
            message=message,
            agent_type=agent_type,
            payload_json=payload or {},
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    def mark_run_running(self, db: Session, run_id: uuid.UUID) -> ResearchRun:
        run = self.get_run(db, run_id)
        if run.status in {"completed", "failed"}:
            return run
        run.status = "running"
        if run.started_at is None:
            run.started_at = _utc_now()
        db.commit()
        db.refresh(run)
        return run

    def update_company_context(
        self,
        db: Session,
        run_id: uuid.UUID,
        company: CompanyContext,
    ) -> None:
        run = self.get_run(db, run_id)
        run.company_name = company.name
        run.exchange = company.exchange
        run.currency = company.currency
        db.commit()

    def mark_agent_state(
        self,
        db: Session,
        run_id: uuid.UUID,
        agent_type: AgentType,
        status: str,
        *,
        summary: str | None = None,
        limitations: list[str] | None = None,
        error_code: str | None = None,
        duration_ms: int | None = None,
        output_json: dict[str, Any] | None = None,
    ) -> None:
        exec_row = db.scalar(
            select(AgentExecution).where(
                AgentExecution.run_id == run_id,
                AgentExecution.agent_type == agent_type,
            )
        )
        if exec_row is None:
            return
        now = _utc_now()
        exec_row.status = status
        if status == "running" and exec_row.started_at is None:
            exec_row.started_at = now
        if status in {"completed", "failed", "skipped"}:
            exec_row.completed_at = now
        if duration_ms is not None:
            exec_row.duration_ms = duration_ms
        if summary is not None:
            exec_row.summary = summary
        if limitations is not None:
            exec_row.limitations = limitations
        if error_code is not None:
            exec_row.error_code = error_code
        if output_json is not None:
            exec_row.output_json = output_json
        db.commit()

    def persist_completed_run(
        self,
        db: Session,
        run_id: uuid.UUID,
        *,
        company: CompanyContext,
        specialist_outputs: list[SpecialistOutput],
        evidence: list[ValidatedEvidenceItem],
        claims: list[ClaimItem],
        findings: list[FindingItem],
        synthesis: SynthesisOutput,
        reliability: ReliabilitySummary,
        coverage_percent: int,
    ) -> ResearchRun:
        run = self.get_run(db, run_id)
        run.company_name = company.name
        run.exchange = company.exchange
        run.currency = company.currency
        run.coverage_percent = coverage_percent

        # Idempotent clear of child outputs in case of retry before completion
        db.query(ClaimEvidence).filter(
            ClaimEvidence.claim_id.in_(select(Claim.id).where(Claim.run_id == run_id))
        ).delete(synchronize_session=False)
        db.query(Claim).filter(Claim.run_id == run_id).delete(synchronize_session=False)
        db.query(ResearchFinding).filter(ResearchFinding.run_id == run_id).delete(
            synchronize_session=False
        )
        db.query(EvidenceSource).filter(EvidenceSource.run_id == run_id).delete(
            synchronize_session=False
        )
        db.query(SynthesisReport).filter(SynthesisReport.run_id == run_id).delete(
            synchronize_session=False
        )
        db.query(ReliabilityScore).filter(ReliabilityScore.run_id == run_id).delete(
            synchronize_session=False
        )
        db.flush()

        for output in specialist_outputs:
            self.mark_agent_state(
                db,
                run_id,
                output.agent,
                output.status,
                summary=output.summary,
                limitations=output.limitations,
                error_code=output.error_code,
                output_json=output.model_dump(mode="json", exclude={"raw_evidence"}),
            )

        self.mark_agent_state(
            db,
            run_id,
            "synthesis",
            "completed",
            summary=synthesis.executive_summary,
            limitations=synthesis.limitations,
            output_json=synthesis.model_dump(mode="json"),
        )

        for ev in evidence:
            db.add(
                EvidenceSource(
                    id=ev.id,
                    run_id=run_id,
                    url=ev.url,
                    title=ev.title,
                    publisher=ev.publisher,
                    source_type=ev.source_type,
                    published_at=ev.published_at,
                    retrieved_at=ev.retrieved_at,
                    credibility_tier=ev.credibility_tier,
                    content_hash=ev.content_hash,
                    origin_key=ev.origin_key,
                    snippet=ev.snippet,
                    is_demo=ev.is_demo,
                    is_stale=ev.is_stale,
                    metadata_json=ev.metadata,
                )
            )
        db.flush()

        for claim in claims:
            db.add(
                Claim(
                    id=claim.id,
                    run_id=run_id,
                    agent_type=claim.agent_type,
                    text=claim.text,
                    claim_type=claim.claim_type,
                    confidence_label=claim.confidence_label,
                )
            )
        db.flush()

        for claim in claims:
            for link in claim.evidence_links:
                db.add(
                    ClaimEvidence(
                        claim_id=claim.id,
                        evidence_source_id=link.evidence_id,
                        relationship_type=link.relationship,
                    )
                )

        for finding in findings:
            db.add(
                ResearchFinding(
                    id=finding.id,
                    run_id=run_id,
                    agent_type=finding.agent_type,
                    heading=finding.heading,
                    body=finding.body,
                    importance=finding.importance,
                    claim_ids=[str(cid) for cid in finding.claim_ids],
                )
            )

        db.add(
            SynthesisReport(
                run_id=run_id,
                outlook=synthesis.outlook,
                executive_summary=synthesis.executive_summary,
                bull_case=synthesis.bull_case,
                base_case=synthesis.base_case,
                bear_case=synthesis.bear_case,
                key_risks=synthesis.key_risks,
                disagreements=[d.model_dump() for d in synthesis.disagreements],
                limitations=synthesis.limitations,
                methodology_version=synthesis.methodology_version,
                generated_at=_utc_now(),
            )
        )

        dims = reliability.dimensions
        db.add(
            ReliabilityScore(
                run_id=run_id,
                overall_score=reliability.overall_score or 0,
                source_credibility_score=dims["source_credibility"].score,
                freshness_score=dims["freshness"].score,
                evidence_completeness_score=dims["evidence_completeness"].score,
                cross_source_agreement_score=dims["cross_source_agreement"].score,
                data_completeness_score=dims["data_completeness"].score,
                weights_json={k: v.weight for k, v in dims.items()},
                inputs_json=reliability.inputs,
                explanation_json={k: v.explanation for k, v in dims.items()},
                formula_version=reliability.formula_version,
                calculated_at=reliability.calculated_at,
            )
        )

        # Only mark completed after all outputs are flushed cleanly
        run.status = "completed"
        run.completed_at = _utc_now()
        db.commit()
        db.refresh(run)
        return run

    def mark_run_failed(
        self,
        db: Session,
        run_id: uuid.UUID,
        error_code: str,
        error_message: str,
    ) -> ResearchRun:
        run = self.get_run(db, run_id)
        run.status = "failed"
        run.error_code = error_code
        run.error_message = error_message
        run.completed_at = _utc_now()
        db.commit()
        db.refresh(run)
        return run

    def cancel_run(self, db: Session, run_id: uuid.UUID) -> ResearchRun:
        run = self.get_run(db, run_id)
        if run.status in {"completed", "failed"}:
            raise InvalidStateTransitionError(run.status, "failed")
        run.status = "failed"
        run.error_code = "RUN_CANCELLED"
        run.error_message = "Research run was cancelled by user request."
        run.completed_at = _utc_now()
        db.commit()
        self.append_event(
            db,
            run_id,
            event_type="run.failed",
            status="failed",
            message="Research run cancelled by user request.",
            payload={"error_code": "RUN_CANCELLED"},
        )
        db.refresh(run)
        return run

    def get_run(self, db: Session, run_id: uuid.UUID) -> ResearchRun:
        run = db.scalar(
            select(ResearchRun)
            .options(
                selectinload(ResearchRun.agent_executions),
                selectinload(ResearchRun.synthesis_report),
                selectinload(ResearchRun.reliability_score),
            )
            .where(ResearchRun.id == run_id)
        )
        if run is None:
            raise RunNotFoundError(str(run_id))
        return run

    def get_run_with_report(self, db: Session, run_id: uuid.UUID) -> ResearchRun:
        run = db.scalar(
            select(ResearchRun)
            .options(
                selectinload(ResearchRun.agent_executions),
                selectinload(ResearchRun.evidence_sources),
                selectinload(ResearchRun.claims).selectinload(Claim.evidence_links),
                selectinload(ResearchRun.findings),
                selectinload(ResearchRun.synthesis_report),
                selectinload(ResearchRun.reliability_score),
            )
            .where(ResearchRun.id == run_id)
        )
        if run is None:
            raise RunNotFoundError(str(run_id))
        return run

    def list_runs(
        self,
        db: Session,
        *,
        ticker: str | None = None,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ResearchRun], int]:
        filters = []
        if ticker:
            filters.append(ResearchRun.ticker == ticker.strip().upper())
        if status:
            filters.append(ResearchRun.status == status.strip().lower())

        total_stmt = select(func.count(ResearchRun.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(ResearchRun)
            .options(
                selectinload(ResearchRun.agent_executions),
                selectinload(ResearchRun.synthesis_report),
                selectinload(ResearchRun.reliability_score),
            )
            .order_by(ResearchRun.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if filters:
            stmt = stmt.where(*filters)

        items = list(db.scalars(stmt).all())
        return items, total

    def list_events(
        self,
        db: Session,
        run_id: uuid.UUID,
        after_seq: int = 0,
    ) -> list[RunEvent]:
        # Verify run exists first
        self.get_run(db, run_id)
        stmt = (
            select(RunEvent)
            .where(RunEvent.run_id == run_id, RunEvent.seq > after_seq)
            .order_by(RunEvent.seq.asc())
        )
        return list(db.scalars(stmt).all())
