"use client";

import { useEffect, useState, useTransition } from "react";

import {
  approveRun,
  fetchRun,
  rejectRun,
  type RunDetailResponse,
  updateActionDraft
} from "@/lib/api";
import { buildDraftFields, buildDraftPayload, formatDate } from "@/components/policy-pilot-shared";
import { ProductTopbar } from "@/components/product-topbar";
import { RunDetailPanel } from "@/components/run-detail-panel";

type RunDetailRouteProps = {
  runId: string;
};

const operatorProfile = {
  name: "Alex Rivera"
};

export function RunDetailRoute({ runId }: RunDetailRouteProps) {
  const [run, setRun] = useState<RunDetailResponse | null>(null);
  const [draftFields, setDraftFields] = useState<Record<string, string>>({});
  const [isApprovalOpen, setIsApprovalOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, startTransition] = useTransition();

  async function loadRun(targetRunId: string) {
    setError(null);

    try {
      const detail = await fetchRun(targetRunId);
      setRun(detail);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "실행 상세 정보를 불러오지 못했습니다.";
      setError(message);
    }
  }

  useEffect(() => {
    startTransition(() => {
      void loadRun(runId);
    });
  }, [runId]);

  useEffect(() => {
    setDraftFields(buildDraftFields(run));
    setIsApprovalOpen(false);
  }, [run?.run_id, run?.action_proposal?.proposal_revision, run?.proposal_status]);

  async function handleSaveDraft() {
    if (!run?.action_proposal) {
      return;
    }

    setError(null);

    try {
      const updatedRun = await updateActionDraft(run.run_id, buildDraftPayload(draftFields));
      setRun(updatedRun);
      await loadRun(updatedRun.run_id);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "초안 저장에 실패했습니다.";
      setError(message);
    }
  }

  async function handleApprove() {
    if (!run?.action_proposal) {
      return;
    }

    setError(null);

    try {
      const updatedRun = await approveRun(
        run.run_id,
        run.action_proposal.proposal_revision
      );
      setRun(updatedRun);
      setIsApprovalOpen(false);
      await loadRun(updatedRun.run_id);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "승인 처리에 실패했습니다.";
      setError(message);
    }
  }

  async function handleReject() {
    if (!run?.action_proposal) {
      return;
    }

    setError(null);

    try {
      const updatedRun = await rejectRun(run.run_id);
      setRun(updatedRun);
      setIsApprovalOpen(false);
      await loadRun(updatedRun.run_id);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "반려 처리에 실패했습니다.";
      setError(message);
    }
  }

  return (
    <div className="product-page">
      <ProductTopbar activeSection="chat" profileName={operatorProfile.name} />

      <div className="approval-shell">
        {error ? <div className="approval-error-banner">{error}</div> : null}

        <RunDetailPanel
          draftFields={draftFields}
          isApprovalOpen={isApprovalOpen}
          isLoading={isLoading}
          onApprove={() => {
            startTransition(() => {
              void handleApprove();
            });
          }}
          onApprovalOpenChange={setIsApprovalOpen}
          onDraftFieldChange={(key, value) => {
            setDraftFields((current) => ({
              ...current,
              [key]: value
            }));
          }}
          onReject={() => {
            startTransition(() => {
              void handleReject();
            });
          }}
          onSaveDraft={() => {
            startTransition(() => {
              void handleSaveDraft();
            });
          }}
          run={run}
        />

        {run ? (
          <div className="approval-footer-note">
            리비전 #{run.action_proposal?.proposal_revision ?? 0} · 마지막 수정{" "}
            {formatDate(run.proposal_updated_at ?? run.answered_at)} ·{" "}
            {run.llm_model ?? "규칙 기반 엔진"}
          </div>
        ) : null}
      </div>
    </div>
  );
}
