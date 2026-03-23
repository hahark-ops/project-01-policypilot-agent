export type SystemStatus = {
  status: "system_not_ready" | "seed_import_running" | "ready";
  message: string;
  document_count: number;
  chunk_count: number;
  seed_path: string;
  storage_path: string;
  last_imported_at: string | null;
  deployment_policy: string;
  decision_mode: DecisionMode;
  evaluation_decision_mode: DecisionMode;
  llm_provider: LLMProvider;
  llm_model: string | null;
  llm_decision_surfaces: LLMDecisionSurface[];
  external_llm_enabled: boolean;
};

export type DocumentSummary = {
  document_id: string;
  title: string;
  category: string;
  version: string;
  effective_date: string | null;
  source_path: string;
  source_format: string;
  chunk_count: number;
  imported_at: string;
};

export type DocumentsResponse = {
  total: number;
  documents: DocumentSummary[];
};

export type SeedImportResponse = {
  status: string;
  imported_documents: number;
  imported_chunks: number;
  imported_at: string;
  seed_path: string;
  document_ids: string[];
};

export type Citation = {
  chunk_id: string;
  document_id: string;
  title: string;
  section_title: string;
  snippet: string;
  source_path: string;
  score: number;
};

export type ProposalFieldSource =
  | "default"
  | "extracted"
  | "mixed"
  | "user_edited";

export type ConfiguredAnswerMode = "deterministic" | "auto" | "llm";
export type AnswerMode = "deterministic" | "llm";
export type DecisionMode = "deterministic" | "local_llm_assisted";
export type LLMProvider =
  | "none"
  | "ollama_local"
  | "self_hosted_openai_compatible"
  | "external_openai_optional";
export type LLMDecisionSource = "deterministic" | "local_llm";
export type LLMDecisionSurface =
  | "answer_composition"
  | "parameter_extraction"
  | "tool_routing"
  | "proposal_drafting";

export type DecisionSources = {
  answer: LLMDecisionSource;
  extraction: LLMDecisionSource;
  routing: LLMDecisionSource;
  proposal: LLMDecisionSource;
};

export type SupportCard = {
  kind: "system_integration_required";
  title: string;
  system_name: string;
  body: string;
  bullets: string[];
  cta_label: string | null;
};

export type ActionProposal = {
  proposal_id: string;
  status:
    | "no_action"
    | "action_draft"
    | "action_editing"
    | "action_validation_error"
    | "approval_pending"
    | "rejected"
    | "approved"
    | "executed"
    | "execution_failed";
  tool_name: string;
  reason: string;
  draft_payload: Record<string, string | string[]>;
  draft_field_sources: Record<string, ProposalFieldSource>;
  draft_list_item_sources: Record<string, ProposalFieldSource[]>;
  proposal_revision: number;
};

export type ProposalRevisionRecord = {
  proposal_revision: number;
  draft_payload: Record<string, string | string[]>;
  draft_field_sources: Record<string, ProposalFieldSource>;
  draft_list_item_sources: Record<string, ProposalFieldSource[]>;
  saved_at: string;
  status: ActionProposal["status"];
};

export type ApprovedPayloadSnapshot = {
  proposal_id: string;
  proposal_revision: number;
  tool_name: string;
  reason: string;
  draft_payload: Record<string, string | string[]>;
  draft_field_sources: Record<string, ProposalFieldSource>;
  draft_list_item_sources: Record<string, ProposalFieldSource[]>;
  approved_at: string;
};

export type ExecutionResult = {
  status: "succeeded" | "failed";
  summary: string;
  output: Record<string, string | number>;
};

export type QuestionAskResponse = {
  run_id: string;
  answer: string;
  status: "answered" | "partially_answered" | "unsupported";
  confidence: "high" | "medium" | "low";
  answer_mode: AnswerMode;
  requested_answer_mode: ConfiguredAnswerMode;
  llm_provider: LLMProvider;
  llm_model: string | null;
  decision_sources: DecisionSources;
  degraded_from_llm: boolean;
  fallback_reason: string | null;
  support_card: SupportCard | null;
  citations: Citation[];
  action_proposal: ActionProposal | null;
  latency_ms: number;
  created_at: string;
  answered_at: string;
};

