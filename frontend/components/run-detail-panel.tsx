import Link from "next/link";

import type { ProposalFieldSource, RunDetailResponse } from "@/lib/api";
import {
  buildDraftPayload,
  editableProposalStatuses,
  fieldLabel,
  fieldSourceLabel,
  fieldSourceTone,
  formatDate,
  providerLabel,
  proposalStatusLabel,
  proposalTone
} from "@/components/policy-pilot-shared";

type RunDetailPanelProps = {
  draftFields: Record<string, string>;
  isApprovalOpen: boolean;
  isLoading: boolean;
  onApprove: () => void;
  onApprovalOpenChange: (value: boolean) => void;
  onDraftFieldChange: (key: string, value: string) => void;
  onReject: () => void;
  onSaveDraft: () => void;
  run: RunDetailResponse | null;
};

function humanizeToolName(toolName?: string | null): string {
  if (!toolName) {
    return "승인 초안";
  }

  return fieldLabel(toolName);
}

function fieldIcon(key: string): string {
  switch (key) {
    case "assignee":
    case "assigned_to":
    case "owner":
      return "group";
    case "visibility":
      return "public";
    case "priority":
      return "flag";
    case "date":
    case "start_date":
    case "starts_at":
      return "event";
    case "attendees":
      return "group";
    default:
      return "edit_note";
  }
}

function payloadList(value: string | string[]): string[] {
  return Array.isArray(value) ? value : [value];
}

function ticketTitle(run: RunDetailResponse | null): string {
  if (!run) {
    return "승인 검토";
  }

  return run.action_proposal?.tool_name === "create_helpdesk_ticket"
    ? "분실 기기 티켓 검토"
    : "승인 검토";
}

function renderPreviewField(
  key: string,
  value: string | string[],
  source: ProposalFieldSource | string,
  itemSources?: ProposalFieldSource[]
) {
  const resolvedSource: ProposalFieldSource =
    source === "extracted" ||
    source === "mixed" ||
    source === "user_edited" ||
    source === "default"
      ? source
      : "default";

  return (
    <div className="approval-preview-field" key={key}>
      <div className="approval-preview-field-head">
        <p>{fieldLabel(key)}</p>
        <span className={fieldSourceTone(resolvedSource)}>
          {fieldSourceLabel(resolvedSource)}
        </span>
      </div>
      {Array.isArray(value) && itemSources && itemSources.length === value.length ? (
        <div className="approval-preview-list">
          {value.map((item, index) => (
            <div className="approval-preview-list-row" key={`${key}-${item}-${index}`}>
              <span className={fieldSourceTone(itemSources[index] ?? "default")}>
                {fieldSourceLabel(itemSources[index] ?? "default")}
              </span>
              <strong>{item}</strong>
            </div>
          ))}
        </div>
      ) : (
        <strong>{payloadList(value).join(", ")}</strong>
      )}
    </div>
  );
}

