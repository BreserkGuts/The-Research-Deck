"""Typed Pydantic v2 schemas for domain contracts and REST/SSE payloads."""

import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ResearchMode = Literal["quick", "deep"]
RunStatus = Literal["queued", "running", "completed", "failed"]
AgentType = Literal["market", "news", "macro", "synthesis"]
AgentStatus = Literal["pending", "running", "completed", "failed", "skipped"]
ClaimType = Literal["fact", "interpretation", "hypothesis"]
ConfidenceLabel = Literal["low", "medium", "high"]
ImportanceLevel = Literal["low", "medium", "high"]
OutlookType = Literal["positive", "mixed", "cautious", "insufficient_evidence"]
CredibilityTier = Literal["primary", "institutional", "reputable_secondary", "secondary", "unknown"]
RelationshipType = Literal["supports", "contradicts", "context"]
MacroIndicatorStatus = Literal["observed", "missing", "stale"]
MacroDataStatus = Literal["complete", "partial", "unavailable"]
MacroRegimeClassification = Literal[
    "restrictive_moderating",
    "restrictive_inflationary",
    "neutral_steady",
    "accommodative_growth",
    "slowdown_headwind",
    "mixed_uncertain",
    "insufficient_evidence",
]
MacroPolicyStance = Literal[
    "restrictive",
    "neutral",
    "accommodative",
    "mixed",
    "insufficient_evidence",
]
MacroRegimeInferenceSource = Literal[
    "deterministic_rules",
    "llm_structured",
    "fallback_rules",
]

_TICKER_RE = re.compile(r"^[A-Za-z0-9.-]{1,12}$")


class CreateResearchRunRequest(BaseModel):
    """Input contract matching contracts/research-run.schema.json."""

    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(..., min_length=1, max_length=12)
    research_question: str = Field(..., min_length=10, max_length=1000)
    mode: ResearchMode = "quick"

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not _TICKER_RE.match(cleaned):
            raise ValueError(
                "Ticker must be 1-12 uppercase alphanumeric characters with optional '.' or '-'."
            )
        return cleaned

    @field_validator("research_question")
    @classmethod
    def _clean_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Research question must be at least 10 characters.")
        return cleaned


class CreateResearchRunResponse(BaseModel):
    """Response returned immediately when a run is queued."""

    id: uuid.UUID
    ticker: str
    status: RunStatus
    mode: ResearchMode
    created_at: datetime
    stream_url: str


class CompanyContext(BaseModel):
    """Resolved equity identity and market boundary metadata."""

    symbol: str
    name: str
    exchange: str
    currency: str = "USD"
    sector: str | None = None
    is_demo: bool = True


class MetricItem(BaseModel):
    """Structured financial or macro metric with plain-language learner note."""

    name: str
    label: str
    value: float | None = None
    unit: str
    period: str
    as_of: datetime | None = None
    explanation: str = ""
    is_demo: bool = True