export type RunSummary = {
  run_id: string;
  session_id: string | null;
  question_excerpt: string;
  answer_status: "answered" | "partially_answered" | "unsupported";
  confidence: "high" | "medium" | "low";
  answer_mode: AnswerMode;
  requested_answer_mode: ConfiguredAnswerMode;
  llm_provider: LLMProvider;
  llm_model: string | null;
  decision_sources: DecisionSources;
  degraded_from_llm: boolean;
  fallback_reason: string | null;
  citation_count: number;
  proposal_status: ActionProposal["status"];
  execution_status: "not_started" | "succeeded" | "failed";
  created_at: string;
};

export type RunsResponse = {
  total: number;
  runs: RunSummary[];
};

export type RunDetailResponse = {
  run_id: string;
  session_id: string | null;
  user_message_id: string | null;
  assistant_message_id: string | null;
  turn_index: number;
  question: string;
  answer: string;
  status: "answered" | "partially_answered" | "unsupported";
  confidence: "high" | "medium" | "low";
  answer_mode: AnswerMode;
  requested_answer_mode: ConfiguredAnswerMode;
  llm_provider: LLMProvider;
  llm_model: string | null;
  decision_sources: DecisionSources;
  degraded_from_llm: boolean;
  fallback_reason: string | null;
  support_card: SupportCard | null;
  answer_rationale: string;
  citations: Citation[];
  retrieved_chunks: Array<{
    chunk_id: string;
    document_id: string;
    title: string;
    section_title: string;
    text: string;
    source_path: string;
    score: number;
  }>;
  action_proposal: ActionProposal | null;
  proposal_revision_history: ProposalRevisionRecord[];
  approved_payload_snapshot: ApprovedPayloadSnapshot | null;
  proposal_status: ActionProposal["status"];
  execution_status: "not_started" | "succeeded" | "failed";
  execution_result: ExecutionResult | null;
  latency_ms: number;
  created_at: string;
  answered_at: string;
  proposal_created_at: string | null;
  proposal_updated_at: string | null;
  approved_at: string | null;
  rejected_at: string | null;
  executed_at: string | null;
};

export type EvaluationCaseResult = {
  case_id: string;
  question: string;
  passed: boolean;
  answer_status: string;
  confidence: string;
  answer_mode: AnswerMode;
  llm_provider: LLMProvider;
  decision_sources: DecisionSources;
  degraded_from_llm: boolean;
  fallback_reason: string | null;
  expected_tool: string;
  actual_tool: string;
  expected_documents: string[];
  actual_documents: string[];
  retrieval_hit: boolean;
  citation_hit: boolean;
  answer_fact_hits: string[];
  missing_answer_facts: string[];
  payload_assertions_passed: boolean;
  payload_assertion_failures: string[];
};

export type EvaluationMetadata = {
  duration_ms: number;
  requested_answer_mode: ConfiguredAnswerMode;
  requested_decision_mode: DecisionMode;
  failed_case_ids: string[];
  answer_status_counts: Record<string, number>;
  answer_mode_counts: Record<AnswerMode, number>;
  provider_counts: Record<string, number>;
  decision_source_counts: Record<string, Record<string, number>>;
  degraded_run_count: number;
  actual_tool_counts: Record<string, number>;
  corpus_snapshot: {
    document_count: number;
    chunk_count: number;
  };
};

export type EvaluationRunRequest = {
  requested_decision_mode?: DecisionMode;
};

export type EvaluationRunSummary = {
  evaluation_id: string;
  suite_id: string;
  description: string;
  generated_at: string;
  artifact_path: string;
  summary: {
    total_cases: number;
    passed_cases: number;
    failed_cases: number;
    retrieval_hit_rate: number;
    citation_hit_rate: number;
    tool_match_rate: number;
    answer_fact_rate: number;
  };
  metadata: EvaluationMetadata;
};

export type EvaluationRunsResponse = {
  total: number;
  runs: EvaluationRunSummary[];
};

export type EvaluationRunResponse = EvaluationRunSummary & {
  cases: EvaluationCaseResult[];
};

export type SessionMessageRunSummary = {
  run_id: string;
  answer_status: "answered" | "partially_answered" | "unsupported";
  confidence: "high" | "medium" | "low";
  proposal_status: ActionProposal["status"];
  execution_status: "not_started" | "succeeded" | "failed";
  llm_provider: LLMProvider;
  decision_sources: DecisionSources;
  degraded_from_llm: boolean;
  fallback_reason: string | null;
  tool_name: string | null;
  answered_at: string;
};

export type SessionMessage = {
  message_id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  run_id: string | null;
  run_summary: SessionMessageRunSummary | null;
  citations: Citation[];
  support_card: SupportCard | null;
  created_at: string;
};

