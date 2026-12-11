"""SQLAlchemy ORM models matching docs/04-data-model-and-api.md."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now


class ResearchRun(Base):
    """Top-level research run lifecycle record."""

    __tablename__ = "research_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ticker: Mapped[str] = mapped_column(String(12), index=True)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(32), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(12), nullable=True)
    research_question: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(24), index=True, default="queued")
    coverage_percent: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    agent_executions: Mapped[list["AgentExecution"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    evidence_sources: Mapped[list["EvidenceSource"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    claims: Mapped[list["Claim"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    findings: Mapped[list["ResearchFinding"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    synthesis_report: Mapped["SynthesisReport | None"] = relationship(
        back_populates="run", uselist=False, cascade="all, delete-orphan"
    )
    reliability_score: Mapped["ReliabilityScore | None"] = relationship(
        back_populates="run", uselist=False, cascade="all, delete-orphan"
    )
    events: Mapped[list["RunEvent"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="RunEvent.seq"
    )


class AgentExecution(Base):
    """Per-agent execution telemetry and structured output."""

    __tablename__ = "agent_executions"
    __table_args__ = (UniqueConstraint("run_id", "agent_type", name="uq_agent_run_type"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("research_runs.id", ondelete="CASCADE"), index=True
    )
    agent_type: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24), default="pending")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    output_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    run: Mapped["ResearchRun"] = relationship(back_populates="agent_executions")


class EvidenceSource(Base):
    """Validated and deduplicated evidence source collected during a run."""

    __tablename__ = "evidence_sources"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("research_runs.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(1024))
    title: Mapped[str] = mapped_column(String(500))
    publisher: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(64))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    credibility_tier: Mapped[str] = mapped_column(String(32), default="secondary")
    content_hash: Mapped[str] = mapped_column(String(128))
    origin_key: Mapped[str] = mapped_column(String(256))
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    run: Mapped["ResearchRun"] = relationship(back_populates="evidence_sources")
    claim_links: Mapped[list["ClaimEvidence"]] = relationship(
        back_populates="evidence_source", cascade="all, delete-orphan"
    )


class Claim(Base):
    """Factual, interpretive, or hypothetical claim tied to evidence."""

    __tablename__ = "claims"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("research_runs.id", ondelete="CASCADE"), index=True
    )
    agent_type: Mapped[str] = mapped_column(String(24))
    text: Mapped[str] = mapped_column(Text)
    claim_type: Mapped[str] = mapped_column(String(24))
    confidence_label: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    run: Mapped["ResearchRun"] = relationship(back_populates="claims")
    evidence_links: Mapped[list["ClaimEvidence"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )


class ClaimEvidence(Base):
    """Association between claims and supporting/contradicting evidence sources."""

    __tablename__ = "claim_evidence"

    claim_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("claims.id", ondelete="CASCADE"), primary_key=True
    )
    evidence_source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("evidence_sources.id", ondelete="CASCADE"), primary_key=True
    )
    relationship_type: Mapped[str] = mapped_column("relationship", String(24), default="supports")

    claim: Mapped["Claim"] = relationship(back_populates="evidence_links")
    evidence_source: Mapped["EvidenceSource"] = relationship(back_populates="claim_links")


class ResearchFinding(Base):
    """Structured finding produced by a specialist agent."""

    __tablename__ = "research_findings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("research_runs.id", ondelete="CASCADE"), index=True
    )
    agent_type: Mapped[str] = mapped_column(String(24))
    heading: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    importance: Mapped[str] = mapped_column(String(16), default="medium")
    claim_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    run: Mapped["ResearchRun"] = relationship(back_populates="findings")


class SynthesisReport(Base):
    """Final synthesized research memo for a run."""

    __tablename__ = "synthesis_reports"

    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("research_runs.id", ondelete="CASCADE"), primary_key=True
    )
    outlook: Mapped[str] = mapped_column(String(32))
    executive_summary: Mapped[str] = mapped_column(Text)
    bull_case: Mapped[list[str]] = mapped_column(JSON, default=list)
    base_case: Mapped[list[str]] = mapped_column(JSON, default=list)
    bear_case: Mapped[list[str]] = mapped_column(JSON, default=list)
    key_risks: Mapped[list[str]] = mapped_column(JSON, default=list)
    disagreements: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list)
    methodology_version: Mapped[str] = mapped_column(String(24), default="1.0")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    run: Mapped["ResearchRun"] = relationship(back_populates="synthesis_report")


class ReliabilityScore(Base):
    """Deterministic evidence reliability breakdown for a run."""

    __tablename__ = "reliability_scores"

    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("research_runs.id", ondelete="CASCADE"), primary_key=True
    )
    overall_score: Mapped[int] = mapped_column(Integer)
    source_credibility_score: Mapped[int] = mapped_column(Integer)
    freshness_score: Mapped[int] = mapped_column(Integer)
    evidence_completeness_score: Mapped[int] = mapped_column(Integer)
    cross_source_agreement_score: Mapped[int] = mapped_column(Integer)
    data_completeness_score: Mapped[int] = mapped_column(Integer)
    weights_json: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    inputs_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    explanation_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    formula_version: Mapped[str] = mapped_column(String(24), default="1.0")
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    run: Mapped["ResearchRun"] = relationship(back_populates="reliability_score")


class RunEvent(Base):
    """Persisted run lifecycle event for SSE streaming and replay."""

    __tablename__ = "run_events"
    __table_args__ = (UniqueConstraint("run_id", "seq", name="uq_run_event_seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("research_runs.id", ondelete="CASCADE"), index=True
    )
    seq: Mapped[int] = mapped_column(Integer, index=True)
    event_type: Mapped[str] = mapped_column(String(48))
    status: Mapped[str] = mapped_column(String(24))
    message: Mapped[str] = mapped_column(Text)
    agent_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    run: Mapped["ResearchRun"] = relationship(back_populates="events")
