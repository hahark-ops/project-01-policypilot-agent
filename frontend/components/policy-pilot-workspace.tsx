"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, useTransition } from "react";

import {
  approveRun,
  askQuestion,
  deleteSession,
  type DocumentSummary,
  fetchDocuments,
  fetchRun,
  fetchSession,
  fetchSessions,
  type ProposalFieldSource,
  fetchSystemStatus,
  importSeedCorpus,
  type RunDetailResponse,
  rejectRun,
  type SessionDetailResponse,
  type SessionMessage,
  type SessionSummary,
  postSessionMessage,
  type SupportCard,
  type SystemStatus,
  updateActionDraft
} from "@/lib/api";
import {
  buildDraftFields,
  buildDraftPayload,
  answerStatusLabel,
  confidenceLabel,
  confidenceTone,
  corpusTopics,
  decisionSourcesSummary,
  editableProposalStatuses,
  fieldLabel,
  fieldSourceLabel,
  fieldSourceTone,
  formatDate,
  listPayloadFields,
  promptSuggestions,
  proposalStatusLabel,
  proposalTone,
  providerLabel,
  statusTone
} from "@/components/policy-pilot-shared";
import { ProductTopbar } from "@/components/product-topbar";
import { userInitials } from "@/components/topbar-utils";

const operatorProfile = {
  name: "Alex Rivera",
  role: "인사 운영"
};

function shortRunTimestamp(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return new Intl.DateTimeFormat("ko-KR", {
    hour: "numeric",
    minute: "2-digit"
  }).format(date);
}

function shortDayTimestamp(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return new Intl.DateTimeFormat("ko-KR", {
    month: "short",
    day: "numeric"
  }).format(date);
}

function buildConversationTitle(question?: string | null): string {
  if (!question) {
    return "정책 상담";
  }

  const trimmed = question.trim();
  if (trimmed.length <= 42) {
    return trimmed;
  }

  return `${trimmed.slice(0, 39).trimEnd()}...`;
}

function buildQuarterLabel(value?: string | null): string {
  const date = value ? new Date(value) : new Date();
  if (Number.isNaN(date.getTime())) {
    return "현재";
  }

  const quarter = Math.floor(date.getMonth() / 3) + 1;
  return `${date.getFullYear()}년 ${quarter}분기`;
}

function actionIcon(toolName?: string | null): string {
  switch (toolName) {
    case "create_helpdesk_ticket":
      return "confirmation_number";
    case "draft_email":
      return "mail";
    case "create_calendar_event":
      return "event";
    case "create_checklist":
      return "checklist";
    default:
      return "summarize";
  }
}

function sourceIcon(sourcePath: string, format?: string): string {
  if (sourcePath.toLowerCase().endsWith(".pdf") || format === "pdf") {
    return "picture_as_pdf";
  }

  return "description";
}

