import type {
  AnswerMode,
  ConfiguredAnswerMode,
  DecisionMode,
  DecisionSources,
  LLMDecisionSource,
  LLMProvider,
  ProposalFieldSource,
  QuestionAskResponse,
  RunDetailResponse,
  RunSummary
} from "@/lib/api";

export const corpusTopics = [
  "원격 근무 일정과 자격",
  "휴가 및 연차 신청",
  "비용 정산 한도",
  "분실 기기 신고",
  "출장 예약 승인",
  "행동 강령 준수"
];

export const liveApiSlice = [
  "GET /system/status",
  "POST /seed/import",
  "GET /documents",
  "POST /questions/ask",
  "PUT /runs/{run_id}/action-draft",
  "POST /runs/{run_id}/approve",
  "POST /runs/{run_id}/reject",
  "GET /runs",
  "GET /evaluations",
  "GET /evaluations/{evaluation_id}",
  "POST /evaluations/run"
];

export const promptSuggestions = [
  "원격 근무는 주 몇 회까지 가능한가요?",
  "휴가 신청은 언제까지 올려야 하나요?",
  "출장 중 회사 노트북을 잃어버렸어요. 어떻게 해야 하나요?",
  "승인된 휴가는 팀 캘린더에도 등록해야 하나요?"
];

export const editableProposalStatuses = new Set([
  "action_draft",
  "action_editing",
  "action_validation_error"
]);

export const listPayloadFields = new Set(["attendees", "items"]);

export function answerModeLabel(
  mode: AnswerMode | ConfiguredAnswerMode
): string {
  switch (mode) {
    case "llm":
      return "LLM";
    case "deterministic":
      return "규칙 기반";
    default:
      return "자동";
  }
}

export function answerModeTone(mode: AnswerMode): string {
  return mode === "llm"
    ? "status-pill status-pill-answered"
    : "status-pill status-pill-partial";
}

export function decisionModeLabel(mode: DecisionMode): string {
  return mode === "local_llm_assisted"
    ? "로컬 LLM 보조"
    : "규칙 기반 기준선";
}

export function providerLabel(provider: LLMProvider): string {
  switch (provider) {
    case "ollama_local":
      return "Ollama 로컬";
    case "self_hosted_openai_compatible":
      return "사내 호스팅 추론";
    case "external_openai_optional":
      return "외부 선택형";
    default:
      return "규칙 기반만 사용";
  }
}

export function decisionSourceLabel(source: LLMDecisionSource): string {
  return source === "local_llm" ? "로컬 LLM" : "규칙 기반";
}

export function decisionSourcesSummary(decisionSources: DecisionSources): string {
  return [
    `답변 ${decisionSourceLabel(decisionSources.answer)}`,
    `추출 ${decisionSourceLabel(decisionSources.extraction)}`,
    `라우팅 ${decisionSourceLabel(decisionSources.routing)}`,
    `초안 ${decisionSourceLabel(decisionSources.proposal)}`
  ].join(" · ");
}

