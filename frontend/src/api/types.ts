// Types mirror the backend response models (backend/app/**/models.py and backend/app/api/*.py).
export type Label = "APPROVE" | "REJECT" | "REFER";
export type EvidenceStatus = "raw" | "verified" | "rejected";
export type Relation = "supports" | "contradicts" | "duplicates" | "derived_from";

export type Application = {
  id: number;
  external_ref: string | null;
  stated_income: number;
  requested_amount: number;
  created_at: string;
  evidence_count: number;
};

export type RuleResult = {
  rule_id: string;
  rule_version: string;
  outcome: "pass" | "fail" | "not_applicable";
  inputs: Record<string, unknown>;
  explanation: string;
};

export type Confidence = {
  id: number;
  decision_id: number;
  evidence_confidence: number;
  decision_confidence: number;
  components: { reliability: number; coverage: number; freshness: number; consistency: number };
  bucket: string;
  formula_version: string;
  calibrator_version: string;
  prior_alpha: number;
  prior_beta: number;
  bucket_correct: number;
  bucket_total: number;
  calibrated: boolean;
  created_at: string;
};

export type Decision = {
  id: number;
  application_id: number;
  label: Label;
  reason_code: string;
  reason: string;
  rules_version: string;
  as_of: string;
  snapshot: Record<string, unknown>;
  rule_results: RuleResult[];
  created_at: string;
  confidence?: Confidence | null;
};

export type Finding = {
  id: number;
  application_id: number;
  kind: "income_mismatch" | "employer_mismatch" | "temporal" | "stale" | "duplicate";
  severity: "high" | "low";
  evidence_ids: number[];
  details: Record<string, unknown>;
  detector_version: string;
  as_of: string;
  created_at: string;
};

export type Interpretation = {
  id: number;
  evidence_id: number;
  fields: Record<string, unknown>;
  provider: string;
  model: string;
  prompt_version: string;
  fell_back: boolean;
  created_at: string;
};

export type Evidence = {
  id: number;
  application_id: number;
  source_id: number;
  doc_type: string;
  content: Record<string, unknown>;
  free_text: string;
  content_hash: string;
  source_timestamp: string;
  injection_flag: boolean;
  retrieved_at: string;
  status: EvidenceStatus;
  source_name: string;
  reliability: number;
  reliability_basis: string;
  interpretations: Interpretation[];
};

export type Edge = {
  id: number;
  application_id: number;
  from_evidence_id: number;
  to_evidence_id: number;
  relation: Relation;
  created_by: string;
  created_at: string;
};

export type Graph = { application: Omit<Application, "evidence_count">; evidence: Evidence[]; edges: Edge[] };

export type AuditEvent = {
  id: number;
  sequence: number;
  stage: string;
  payload: Record<string, unknown>;
  application_id: number | null;
  decision_id: number | null;
  payload_hash: string;
  previous_hash: string;
  record_hash: string;
  created_at: string;
};

export type AuditTrail = { decision_id: number; application_id: number; events: AuditEvent[] };
export type ChainResult = { ok: boolean; checked: number; first_broken_sequence: number | null; reason: string | null };
export type AnchorResult = { ok: boolean; status: string; database_sequence: number; anchor_sequence: number | null };
export type VerifyResult = { ok: boolean; chain: ChainResult; anchor: AnchorResult };

export type Outcome = {
  id: number;
  decision_id: number;
  observed: "repaid" | "defaulted" | "reviewer_approve" | "reviewer_reject";
  reported_by: "human" | "code" | "simulated";
  reported_at: string;
  simulated: boolean;
  source_note: string;
  created_at: string;
};

export type Attribution = {
  id: number;
  decision_id: number;
  outcome_id: number;
  primary_cause: string;
  secondary_cause: string | null;
  method_version: string;
  evidence: Record<string, unknown>;
  created_at: string;
};

export type OutcomeView = {
  outcome: Outcome;
  decision_label: string;
  correct: boolean;
  supersedes_outcome_id: number | null;
  attribution: Attribution | null;
  history: Outcome[];
};

export type FeedbackSummary = {
  decisions: number;
  with_outcome: number;
  pending: number;
  by_label: Record<string, { right: number; wrong: number }>;
  by_primary_cause: Record<string, number>;
  by_secondary_cause: Record<string, number>;
};