export type SessionSummary = {
  session_id: string;
  title: string;
  status: "active" | "archived";
  last_message_excerpt: string;
  last_message_at: string;
  last_run_id: string | null;
  last_status: "answered" | "partially_answered" | "unsupported" | null;
  last_proposal_status: ActionProposal["status"] | null;
  turn_count: number;
  created_at: string;
  updated_at: string;
};

export type SessionDetailResponse = {
  session_id: string;
  title: string;
  status: "active" | "archived";
  created_at: string;
  updated_at: string;
  last_message_at: string;
  selected_message_id: string | null;
  messages: SessionMessage[];
};

export type CreateSessionResponse = {
  session: SessionDetailResponse;
};

export type SessionsResponse = {
  total: number;
  sessions: SessionSummary[];
};

export type PostSessionMessageResponse = {
  session_id: string;
  session_summary: SessionSummary;
  user_message: SessionMessage;
  assistant_message: SessionMessage;
  run: RunDetailResponse | null;
};

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {})
    },
    cache: "no-store"
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    const text = await response.text();

    if (text) {
      try {
        const payload = JSON.parse(text) as { detail?: string };
        message = payload.detail ?? text;
      } catch {
        message = text;
      }
    }

    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function fetchSystemStatus(): Promise<SystemStatus> {
  return request<SystemStatus>("/system/status");
}

export function fetchDocuments(): Promise<DocumentsResponse> {
  return request<DocumentsResponse>("/documents");
}

export function importSeedCorpus(): Promise<SeedImportResponse> {
  return request<SeedImportResponse>("/seed/import", {
    method: "POST"
  });
}

export function askQuestion(question: string): Promise<QuestionAskResponse> {
  return request<QuestionAskResponse>("/questions/ask", {
    method: "POST",
    body: JSON.stringify({
      question
    })
  });
}

export function createSession(): Promise<CreateSessionResponse> {
  return request<CreateSessionResponse>("/sessions", {
    method: "POST"
  });
}

export function fetchSessions(): Promise<SessionsResponse> {
  return request<SessionsResponse>("/sessions");
}

export function fetchSession(sessionId: string): Promise<SessionDetailResponse> {
  return request<SessionDetailResponse>(`/sessions/${sessionId}`);
}

export function deleteSession(sessionId: string): Promise<void> {
  return request<void>(`/sessions/${sessionId}`, {
    method: "DELETE"
  });
}

export function postSessionMessage(
  sessionId: string,
  question: string
): Promise<PostSessionMessageResponse> {
  return request<PostSessionMessageResponse>(`/sessions/${sessionId}/messages`, {
    method: "POST",
    body: JSON.stringify({ question })
  });
}

export function fetchRuns(): Promise<RunsResponse> {
  return request<RunsResponse>("/runs");
}

export function fetchRun(runId: string): Promise<RunDetailResponse> {
  return request<RunDetailResponse>(`/runs/${runId}`);
}

export function updateActionDraft(
  runId: string,
  draftPayload: Record<string, string | string[]>
): Promise<RunDetailResponse> {
  return request<RunDetailResponse>(`/runs/${runId}/action-draft`, {
    method: "PUT",
    body: JSON.stringify({ draft_payload: draftPayload })
  });
}

export function approveRun(
  runId: string,
  proposalRevision: number
): Promise<RunDetailResponse> {
  return request<RunDetailResponse>(`/runs/${runId}/approve`, {
    method: "POST",
    body: JSON.stringify({ proposal_revision: proposalRevision })
  });
}

export function rejectRun(runId: string): Promise<RunDetailResponse> {
  return request<RunDetailResponse>(`/runs/${runId}/reject`, {
    method: "POST"
  });
}

export function fetchEvaluations(): Promise<EvaluationRunsResponse> {
  return request<EvaluationRunsResponse>("/evaluations");
}

export function fetchEvaluationRun(evaluationId: string): Promise<EvaluationRunResponse> {
  return request<EvaluationRunResponse>(`/evaluations/${evaluationId}`);
}

export function runEvaluations(
  requestedDecisionMode?: DecisionMode
): Promise<EvaluationRunResponse> {
  return request<EvaluationRunResponse>("/evaluations/run", {
    method: "POST",
    body: JSON.stringify(
      requestedDecisionMode
        ? { requested_decision_mode: requestedDecisionMode }
        : {}
    )
  });
}