class RawEvidenceItem(BaseModel):
    """Raw evidence item returned by a provider adapter before validation."""

    local_id: str
    url: str
    title: str
    publisher: str
    source_type: str
    published_at: datetime | None = None
    retrieved_at: datetime
    credibility_tier: CredibilityTier = "secondary"
    origin_key: str | None = None
    snippet: str | None = None
    is_demo: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class ValidatedEvidenceItem(BaseModel):
    """Normalized, deduplicated, and validated evidence source."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    local_id: str
    url: str
    title: str
    publisher: str
    source_type: str
    published_at: datetime | None = None
    retrieved_at: datetime
    credibility_tier: CredibilityTier
    content_hash: str
    origin_key: str
    snippet: str | None = None
    is_demo: bool = True
    is_stale: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentFindingInput(BaseModel):
    """Structured finding produced by a specialist agent."""

    heading: str
    body: str
    claim_type: ClaimType
    evidence_refs: list[str] = Field(default_factory=list)
    contradicting_refs: list[str] = Field(default_factory=list)
    importance: ImportanceLevel = "medium"
    confidence_label: ConfidenceLabel | None = None


class ObservedMacroIndicator(BaseModel):
    """Factual macroeconomic indicator observed from an authoritative provider (never inferred)."""

    name: str
    label: str
    value: float | None = None
    unit: str
    geography: str = "United States"
    period: str
    as_of: datetime | None = None
    status: MacroIndicatorStatus = "observed"
    source_ref: str | None = None
    publisher: str | None = None
    is_demo: bool = True


class InferredMacroRegimeLLMOutput(BaseModel):
    """Structured LLM schema for macro regime inference (strictly non-factual)."""

    classification: MacroRegimeClassification
    label: str
    stance: MacroPolicyStance
    claim_type: Literal["interpretation", "hypothesis"] = "interpretation"
    confidence_label: ConfidenceLabel = "medium"
    summary: str
    rationale: str
    supporting_indicators: list[str] = Field(default_factory=list)
    missing_indicators: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


class InferredMacroRegime(InferredMacroRegimeLLMOutput):
    """Inferred macroeconomic regime strictly separated from observed indicators."""

    inference_source: MacroRegimeInferenceSource = "deterministic_rules"
    prompt_version: str = "2.0"


class MacroContextAnalysis(BaseModel):
    """Explicit separation of observed macro data vs. inferred market regime."""

    prompt_version: str = "2.0"
    data_status: MacroDataStatus = "complete"
    observed_indicators: list[ObservedMacroIndicator] = Field(default_factory=list)
    inferred_regime: InferredMacroRegime | None = None
    separation_enforced: bool = True
    warnings: list[str] = Field(default_factory=list)


class SpecialistOutput(BaseModel):
    """Validated specialist output matching docs/05-agent-and-reliability-spec.md."""

    agent: Literal["market", "news", "macro"]
    status: AgentStatus
    summary: str
    findings: list[AgentFindingInput] = Field(default_factory=list)
    metrics: list[MetricItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    raw_evidence: list[RawEvidenceItem] = Field(default_factory=list)
    macro_analysis: MacroContextAnalysis | None = None
    error_code: str | None = None


class DisagreementItem(BaseModel):
    """Explicit record of conflicting perspectives across evidence or agents."""

    topic: str
    perspectives: list[str]
    summary: str


class SynthesisOutput(BaseModel):
    """Structured output produced by the Research Synthesis agent."""

    outlook: OutlookType
    executive_summary: str
    bull_case: list[str] = Field(default_factory=list)
    base_case: list[str] = Field(default_factory=list)
    bear_case: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    disagreements: list[DisagreementItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    methodology_version: str = "1.0"


class ReliabilityDimensionDetail(BaseModel):
    """Single deterministic reliability dimension score and explanation."""

    score: int = Field(..., ge=0, le=100)
    weight: float
    label: str
    explanation: str


class ReliabilitySummary(BaseModel):
    """Full deterministic reliability breakdown for a run."""

    overall_score: int | None = Field(default=None, ge=0, le=100)
    formula_version: str
    calculated_at: datetime
    dimensions: dict[str, ReliabilityDimensionDetail]
    inputs: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = "Evidence reliability is not investment confidence or a prediction."


class AgentExecutionSummary(BaseModel):
    """Public agent status summary for run progress and reports."""

    agent_type: AgentType
    status: AgentStatus
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_ms: int | None = None
    summary: str | None = None
    limitations: list[str] = Field(default_factory=list)
    metrics: list[MetricItem] = Field(default_factory=list)
    macro_analysis: MacroContextAnalysis | None = None
    error_code: str | None = None


class ClaimEvidenceLink(BaseModel):
    """Claim-to-evidence relationship item."""

    evidence_id: uuid.UUID
    relationship: RelationshipType


class ClaimItem(BaseModel):
    """Persisted claim with linked evidence IDs."""

    id: uuid.UUID
    agent_type: AgentType
    text: str
    claim_type: ClaimType
    confidence_label: ConfidenceLabel | None = None
    evidence_ids: list[uuid.UUID] = Field(default_factory=list)
    evidence_links: list[ClaimEvidenceLink] = Field(default_factory=list)


class FindingItem(BaseModel):
    """Persisted research finding."""

    id: uuid.UUID
    agent_type: AgentType
    heading: str
    body: str
    importance: ImportanceLevel
    claim_ids: list[uuid.UUID] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    """Persisted evidence source returned in report payloads."""

    id: uuid.UUID
    url: str
    title: str
    publisher: str
    source_type: str
    published_at: datetime | None = None
    retrieved_at: datetime
    credibility_tier: str
    origin_key: str
    snippet: str | None = None
    is_demo: bool
    is_stale: bool


class RunSummaryResponse(BaseModel):
    """Run metadata returned by list and detail endpoints."""

    id: uuid.UUID
    ticker: str
    company_name: str | None = None
    exchange: str | None = None
    currency: str | None = None
    research_question: str
    mode: ResearchMode
    status: RunStatus
    coverage_percent: int
    is_demo: bool = True
    overall_reliability: int | None = None
    outlook: OutlookType | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_code: str | None = None
    error_message: str | None = None
    agents: list[AgentExecutionSummary] = Field(default_factory=list)


class RunListResponse(BaseModel):
    """Paginated history response."""

    items: list[RunSummaryResponse]
    next_cursor: str | None = None
    total: int


class RunEventResponse(BaseModel):
    """Persisted run lifecycle event for replay and SSE."""

    id: int
    seq: int
    run_id: uuid.UUID
    event_type: str
    status: str
    message: str
    agent_type: AgentType | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ReportResponse(BaseModel):
    """Complete or partial structured research memo."""

    run: RunSummaryResponse
    company: CompanyContext
    is_demo: bool
    outlook: OutlookType
    executive_summary: str
    coverage_percent: int
    agents: list[AgentExecutionSummary]
    findings: list[FindingItem]
    claims: list[ClaimItem]
    evidence: list[EvidenceItem]
    bull_case: list[str]
    base_case: list[str]
    bear_case: list[str]
    key_risks: list[str]
    disagreements: list[DisagreementItem]
    limitations: list[str]
    reliability: ReliabilitySummary
    macro_analysis: MacroContextAnalysis | None = None
    generated_at: datetime
    educational_disclaimer: str = (
        "Educational research only. Not personalized financial advice or a buy/sell recommendation."
    )


class MethodologyDimensionInfo(BaseModel):
    """Public documentation for one reliability scoring dimension."""

    key: str
    label: str
    weight: float
    description: str


class MethodologyResponse(BaseModel):
    """Response for GET /api/v1/methodology/reliability."""

    formula_version: str
    interpretation: str
    dimensions: list[MethodologyDimensionInfo]
    conservative_policy: str
    educational_boundary: str


class HealthResponse(BaseModel):
    """Health/readiness payload."""

    status: str
    app_name: str
    provider_mode: str
    database: str | None = None
