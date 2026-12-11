export type ResearchMode = "quick" | "deep";
export type RunStatus = "queued" | "running" | "completed" | "failed";
export type AgentType = "market" | "news" | "macro" | "synthesis";
export type AgentStatus = "pending" | "running" | "completed" | "failed" | "skipped";
export type ClaimType = "fact" | "interpretation" | "hypothesis";
export type OutlookType = "positive" | "mixed" | "cautious" | "insufficient_evidence";

export interface CreateResearchRunRequest {
  ticker: string;
  research_question: string;
  mode: ResearchMode;
}

export interface CreateResearchRunResponse {
  id: string;
  ticker: string;
  status: RunStatus;
  mode: ResearchMode;
  created_at: string;
  stream_url: string;
}

export interface MetricItem {
  name: string;
  label: string;
  value: number | null;
  unit: string;
  period: string;
  as_of: string | null;
  explanation: string;
  is_demo: boolean;
}

export interface AgentExecutionSummary {
  agent_type: AgentType;
  status: AgentStatus;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  summary: string | null;
  limitations: string[];
  metrics: MetricItem[];
  error_code: string | null;
}

export interface RunSummaryResponse {
  id: string;
  ticker: string;
  company_name: string | null;
  exchange: string | null;
  currency: string | null;
  research_question: string;
  mode: ResearchMode;
  status: RunStatus;
  coverage_percent: number;
  is_demo: boolean;
  overall_reliability: number | null;
  outlook: OutlookType | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  error_code: string | null;
  error_message: string | null;
  agents: AgentExecutionSummary[];
}

export interface RunListResponse {
  items: RunSummaryResponse[];
  next_cursor: string | null;
  total: number;
}

export interface RunEventResponse {
  id: number;
  seq: number;
  run_id: string;
  event_type: string;
  status: string;
  message: string;
  agent_type: AgentType | null;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface ClaimEvidenceLink {
  evidence_id: string;
  relationship: "supports" | "contradicts" | "context";
}

export interface ClaimItem {
  id: string;
  agent_type: AgentType;
  text: string;
  claim_type: ClaimType;
  confidence_label: "low" | "medium" | "high" | null;
  evidence_ids: string[];
  evidence_links: ClaimEvidenceLink[];
}

export interface FindingItem {
  id: string;
  agent_type: AgentType;
  heading: string;
  body: string;
  importance: "low" | "medium" | "high";
  claim_ids: string[];
}

export interface EvidenceItem {
  id: string;
  url: string;
  title: string;
  publisher: string;
  source_type: string;
  published_at: string | null;
  retrieved_at: string;
  credibility_tier: string;
  origin_key: string;
  snippet: string | null;
  is_demo: boolean;
  is_stale: boolean;
}

export interface DisagreementItem {
  topic: string;
  perspectives: string[];
  summary: string;
}

export interface ReliabilityDimensionDetail {
  score: number;
  weight: number;
  label: string;
  explanation: string;
}

export interface ReliabilitySummary {
  overall_score: number | null;
  formula_version: string;
  calculated_at: string;
  dimensions: Record<string, ReliabilityDimensionDetail>;
  inputs: Record<string, unknown>;
  disclaimer: string;
}

export interface CompanyContext {
  symbol: string;
  name: string;
  exchange: string;
  currency: string;
  sector: string | null;
  is_demo: boolean;
}

export interface ReportResponse {
  run: RunSummaryResponse;
  company: CompanyContext;
  is_demo: boolean;
  outlook: OutlookType;
  executive_summary: string;
  coverage_percent: number;
  agents: AgentExecutionSummary[];
  findings: FindingItem[];
  claims: ClaimItem[];
  evidence: EvidenceItem[];
  bull_case: string[];
  base_case: string[];
  bear_case: string[];
  key_risks: string[];
  disagreements: DisagreementItem[];
  limitations: string[];
  reliability: ReliabilitySummary;
  generated_at: string;
  educational_disclaimer: string;
}

export interface ConfigStatusResponse {
  app_name: string;
  environment: string;
  provider_mode: "mock" | "live";
  is_demo_mode: boolean;
  llm_provider: string;
  llm_configured: boolean;
  providers: Record<string, { configured: boolean; mode: string }>;
  auth_enabled: boolean;
  single_user_local_warning: string;
}

export interface MethodologyResponse {
  formula_version: string;
  interpretation: string;
  dimensions: Array<{
    key: string;
    label: string;
    weight: number;
    description: string;
  }>;
  conservative_policy: string;
  educational_boundary: string;
}