function renderSupportCard(card: SupportCard) {
  return (
    <div className="policy-support-card">
      <div className="policy-support-card-head">
        <div className="policy-support-card-icon">
          <span className="material-symbols-outlined">hub</span>
        </div>
        <div>
          <strong>{card.title}</strong>
          <p>{card.body}</p>
        </div>
      </div>

      <div className="policy-support-card-system">
        <span className="material-symbols-outlined">apartment</span>
        <span>{card.system_name}</span>
      </div>

      {card.bullets.length ? (
        <ul className="policy-support-card-list">
          {card.bullets.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : null}

      {card.cta_label ? <span className="policy-support-card-chip">{card.cta_label}</span> : null}
    </div>
  );
}

function findLatestAssistantMessage(
  session: SessionDetailResponse | null
): SessionMessage | null {
  if (!session) {
    return null;
  }

  for (let index = session.messages.length - 1; index >= 0; index -= 1) {
    const candidate = session.messages[index];
    if (candidate.role === "assistant") {
      return candidate;
    }
  }

  return null;
}

export function PolicyPilotWorkspace() {
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [activeSession, setActiveSession] = useState<SessionDetailResponse | null>(null);
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [selectedMessageId, setSelectedMessageId] = useState<string | null>(null);
  const [selectedRun, setSelectedRun] = useState<RunDetailResponse | null>(null);
  const [draftFields, setDraftFields] = useState<Record<string, string>>({});
  const [question, setQuestion] = useState(promptSuggestions[0]);
  const [isApprovalOpen, setIsApprovalOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, startTransition] = useTransition();

  async function hydrateSelectedRun(
    session: SessionDetailResponse | null,
    preferredMessageId?: string
  ) {
    const targetMessageId = preferredMessageId ?? session?.selected_message_id ?? null;
    const fallbackMessage =
      session?.messages.find((message) => message.message_id === targetMessageId) ??
      findLatestAssistantMessage(session);

    if (!fallbackMessage || !fallbackMessage.run_id) {
      setSelectedMessageId(null);
      setSelectedRun(null);
      return;
    }

    setSelectedMessageId(fallbackMessage.message_id);
    const run = await fetchRun(fallbackMessage.run_id);
    setSelectedRun(run);
  }

  async function loadWorkspace(
    preferredSessionId?: string,
    preferredMessageId?: string
  ) {
    setError(null);

    try {
      const [status, documentPayload, sessionPayload] = await Promise.all([
        fetchSystemStatus(),
        fetchDocuments(),
        fetchSessions()
      ]);

      setSystemStatus(status);
      setDocuments(documentPayload.documents);
      setSessions(sessionPayload.sessions);

      const targetSessionId =
        preferredSessionId ??
        selectedSessionId ??
        activeSession?.session_id ??
        sessionPayload.sessions[0]?.session_id ??
        null;

      if (!targetSessionId) {
        setActiveSession(null);
        setSelectedSessionId(null);
        setSelectedMessageId(null);
        setSelectedRun(null);
        return;
      }

      try {
        const sessionDetail = await fetchSession(targetSessionId);
        setActiveSession(sessionDetail);
        setSelectedSessionId(targetSessionId);
        await hydrateSelectedRun(sessionDetail, preferredMessageId);
      } catch {
        const fallbackSessionId = sessionPayload.sessions[0]?.session_id ?? null;
        if (!fallbackSessionId) {
          setActiveSession(null);
          setSelectedSessionId(null);
          setSelectedMessageId(null);
          setSelectedRun(null);
          return;
        }

        const sessionDetail = await fetchSession(fallbackSessionId);
        setActiveSession(sessionDetail);
        setSelectedSessionId(fallbackSessionId);
        await hydrateSelectedRun(sessionDetail);
      }
    } catch (caughtError) {
      const message =
        caughtError instanceof Error
          ? caughtError.message
          : "PolicyPilot 작업 공간을 불러오지 못했습니다.";
      setError(message);
    }
  }

  useEffect(() => {
    startTransition(() => {
      void loadWorkspace();
    });
  }, []);

  useEffect(() => {
    setDraftFields(buildDraftFields(selectedRun));
    setIsApprovalOpen(false);
  }, [
    selectedRun?.run_id,
    selectedRun?.action_proposal?.proposal_revision,
    selectedRun?.proposal_status
  ]);

  const hasEditableProposal = Boolean(
    selectedRun?.action_proposal && editableProposalStatuses.has(selectedRun.proposal_status)
  );

  const hasUnsavedDraftChanges = useMemo(() => {
    if (!selectedRun?.action_proposal || !hasEditableProposal) {
      return false;
    }

    const baseline = buildDraftPayload(buildDraftFields(selectedRun));
    const current = buildDraftPayload(draftFields);
    return JSON.stringify(baseline) !== JSON.stringify(current);
  }, [draftFields, hasEditableProposal, selectedRun]);

  function confirmDraftDiscard(): boolean {
    if (!hasUnsavedDraftChanges) {
      return true;
    }

    return window.confirm("저장하지 않은 초안 변경사항이 있습니다. 이동하면 변경사항이 사라집니다.");
  }

  async function handleImport() {
    setError(null);

    try {
      await importSeedCorpus();
      await loadWorkspace();
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "시드 코퍼스 불러오기에 실패했습니다.";
      setError(message);
    }
  }

  async function handleAsk() {
    if (!confirmDraftDiscard()) {
      return;
    }

    setError(null);
    const isFirstTurn = !selectedSessionId;

    try {
      if (!selectedSessionId) {
        const compatRun = await askQuestion(question);
        const compatRunDetail = await fetchRun(compatRun.run_id);
        setQuestion("");
        await loadWorkspace(
          compatRunDetail.session_id ?? undefined,
          compatRunDetail.assistant_message_id ?? undefined
        );
        return;
      }

      const response = await postSessionMessage(selectedSessionId, question);
      setQuestion("");
      await loadWorkspace(selectedSessionId, response.assistant_message.message_id);
    } catch (caughtError) {
      if (isFirstTurn) {
        try {
          await loadWorkspace();
        } catch {
          // Keep the original error if the recovery refresh also fails.
        }
      }
      const message =
        caughtError instanceof Error ? caughtError.message : "질문 처리에 실패했습니다.";
      setError(message);
    }
  }

  async function handleSelectSession(sessionId: string) {
    if (!confirmDraftDiscard()) {
      return;
    }

    setError(null);

    try {
      const session = await fetchSession(sessionId);
      setActiveSession(session);
      setSelectedSessionId(sessionId);
      await hydrateSelectedRun(session);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "선택한 대화를 불러오지 못했습니다.";
      setError(message);
    }
  }

  async function handleSelectMessage(message: SessionMessage) {
    if (!confirmDraftDiscard()) {
      return;
    }

    setSelectedMessageId(message.message_id);
    setIsApprovalOpen(false);

    if (!message.run_id) {
      setSelectedRun(null);
      return;
    }

    try {
      const run = await fetchRun(message.run_id);
      setSelectedRun(run);
    } catch (caughtError) {
      const messageText =
        caughtError instanceof Error ? caughtError.message : "선택한 턴 상세를 불러오지 못했습니다.";
      setError(messageText);
    }
  }

  async function handleDeleteSession(sessionId: string) {
    const targetSession = sessions.find((session) => session.session_id === sessionId);
    const label = targetSession?.title ?? "이 대화";
    const requiresDraftDiscard =
      hasUnsavedDraftChanges && selectedRun?.session_id === sessionId;

    if (requiresDraftDiscard) {
      const discardConfirmed = window.confirm(
        "저장하지 않은 초안 변경사항이 있습니다. 이 세션을 삭제하면 변경사항이 사라집니다."
      );
      if (!discardConfirmed) {
        return;
      }
    }

    const confirmed = window.confirm(
      `'${label}' 세션을 삭제할까요?\n이 세션의 모든 대화와 연결된 실행 기록이 함께 삭제됩니다.`
    );

    if (!confirmed) {
      return;
    }

    setError(null);

    try {
      await deleteSession(sessionId);
      const remainingSessions = sessions.filter(
        (session) => session.session_id !== sessionId
      );
      const nextSessionId =
        selectedSessionId === sessionId
          ? remainingSessions[0]?.session_id ?? null
          : selectedSessionId;
      await loadWorkspace(nextSessionId ?? undefined);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "대화 삭제에 실패했습니다.";
      setError(message);
    }
  }

  async function handleSaveDraft() {
    if (!selectedRun?.action_proposal) {
      return;
    }

    setError(null);

    try {
      const updatedRun = await updateActionDraft(
        selectedRun.run_id,
        buildDraftPayload(draftFields)
      );
      setSelectedRun(updatedRun);
      await loadWorkspace(selectedSessionId ?? updatedRun.session_id ?? undefined, selectedRun.assistant_message_id ?? undefined);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "초안 저장에 실패했습니다.";
      setError(message);
    }
  }

  async function handleApprove() {
    if (!selectedRun?.action_proposal) {
      return;
    }

    setError(null);

    try {
      const updatedRun = await approveRun(
        selectedRun.run_id,
        selectedRun.action_proposal.proposal_revision
      );
      setSelectedRun(updatedRun);
      setIsApprovalOpen(false);
      await loadWorkspace(selectedSessionId ?? updatedRun.session_id ?? undefined, updatedRun.assistant_message_id ?? undefined);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "승인 처리에 실패했습니다.";
      setError(message);
    }
  }

  async function handleReject() {
    if (!selectedRun?.action_proposal) {
      return;
    }

    setError(null);

    try {
      const updatedRun = await rejectRun(selectedRun.run_id);
      setSelectedRun(updatedRun);
      setIsApprovalOpen(false);
      await loadWorkspace(selectedSessionId ?? updatedRun.session_id ?? undefined, updatedRun.assistant_message_id ?? undefined);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "반려 처리에 실패했습니다.";
      setError(message);
    }
  }

  function resetWorkspaceView() {
    if (!confirmDraftDiscard()) {
      return;
    }

    setActiveSession(null);
    setSelectedSessionId(null);
    setSelectedMessageId(null);
    setSelectedRun(null);
    setQuestion("");
    setDraftFields({});
    setIsApprovalOpen(false);
    setError(null);
  }

  const readinessValue = systemStatus?.status ?? "system_not_ready";
  const canAsk = readinessValue === "ready";
  const previewPayload = useMemo(() => buildDraftPayload(draftFields), [draftFields]);
  const selectedAssistantMessage = useMemo(
    () =>
      activeSession?.messages.find((message) => message.message_id === selectedMessageId) ??
      findLatestAssistantMessage(activeSession),
    [activeSession, selectedMessageId]
  );

  const evidenceDocuments = useMemo(() => {
    if (selectedRun?.citations.length) {
      return selectedRun.citations.map((citation) => ({
        id: citation.chunk_id,
        title: citation.title,
        subtitle: citation.section_title,
        detail: citation.source_path,
        icon: sourceIcon(citation.source_path),
        score: citation.score
      }));
    }

    if (selectedAssistantMessage?.citations.length) {
      return selectedAssistantMessage.citations.map((citation) => ({
        id: citation.chunk_id,
        title: citation.title,
        subtitle: citation.section_title,
        detail: citation.source_path,
        icon: sourceIcon(citation.source_path),
        score: citation.score
      }));
    }

    return documents.slice(0, 4).map((document) => ({
      id: document.document_id,
      title: document.title,
      subtitle: document.category,
      detail: document.source_path,
      icon: sourceIcon(document.source_path, document.source_format)
    }));
  }, [documents, selectedAssistantMessage, selectedRun]);

  const contextTags = useMemo(() => {
    const nextTags = new Set<string>();

    nextTags.add("로컬 우선");
    nextTags.add(providerLabel(systemStatus?.llm_provider ?? "none"));

    if (selectedRun?.citations.length) {
      selectedRun.citations.forEach((citation) => {
        nextTags.add(citation.section_title);
      });
    } else if (selectedAssistantMessage?.citations.length) {
      selectedAssistantMessage.citations.forEach((citation) => {
        nextTags.add(citation.section_title);
      });
    } else {
      documents.slice(0, 3).forEach((document) => {
        nextTags.add(document.category);
      });
    }

    if (selectedRun?.degraded_from_llm) {
      nextTags.add("폴백 기록");
    }

    return Array.from(nextTags).slice(0, 6);
  }, [documents, selectedAssistantMessage, selectedRun, systemStatus?.llm_provider]);

  const conversationTitle = activeSession?.title ?? "정책 상담";
  const headerQuarter = buildQuarterLabel(
    activeSession?.last_message_at ?? systemStatus?.last_imported_at
  );
  const promptPlaceholder = canAsk
    ? "PolicyPilot에게 정책 질문을 입력하세요..."
    : "질문 전에 시드 코퍼스를 먼저 불러오세요.";
  const actionButtonLabel = selectedRun?.action_proposal
    ? hasEditableProposal
      ? "승인 검토"
      : selectedRun.execution_result
        ? "실행 상세 보기"
        : "상세 보기"
    : "권장 작업 없음";

  function renderPreviewField(
    key: string,
    value: string | string[],
    itemSources?: ProposalFieldSource[]
  ) {
    const source = selectedRun?.action_proposal?.draft_field_sources?.[key] ?? "default";

    return (
      <div className="policy-preview-field" key={key}>
        <div className="policy-preview-head">
          <p>{fieldLabel(key)}</p>
          <span className={fieldSourceTone(source)}>{fieldSourceLabel(source)}</span>
        </div>
        {Array.isArray(value) && itemSources && itemSources.length === value.length ? (
          <div className="policy-preview-list">
            {value.map((item, index) => (
              <div className="policy-preview-list-row" key={`${key}-${item}-${index}`}>
                <span className={fieldSourceTone(itemSources[index] ?? "default")}>
                  {fieldSourceLabel(itemSources[index] ?? "default")}
                </span>
                <strong>{item}</strong>
              </div>
            ))}
          </div>
        ) : (
          <strong className="policy-preview-value">
            {Array.isArray(value) ? value.join(", ") : value}
          </strong>
        )}
      </div>
    );
  }

  return (
    <div className="product-page">
      <ProductTopbar activeSection="chat" profileName={operatorProfile.name} />

      <div className="policy-shell">
        <aside className="policy-sidebar">
          <div className="policy-sidebar-action">
            <button className="policy-new-conversation" onClick={resetWorkspaceView} type="button">
              <span className="material-symbols-outlined">add_comment</span>
              새 대화
            </button>
          </div>

          <nav className="policy-sidebar-nav">
            <div className="policy-sidebar-label">대화 세션</div>
            {sessions.length === 0 ? (
              <div className="policy-empty-sidebar-card">
                <strong>아직 대화가 없습니다</strong>
                <p>정책 문서를 불러온 뒤 첫 질문을 남기면 대화가 시작됩니다.</p>
              </div>
            ) : (
              sessions.map((session) => (
                <div className="policy-chat-row" key={session.session_id}>
                  <button
                    className={`policy-chat-link ${
                      selectedSessionId === session.session_id ? "policy-chat-link-active" : ""
                    }`}
                    onClick={() => {
                      startTransition(() => {
                        void handleSelectSession(session.session_id);
                      });
                    }}
                    type="button"
                  >
                    <span className="material-symbols-outlined">forum</span>
                    <div className="policy-chat-link-copy">
                      <span>{session.title}</span>
                      <small>
                        {shortDayTimestamp(session.last_message_at)} ·{" "}
                        {session.last_status
                          ? answerStatusLabel(session.last_status)
                          : "진행 중"}
                      </small>
                    </div>
                  </button>
                  <button
                    aria-label={`${session.title} 삭제`}
                    className="policy-chat-delete"
                    disabled={isLoading}
                    onClick={() => {
                      startTransition(() => {
                        void handleDeleteSession(session.session_id);
                      });
                    }}
                    type="button"
                  >
                    <span className="material-symbols-outlined">delete</span>
                  </button>
                </div>
              ))
            )}
          </nav>
        </aside>

        <main className="policy-main">
          <header className="policy-header">
            <div className="policy-header-copy">
              <h2>{conversationTitle}</h2>
              <span className="policy-header-pill">{headerQuarter}</span>
            </div>
          </header>

          <div className="policy-thread">
            {error ? <div className="policy-error-banner">{error}</div> : null}

            {activeSession?.messages.length ? (
              activeSession.messages.map((message) =>
                message.role === "user" ? (
                  <div className="policy-message policy-message-user" key={message.message_id}>
                    <div className="policy-message-avatar policy-message-avatar-user">
                      {userInitials(operatorProfile.name)}
                    </div>
                    <div className="policy-message-stack policy-message-stack-user">
                      <div className="policy-message-meta">
                        <span className="policy-message-time">
                          {shortRunTimestamp(message.created_at)}
                        </span>
                        <span className="policy-message-label">나</span>
                      </div>
                      <div className="policy-message-bubble policy-message-bubble-user">
                        <p>{message.content}</p>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="policy-message" key={message.message_id}>
                    <div className="policy-message-avatar policy-message-avatar-assistant">
                      <span className="material-symbols-outlined">smart_toy</span>
                    </div>
                    <div className="policy-message-stack">
                      <div className="policy-message-meta">
                        <span className="policy-message-label">PolicyPilot</span>
                        <span className="policy-message-time">
                          {shortRunTimestamp(
                            message.run_summary?.answered_at ?? message.created_at
                          )}
                        </span>
                      </div>
                      <button
                        className={`policy-message-bubble policy-message-bubble-assistant ${
                          selectedMessageId === message.message_id
                            ? "policy-message-bubble-selected"
                            : ""
                        }`}
                        onClick={() => {
                          startTransition(() => {
                            void handleSelectMessage(message);
                          });
                        }}
                        type="button"
                      >
                        <p>{message.content}</p>

                        {message.support_card ? renderSupportCard(message.support_card) : null}

                        {message.run_summary ? (
                          <>
                            <div className="policy-message-summary">
                              <span className={statusTone(message.run_summary.answer_status)}>
                                {answerStatusLabel(message.run_summary.answer_status)}
                              </span>
                              <span className={confidenceTone(message.run_summary.confidence)}>
                                {confidenceLabel(message.run_summary.confidence)}
                              </span>
                              <span className={proposalTone(message.run_summary.proposal_status)}>
                                {proposalStatusLabel(message.run_summary.proposal_status)}
                              </span>
                            </div>

                            {message.run_summary.degraded_from_llm ? (
                              <div className="policy-inline-note">
                                <strong>규칙 기반 폴백이 기록되었습니다</strong>
                                <p>
                                  {message.run_summary.fallback_reason ??
                                    "일부 판단 단계가 규칙 기반 흐름으로 전환되었습니다."}
                                </p>
                              </div>
                            ) : null}

                            <div className="policy-message-links">
                              {message.run_summary.tool_name ? (
                                <span className="policy-mini-pill">
                                  {fieldLabel(message.run_summary.tool_name)}
                                </span>
                              ) : null}
                              {message.run_id ? (
                                <Link
                                  className="policy-action-link"
                                  href={`/runs/${message.run_id}`}
                                  onClick={(event) => {
                                    event.stopPropagation();
                                  }}
                                >
                                  실행 상세 보기
                                </Link>
                              ) : null}
                            </div>
                          </>
                        ) : null}
                      </button>
                    </div>
                  </div>
                )
              )
            ) : (
              <div className="policy-message">
                <div className="policy-message-avatar policy-message-avatar-assistant">
                  <span className="material-symbols-outlined">smart_toy</span>
                </div>
                <div className="policy-message-stack">
                  <div className="policy-message-meta">
                    <span className="policy-message-label">PolicyPilot</span>
                    <span className="policy-message-time">준비됨</span>
                  </div>
                  <div className="policy-message-bubble policy-message-bubble-assistant">
                    <p>
                      출장, 휴가, 원격 근무, 기기 분실, 비용 정산, 승인 절차처럼 사내 정책과
                      관련된 질문을 입력하세요. 같은 대화 안에서 후속 질문을 이어가면 최근
                      대화 문맥을 참고해 답변합니다.
                    </p>
                    <p className="policy-message-rationale">
                      현재 {documents.length || 8}개의 시드 정책 문서를 기준으로 근거 인용과
                      작업 초안을 제공합니다.
                    </p>
                    {!canAsk ? (
                      <div className="policy-inline-note">
                        <strong>{systemStatus?.message ?? "작업 공간이 아직 준비되지 않았습니다."}</strong>
                        <p>메인 채팅을 사용하려면 먼저 시드 코퍼스를 불러오세요.</p>
                      </div>
                    ) : null}
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="policy-composer-shell">
            <div className="policy-composer">
              <div className="policy-composer-side policy-composer-side-left">
                {canAsk ? (
                  <button className="policy-composer-icon" type="button">
                    <span className="material-symbols-outlined">add_circle</span>
                  </button>
                ) : (
                  <button
                    className="policy-composer-icon"
                    disabled={isLoading}
                    onClick={() => {
                      startTransition(() => {
                        void handleImport();
                      });
                    }}
                    type="button"
                  >
                    <span className="material-symbols-outlined">database_upload</span>
                  </button>
                )}
              </div>
              <textarea
                className="policy-composer-input"
                disabled={!canAsk || isLoading}
                onChange={(event) => {
                  setQuestion(event.target.value);
                }}
                placeholder={promptPlaceholder}
                rows={1}
                value={question}
              />
              <div className="policy-composer-side policy-composer-side-right">
                <button
                  className="policy-send-button"
                  disabled={!canAsk || isLoading || question.trim().length < 5}
                  onClick={() => {
                    startTransition(() => {
                      void handleAsk();
                    });
                  }}
                  type="button"
                >
                  <span className="material-symbols-outlined">send</span>
                </button>
              </div>
            </div>
            <p className="policy-composer-note">
              PolicyPilot의 답변은 참고용입니다. 최종 판단 전에는 반드시 공식 문서를 확인하세요.
            </p>
          </div>
        </main>

        <aside className="policy-details">
          <div className="policy-details-header">
            <h3>
              <span className="material-symbols-outlined">menu_book</span>
              상세 정보 및 근거
            </h3>
          </div>

          <div className="policy-details-body">
            <section className="policy-details-section">
              <h4>인용 문서</h4>
              <ul className="policy-source-list">
                {evidenceDocuments.map((document) => (
                  <li key={document.id}>
                    <article className="policy-source-card">
                      <span
                        className={`material-symbols-outlined policy-source-icon ${
                          document.icon === "picture_as_pdf" ? "policy-source-icon-pdf" : ""
                        }`}
                      >
                        {document.icon}
                      </span>
                      <div className="policy-source-copy">
                        <p>{document.title}</p>
                        <span>{document.subtitle}</span>
                        {"score" in document && typeof document.score === "number" ? (
                          <small>점수 {document.score.toFixed(1)}</small>
                        ) : null}
                      </div>
                    </article>
                  </li>
                ))}
              </ul>
            </section>

            <section className="policy-details-section">
              <h4>권장 작업</h4>
              {selectedRun?.action_proposal ? (
                <div className="policy-action-stack">
                  <div className="policy-action-card">
                    <div className="policy-action-head">
                      <div className="policy-action-icon">
                        <span className="material-symbols-outlined">
                          {actionIcon(selectedRun.action_proposal.tool_name)}
                        </span>
                      </div>
                      <div className="policy-action-copy">
                        <h5>{fieldLabel(selectedRun.action_proposal.tool_name)}</h5>
                        <p>{selectedRun.action_proposal.reason}</p>
                      </div>
                    </div>

                    <div className="policy-action-badges">
                      <span className={proposalTone(selectedRun.proposal_status)}>
                        {proposalStatusLabel(selectedRun.proposal_status)}
                      </span>
                      <span className="policy-mini-pill">
                        {decisionSourcesSummary(selectedRun.decision_sources)}
                      </span>
                    </div>

                    <button
                      className="policy-action-button"
                      disabled={isLoading}
                      onClick={() => {
                        if (hasEditableProposal) {
                          setIsApprovalOpen((current) => !current);
                        }
                      }}
                      type="button"
                    >
                      {actionButtonLabel}
                    </button>

                    {!hasEditableProposal ? (
                      <Link className="policy-action-link" href={`/runs/${selectedRun.run_id}`}>
                        전체 실행 상세 보기
                      </Link>
                    ) : null}
                  </div>

                  {hasEditableProposal ? (
                    <div className="policy-draft-editor">
                      {Object.entries(draftFields).map(([key, value]) => (
                        <label className="policy-draft-field" key={key}>
                          <span>{fieldLabel(key)}</span>
                          {value.length > 90 || listPayloadFields.has(key) ? (
                            <textarea
                              className="policy-draft-input policy-draft-textarea"
                              onChange={(event) => {
                                setDraftFields((current) => ({
                                  ...current,
                                  [key]: event.target.value
                                }));
                              }}
                              rows={listPayloadFields.has(key) ? 4 : 5}
                              value={value}
                            />
                          ) : (
                            <input
                              className="policy-draft-input"
                              onChange={(event) => {
                                setDraftFields((current) => ({
                                  ...current,
                                  [key]: event.target.value
                                }));
                              }}
                              value={value}
                            />
                          )}
                        </label>
                      ))}

                      <div className="policy-draft-actions">
                        <button
                          className="policy-secondary-button"
                          disabled={isLoading}
                          onClick={() => {
                            startTransition(() => {
                              void handleSaveDraft();
                            });
                          }}
                          type="button"
                        >
                          초안 저장
                        </button>
                        <button
                          className="policy-secondary-button policy-secondary-button-danger"
                          disabled={isLoading}
                          onClick={() => {
                            startTransition(() => {
                              void handleReject();
                            });
                          }}
                          type="button"
                        >
                          반려
                        </button>
                      </div>
                    </div>
                  ) : null}

                  {isApprovalOpen && hasEditableProposal ? (
                    <div className="policy-approval-card">
                      <div className="policy-approval-head">
                        <div>
                          <p>승인 미리보기</p>
                          <strong>리비전 {selectedRun.action_proposal.proposal_revision}</strong>
                        </div>
                        <span className="policy-mini-pill">
                          {fieldLabel(selectedRun.action_proposal.tool_name)}
                        </span>
                      </div>

                      <div className="policy-preview-grid">
                        {Object.entries(previewPayload).map(([key, value]) =>
                          renderPreviewField(
                            key,
                            value,
                            selectedRun.action_proposal?.draft_list_item_sources?.[key]
                          )
                        )}
                      </div>

                      <div className="policy-draft-actions">
                        <button
                          className="policy-secondary-button"
                          onClick={() => {
                            setIsApprovalOpen(false);
                          }}
                          type="button"
                        >
                          취소
                        </button>
                        <button
                          className="policy-action-button"
                          disabled={isLoading}
                          onClick={() => {
                            startTransition(() => {
                              void handleApprove();
                            });
                          }}
                          type="button"
                        >
                          승인 후 실행
                        </button>
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : (
                <div className="policy-action-empty">
                  <p>아직 작업 초안이 없습니다.</p>
                  <span>정책 문맥상 다음 단계가 분명할 때만 작업 카드가 나타납니다.</span>
                </div>
              )}
            </section>

            <section className="policy-details-section">
              <h4>문맥 태그</h4>
              <div className="policy-tag-row">
                {contextTags.map((tag) => (
                  <span className="policy-context-tag" key={tag}>
                    {tag}
                  </span>
                ))}
                {selectedRun?.approved_payload_snapshot ? (
                  <span className="policy-context-tag">
                    승인됨 {formatDate(selectedRun.approved_payload_snapshot.approved_at)}
                  </span>
                ) : null}
                {!selectedRun && !contextTags.length
                  ? corpusTopics.slice(0, 3).map((topic) => (
                      <span className="policy-context-tag" key={topic}>
                        {topic}
                      </span>
                    ))
                  : null}
              </div>
            </section>
          </div>
        </aside>
      </div>
    </div>
  );
}