function renderSupportCard(
  supportCard: NonNullable<RunDetailResponse["support_card"]>
) {
  return (
    <div className="approval-support-card">
      <div className="approval-support-card-head">
        <div className="approval-support-card-icon">
          <span className="material-symbols-outlined">hub</span>
        </div>
        <div>
          <strong>{supportCard.title}</strong>
          <p>{supportCard.body}</p>
        </div>
      </div>

      <div className="approval-support-card-system">
        <span className="material-symbols-outlined">apartment</span>
        <span>{supportCard.system_name}</span>
      </div>

      {supportCard.bullets.length ? (
        <ul className="approval-support-card-list">
          {supportCard.bullets.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : null}

      {supportCard.cta_label ? (
        <span className="approval-support-card-chip">{supportCard.cta_label}</span>
      ) : null}
    </div>
  );
}

export function RunDetailPanel({
  draftFields,
  isApprovalOpen,
  isLoading,
  onApprove,
  onApprovalOpenChange,
  onDraftFieldChange,
  onReject,
  onSaveDraft,
  run
}: RunDetailPanelProps) {
  const hasEditableProposal = Boolean(
    run?.action_proposal && editableProposalStatuses.has(run.proposal_status)
  );
  const previewPayload = buildDraftPayload(draftFields);
  const sourceCards =
    run?.citations.map((citation) => ({
      id: citation.chunk_id,
      title: citation.title,
      subtitle: citation.section_title,
      icon: citation.source_path.toLowerCase().endsWith(".pdf") ? "menu_book" : "description"
    })) ?? [];
  const provenanceTags = run?.action_proposal
    ? Array.from(
        new Set([
          fieldLabel(run.action_proposal.tool_name),
          proposalStatusLabel(run.proposal_status),
          providerLabel(run.llm_provider),
          ...Object.values(run.action_proposal.draft_field_sources).map((source) =>
            fieldSourceLabel(source)
          )
        ])
      ).slice(0, 6)
    : [];
  const orderedFieldEntries = Object.entries(draftFields);

  return (
    <div className="approval-layout">
      <main className="approval-main">
        <div className="approval-main-header">
          <div>
            <div className="approval-inline-breadcrumb">
              <span>정책 상담</span>
              <span className="material-symbols-outlined">chevron_right</span>
              <span>승인 검토</span>
              {run ? (
                <span className={proposalTone(run.proposal_status)}>
                  {proposalStatusLabel(run.proposal_status)}
                </span>
              ) : null}
            </div>
            <h1>{ticketTitle(run)}</h1>
            <p>
              리비전 #{run?.action_proposal?.proposal_revision ?? 0} · 마지막 수정{" "}
              {run ? formatDate(run.proposal_updated_at ?? run.answered_at) : "방금 전"} ·{" "}
              {run?.llm_model ?? "AI 엔진"}
            </p>
          </div>
          <button className="approval-history-button" type="button">
            <span className="material-symbols-outlined">history</span>
            버전 기록 보기
          </button>
        </div>

        <div className="approval-tabs">
          <button className="approval-tab approval-tab-active" type="button">
            초안 검토
          </button>
          <button className="approval-tab" type="button">
            활동 기록
          </button>
          <button className="approval-tab" type="button">
            근거 분석
          </button>
        </div>

        {run ? (
          <div className="approval-content-stack">
            <section className="approval-card">
              <div className="approval-card-head">
                <span className="material-symbols-outlined">help_center</span>
                <h3>사용자 질문</h3>
              </div>
              <p className="approval-user-question">"{run.question}"</p>
            </section>

            <section className="approval-ai-card">
              <div className="approval-ai-badge">AI 생성</div>
              <div className="approval-card-head approval-card-head-primary">
                <span className="material-symbols-outlined">auto_awesome</span>
                <h3>제안 답변</h3>
              </div>
              <div className="approval-prose">
                <p>{run.answer}</p>
                {run.answer_rationale ? (
                  <p className="approval-prose-callout">{run.answer_rationale}</p>
                ) : null}
              </div>
              {run.support_card ? renderSupportCard(run.support_card) : null}
              {run.degraded_from_llm ? (
                <div className="approval-inline-warning">
                  <strong>규칙 기반 폴백이 기록되었습니다</strong>
                  <p>
                    {run.fallback_reason ??
                      "일부 판단 단계가 규칙 기반 흐름으로 전환되었습니다."}
                  </p>
                </div>
              ) : null}
            </section>

            <section>
              <div className="approval-card-head">
                <span className="material-symbols-outlined">link</span>
                <h3>근거 및 인용</h3>
              </div>
              <div className="approval-sources-grid">
                {sourceCards.length ? (
                  sourceCards.map((source) => (
                    <article className="approval-source-card" key={source.id}>
                      <div className="approval-source-left">
                        <div className="approval-source-icon">
                          <span className="material-symbols-outlined">{source.icon}</span>
                        </div>
                        <div>
                          <p>{source.title}</p>
                          <span>{source.subtitle}</span>
                        </div>
                      </div>
                      <span className="material-symbols-outlined approval-open-icon">
                        open_in_new
                      </span>
                    </article>
                  ))
                ) : (
                  <article className="approval-source-card">
                    <div className="approval-source-left">
                      <div className="approval-source-icon">
                        <span className="material-symbols-outlined">error</span>
                      </div>
                      <div>
                        <p>인용 문서가 없습니다</p>
                        <span>이 실행은 현재 지원 범위를 벗어났습니다.</span>
                      </div>
                    </div>
                  </article>
                )}
              </div>
            </section>

            {run.approved_payload_snapshot ? (
              <section className="approval-card approval-card-muted">
                <div className="approval-card-head">
                  <span className="material-symbols-outlined">verified</span>
                  <h3>승인 스냅샷</h3>
                </div>
                <p className="approval-support-copy">
                  리비전 {run.approved_payload_snapshot.proposal_revision}이{" "}
                  {formatDate(run.approved_payload_snapshot.approved_at)}에 승인되었습니다.
                </p>
                <div className="approval-preview-grid">
                  {Object.entries(run.approved_payload_snapshot.draft_payload).map(([key, value]) =>
                    renderPreviewField(
                      key,
                      value,
                      run.approved_payload_snapshot?.draft_field_sources?.[key] ?? "default",
                      run.approved_payload_snapshot?.draft_list_item_sources?.[key]
                    )
                  )}
                </div>
              </section>
            ) : null}

            {run.execution_result ? (
              <section className="approval-card approval-card-muted">
                <div className="approval-card-head">
                  <span className="material-symbols-outlined">task_alt</span>
                  <h3>실행 결과</h3>
                </div>
                <p className="approval-support-copy">{run.execution_result.summary}</p>
                <div className="approval-tag-row">
                  {Object.entries(run.execution_result.output).map(([key, value]) => (
                    <span className="approval-tag" key={key}>
                      {fieldLabel(key)}: {String(value)}
                    </span>
                  ))}
                </div>
              </section>
            ) : null}
          </div>
        ) : (
          <div className="approval-card">
            <p className="approval-support-copy">검토 데이터를 불러오는 중입니다.</p>
          </div>
        )}
      </main>

      <aside className="approval-sidebar">
        <div>
          <h2>{humanizeToolName(run?.action_proposal?.tool_name)}</h2>
          <p>게시 전에 작업 메타데이터를 검토하고 필요하면 수정하세요.</p>
        </div>

        {run?.action_proposal ? (
          <>
            <div className="approval-form-stack">
              {orderedFieldEntries.map(([key, value], index) => {
                const isListField = Array.isArray(previewPayload[key]);
                const isLongField = value.length > 90 || isListField;
                const isGridField = index >= 3 && index <= 4 && value.length < 50 && !isListField;

                const field = (
                  <label
                    className={`approval-form-field ${isGridField ? "approval-form-field-grid" : ""}`}
                    key={key}
                  >
                    <span>{fieldLabel(key)}</span>
                    {isLongField ? (
                      <textarea
                        className="approval-form-input approval-form-textarea"
                        onChange={(event) => {
                          onDraftFieldChange(key, event.target.value);
                        }}
                        rows={isListField ? 4 : 5}
                        value={value}
                      />
                    ) : (
                      <div className="approval-form-input approval-form-input-icon">
                        <span className="material-symbols-outlined">{fieldIcon(key)}</span>
                        <input
                          onChange={(event) => {
                            onDraftFieldChange(key, event.target.value);
                          }}
                          value={value}
                        />
                      </div>
                    )}
                  </label>
                );

                if (index === 3 && orderedFieldEntries[index + 1]) {
                  return (
                    <div className="approval-form-grid" key={`${key}-grid`}>
                      {field}
                      {(() => {
                        const [nextKey, nextValue] = orderedFieldEntries[index + 1];
                        const nextIsList = Array.isArray(previewPayload[nextKey]);
                        const nextLong = nextValue.length > 90 || nextIsList;
                        if (nextLong) {
                          return null;
                        }

                        return (
                          <label className="approval-form-field approval-form-field-grid" key={nextKey}>
                            <span>{fieldLabel(nextKey)}</span>
                            <div className="approval-form-input approval-form-input-icon">
                              <span className="material-symbols-outlined">{fieldIcon(nextKey)}</span>
                              <input
                                onChange={(event) => {
                                  onDraftFieldChange(nextKey, event.target.value);
                                }}
                                value={nextValue}
                              />
                            </div>
                          </label>
                        );
                      })()}
                    </div>
                  );
                }

                if (index === 4 && orderedFieldEntries[index - 1]) {
                  return null;
                }

                return field;
              })}
            </div>

            <div>
              <label className="approval-provenance-label">출처 태그</label>
              <div className="approval-tag-row">
                {provenanceTags.map((tag) => (
                  <span className="approval-tag" key={tag}>
                    {tag}
                  </span>
                ))}
              </div>
            </div>

            {hasEditableProposal ? (
              <div className="approval-action-stack">
                <button
                  className="approval-primary-button"
                  disabled={isLoading}
                  onClick={() => {
                    onApprovalOpenChange(true);
                  }}
                  type="button"
                >
                  <span className="material-symbols-outlined">verified</span>
                  승인 후 게시
                </button>
                <button
                  className="approval-secondary-button"
                  disabled={isLoading}
                  onClick={onReject}
                  type="button"
                >
                  <span className="material-symbols-outlined">edit_note</span>
                  반려 / 수정 요청
                </button>
                <button
                  className="approval-ghost-button"
                  disabled={isLoading}
                  onClick={onSaveDraft}
                  type="button"
                >
                  초안 저장
                </button>
                <p className="approval-footnote">
                  승인하면 이 답변과 작업 초안이 내부 업무 흐름에 바로 반영됩니다.
                </p>
              </div>
            ) : (
              <div className="approval-action-stack">
                <Link className="approval-ghost-button approval-link-button" href="/">
                  상담 화면으로 돌아가기
                </Link>
                <p className="approval-footnote">
                  이 실행은 더 이상 승인 사이드바에서 수정할 수 없습니다.
                </p>
              </div>
            )}

            {isApprovalOpen && hasEditableProposal ? (
              <div className="approval-sidebar-preview">
                <div className="approval-preview-title">
                  <div>
                    <p>승인 미리보기</p>
                    <strong>리비전 {run.action_proposal.proposal_revision}</strong>
                  </div>
                  <span className={proposalTone(run.proposal_status)}>
                    {proposalStatusLabel(run.proposal_status)}
                  </span>
                </div>
                <div className="approval-preview-grid">
                  {Object.entries(previewPayload).map(([key, value]) =>
                    renderPreviewField(
                      key,
                      value,
                      run.action_proposal?.draft_field_sources?.[key] ?? "default",
                      run.action_proposal?.draft_list_item_sources?.[key]
                    )
                  )}
                </div>
                <div className="approval-preview-actions">
                  <button
                    className="approval-ghost-button"
                    onClick={() => {
                      onApprovalOpenChange(false);
                    }}
                    type="button"
                  >
                    승인 취소
                  </button>
                  <button
                    className="approval-primary-button"
                    disabled={isLoading}
                    onClick={onApprove}
                    type="button"
                  >
                    <span className="material-symbols-outlined">verified</span>
                    지금 승인
                  </button>
                </div>
              </div>
            ) : null}
          </>
        ) : (
          <div className="approval-card approval-card-muted">
            <p className="approval-support-copy">
              이 실행에는 작업 초안이 생성되지 않았습니다. 다음 단계가 분명한 정책 질문을
              다시 입력해 보세요.
            </p>
          </div>
        )}
      </aside>
    </div>
  );
}