export function formatDate(value: string | null): string {
  if (!value) {
    return "날짜 없음";
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return new Intl.DateTimeFormat("ko-KR", {
    dateStyle: "medium",
    timeStyle: value.includes("T") ? "short" : undefined
  }).format(date);
}

export function answerStatusLabel(
  status:
    | QuestionAskResponse["status"]
    | RunSummary["answer_status"]
    | RunDetailResponse["status"]
): string {
  switch (status) {
    case "answered":
      return "답변 완료";
    case "partially_answered":
      return "부분 답변";
    default:
      return "지원 불가";
  }
}

export function confidenceLabel(
  confidence:
    | QuestionAskResponse["confidence"]
    | RunSummary["confidence"]
    | RunDetailResponse["confidence"]
): string {
  switch (confidence) {
    case "high":
      return "높은 신뢰도";
    case "medium":
      return "중간 신뢰도";
    default:
      return "낮은 신뢰도";
  }
}

export function statusTone(
  status:
    | QuestionAskResponse["status"]
    | RunSummary["answer_status"]
    | RunDetailResponse["status"]
): string {
  switch (status) {
    case "answered":
      return "status-pill status-pill-answered";
    case "partially_answered":
      return "status-pill status-pill-partial";
    default:
      return "status-pill status-pill-unsupported";
  }
}

export function confidenceTone(
  confidence:
    | QuestionAskResponse["confidence"]
    | RunSummary["confidence"]
    | RunDetailResponse["confidence"]
): string {
  switch (confidence) {
    case "high":
      return "status-pill status-pill-answered";
    case "medium":
      return "status-pill status-pill-partial";
    default:
      return "status-pill status-pill-unsupported";
  }
}

export function proposalTone(status: RunDetailResponse["proposal_status"]): string {
  switch (status) {
    case "executed":
      return "status-pill status-pill-answered";
    case "action_draft":
    case "action_editing":
    case "action_validation_error":
      return "status-pill status-pill-partial";
    case "rejected":
    case "execution_failed":
      return "status-pill status-pill-unsupported";
    default:
      return "status-pill";
  }
}

export function payloadToEditorValue(value: string | string[]): string {
  return Array.isArray(value) ? value.join("\n") : value;
}

export function payloadToDisplayValue(value: string | string[]): string {
  return Array.isArray(value) ? value.join(", ") : value;
}

export function buildDraftFields(run: RunDetailResponse | null): Record<string, string> {
  if (!run?.action_proposal) {
    return {};
  }

  return Object.fromEntries(
    Object.entries(run.action_proposal.draft_payload).map(([key, value]) => [
      key,
      payloadToEditorValue(value)
    ])
  );
}

export function buildDraftPayload(
  fields: Record<string, string>
): Record<string, string | string[]> {
  return Object.fromEntries(
    Object.entries(fields).map(([key, value]) => {
      if (listPayloadFields.has(key)) {
        return [
          key,
          value
            .split("\n")
            .map((item) => item.trim())
            .filter(Boolean)
        ];
      }

      return [key, value.trim()];
    })
  );
}

export function fieldLabel(key: string): string {
  const labels: Record<string, string> = {
    create_helpdesk_ticket: "헬프데스크 티켓 생성",
    draft_email: "이메일 초안 작성",
    create_calendar_event: "캘린더 일정 생성",
    create_checklist: "체크리스트 생성",
    category: "카테고리",
    title: "제목",
    description: "설명",
    priority: "우선순위",
    attendees: "참석자",
    items: "항목",
    notes: "메모",
    owner: "담당자",
    assignee: "담당자",
    assigned_to: "담당자",
    visibility: "공개 범위",
    recipient: "수신자",
    subject: "제목",
    body: "본문",
    mailbox: "메일함",
    date: "날짜",
    start_date: "시작 날짜",
    starts_at: "시작 시간",
    ends_at: "종료 시간",
    time_range: "시간 범위",
    location: "위치",
    calendar_name: "캘린더",
    queue: "대기열",
    summary: "요약"
  };

  return labels[key] ?? key.replaceAll("_", " ");
}

export function fieldSourceLabel(source: ProposalFieldSource): string {
  switch (source) {
    case "extracted":
      return "추출됨";
    case "mixed":
      return "혼합";
    case "user_edited":
      return "사용자 수정";
    default:
      return "기본값";
  }
}

export function proposalStatusLabel(status: RunDetailResponse["proposal_status"]): string {
  switch (status) {
    case "action_draft":
      return "초안";
    case "action_editing":
      return "수정 중";
    case "action_validation_error":
      return "검증 오류";
    case "approval_pending":
      return "승인 대기";
    case "rejected":
      return "반려됨";
    case "approved":
      return "승인됨";
    case "executed":
      return "실행 완료";
    case "execution_failed":
      return "실행 실패";
    default:
      return "작업 없음";
  }
}

export function fieldSourceTone(source: ProposalFieldSource): string {
  switch (source) {
    case "extracted":
      return "source-chip source-chip-extracted";
    case "mixed":
      return "source-chip source-chip-mixed";
    case "user_edited":
      return "source-chip source-chip-user-edited";
    default:
      return "source-chip source-chip-default";
  }
}
