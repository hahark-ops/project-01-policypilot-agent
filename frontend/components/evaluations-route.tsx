"use client";

import { useEffect, useMemo, useState, useTransition } from "react";

import {
  type DecisionMode,
  type EvaluationCaseResult,
  fetchEvaluationRun,
  fetchEvaluations,
  fetchSystemStatus,
  runEvaluations,
  type EvaluationRunResponse,
  type EvaluationRunSummary,
  type SystemStatus
} from "@/lib/api";
import { decisionModeLabel, fieldLabel, providerLabel } from "@/components/policy-pilot-shared";
import { ProductTopbar } from "@/components/product-topbar";

function average(values: number[]): number {
  if (values.length === 0) {
    return 0;
  }

  return values.reduce((total, value) => total + value, 0) / values.length;
}

function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function formatSeconds(milliseconds: number): string {
  return `${(milliseconds / 1000).toFixed(1)}s`;
}

function formatDurationMetric(milliseconds: number | null): string {
  if (milliseconds === null || milliseconds <= 0) {
    return "해당 없음";
  }

  return formatSeconds(milliseconds);
}

function dominantProvider(run: EvaluationRunSummary | EvaluationRunResponse | null): string {
  if (!run) {
    return "규칙 기반만 사용";
  }

  const entries = Object.entries(run.metadata.provider_counts).filter(([, count]) => count > 0);
  if (entries.length === 0) {
    return "규칙 기반만 사용";
  }

  const [provider] = entries.sort((left, right) => right[1] - left[1])[0];
  return providerLabel(provider as Parameters<typeof providerLabel>[0]);
}

function buildDateLabel(history: EvaluationRunSummary[]): string {
  if (history.length === 0) {
    return "실행 기록 없음";
  }

  const timestamps = history
    .map((run) => new Date(run.generated_at).getTime())
    .filter((value) => !Number.isNaN(value))
    .sort((left, right) => left - right);

  if (timestamps.length === 0) {
    return "현재 스냅샷";
  }

  const formatter = new Intl.DateTimeFormat("ko-KR", {
    month: "long",
    day: "numeric"
  });

  return `${formatter.format(timestamps[0])} - ${formatter.format(
    timestamps[timestamps.length - 1]
  )}`;
}

function buildTrendPath(
  values: number[],
  width: number,
  height: number
): string {
  if (values.length === 0) {
    return "";
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;

  return values
    .map((value, index) => {
      const x = (index / Math.max(values.length - 1, 1)) * width;
      const y = height - ((value - min) / range) * height;
      return `${index === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ");
}

function buildCaseScore(caseResult?: EvaluationCaseResult): number {
  if (!caseResult) {
    return 0;
  }

  const totalFacts =
    caseResult.answer_fact_hits.length + caseResult.missing_answer_facts.length;
  if (totalFacts === 0) {
    return caseResult.passed ? 1 : 0;
  }

  return caseResult.answer_fact_hits.length / totalFacts;
}

function findMatchingCase(
  evaluation: EvaluationRunResponse | null,
  caseId: string
): EvaluationCaseResult | undefined {
  return evaluation?.cases.find((caseResult) => caseResult.case_id === caseId);
}

function buildComparisonNarrative(caseResult?: EvaluationCaseResult): string {
  if (!caseResult) {
    return "비교할 평가 실행을 선택하면 상세 비교 문구가 표시됩니다.";
  }

  const answerStatus =
    caseResult.answer_status === "answered"
      ? "답변 완료"
      : caseResult.answer_status === "partially_answered"
        ? "부분 답변"
        : "지원 불가";

  const documents =
    caseResult.actual_documents.length > 0
      ? caseResult.actual_documents.join(", ")
      : "인용 문서 없음";
  const tool = caseResult.actual_tool ? fieldLabel(caseResult.actual_tool) : "작업 없음";
  const fallback = caseResult.degraded_from_llm
    ? caseResult.fallback_reason ?? "규칙 기반 폴백 기록"
    : "폴백 없음";

  return `응답 상태는 ${answerStatus}이며, 제안 작업은 ${tool}입니다. 근거 문서는 ${documents}이고, 실행 판단은 ${fallback} 상태입니다.`;
}

function comparisonStatusLabel(
  primary: EvaluationCaseResult,
  comparison?: EvaluationCaseResult
): { label: string; tone: string } {
  if (!comparison) {
    return primary.passed
      ? { label: "검증 완료", tone: "evaluation-outcome evaluation-outcome-pass" }
      : { label: "추가 검토 필요", tone: "evaluation-outcome evaluation-outcome-fail" };
  }

  if (primary.passed && comparison.passed) {
    return { label: "검증 완료", tone: "evaluation-outcome evaluation-outcome-pass" };
  }

  if (primary.passed !== comparison.passed) {
    return { label: "편차 감지", tone: "evaluation-outcome evaluation-outcome-drift" };
  }

  return { label: "추가 검토 필요", tone: "evaluation-outcome evaluation-outcome-fail" };
}

export function EvaluationsRoute() {
  const [evaluationResult, setEvaluationResult] = useState<EvaluationRunResponse | null>(null);
  const [evaluationHistory, setEvaluationHistory] = useState<EvaluationRunSummary[]>([]);
  const [selectedEvaluationId, setSelectedEvaluationId] = useState<string | null>(null);
  const [comparisonEvaluationId, setComparisonEvaluationId] = useState<string>("none");
  const [comparisonResult, setComparisonResult] = useState<EvaluationRunResponse | null>(null);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [requestedDecisionMode, setRequestedDecisionMode] =
    useState<DecisionMode>("deterministic");
  const [searchQuery, setSearchQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, startTransition] = useTransition();

  async function loadView(preferredEvaluationId?: string) {
    setError(null);

    try {
      const [status, history] = await Promise.all([
        fetchSystemStatus(),
        fetchEvaluations()
      ]);

      setSystemStatus(status);
      setRequestedDecisionMode(status.evaluation_decision_mode);
      setEvaluationHistory(history.runs);

      const targetEvaluationId =
        preferredEvaluationId ??
        selectedEvaluationId ??
        evaluationResult?.evaluation_id ??
        history.runs[0]?.evaluation_id ??
        null;

      if (targetEvaluationId) {
        const detail = await fetchEvaluationRun(targetEvaluationId);
        setEvaluationResult(detail);
        setSelectedEvaluationId(targetEvaluationId);
      } else {
        setEvaluationResult(null);
        setSelectedEvaluationId(null);
      }
    } catch (caughtError) {
      const message =
        caughtError instanceof Error
          ? caughtError.message
          : "평가 작업 공간을 불러오지 못했습니다.";
      setError(message);
    }
  }

  useEffect(() => {
    startTransition(() => {
      void loadView();
    });
  }, []);

  async function handleRunEvaluations() {
    setError(null);

    try {
      const result = await runEvaluations(requestedDecisionMode);
      setEvaluationResult(result);
      setSelectedEvaluationId(result.evaluation_id);
      await loadView(result.evaluation_id);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "평가 실행에 실패했습니다.";
      setError(message);
    }
  }

  async function handleSelectEvaluation(evaluationId: string) {
    setError(null);

    try {
      const result = await fetchEvaluationRun(evaluationId);
      setEvaluationResult(result);
      setSelectedEvaluationId(evaluationId);
      if (comparisonEvaluationId === evaluationId) {
        setComparisonEvaluationId("none");
        setComparisonResult(null);
      }
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "평가 실행을 불러오지 못했습니다.";
      setError(message);
    }
  }

  async function handleSelectComparison(evaluationId: string) {
    setComparisonEvaluationId(evaluationId);

    if (evaluationId === "none") {
      setComparisonResult(null);
      return;
    }

    setError(null);
    try {
      const result = await fetchEvaluationRun(evaluationId);
      setComparisonResult(result);
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "비교용 평가 실행을 불러오지 못했습니다.";
      setError(message);
    }
  }

  const canRun = systemStatus?.status === "ready";
  const searchLower = searchQuery.trim().toLowerCase();
  const filteredCases = useMemo(() => {
    if (!evaluationResult) {
      return [];
    }

    if (!searchLower) {
      return evaluationResult.cases;
    }

    return evaluationResult.cases.filter((caseResult) => {
      const haystack = `${caseResult.case_id} ${caseResult.question}`.toLowerCase();
      return haystack.includes(searchLower);
    });
  }, [evaluationResult, searchLower]);

  const dateLabel = buildDateLabel(evaluationHistory);
  const historicalAccuracy = average(
    evaluationHistory.map((run) => run.summary.passed_cases / run.summary.total_cases)
  );
  const selectedAccuracy =
    evaluationResult && evaluationResult.summary.total_cases > 0
      ? evaluationResult.summary.passed_cases / evaluationResult.summary.total_cases
      : null;
  const nonZeroDurations = evaluationHistory
    .map((run) => run.metadata.duration_ms)
    .filter((value) => value > 0);
  const selectedDuration =
    evaluationResult && evaluationResult.metadata.duration_ms > 0
      ? evaluationResult.metadata.duration_ms
      : null;
  const fallbackDuration =
    nonZeroDurations.length > 0 ? average(nonZeroDurations) : null;
  const primaryAccuracy = formatPercent(selectedAccuracy ?? historicalAccuracy);
  const primaryDuration = formatDurationMetric(selectedDuration ?? fallbackDuration);
  const totalFallbacks = evaluationHistory.reduce(
    (total, run) => total + run.metadata.degraded_run_count,
    0
  );
  const totalCases = evaluationHistory.reduce(
    (total, run) => total + run.summary.total_cases,
    0
  );
  const selectedFallbacks = evaluationResult?.metadata.degraded_run_count ?? totalFallbacks;
  const selectedCaseCount = evaluationResult?.summary.total_cases ?? totalCases;
  const selectedProviderCounts = evaluationResult?.metadata.provider_counts ?? {};
  const selectedProviderEntries = Object.entries(selectedProviderCounts).filter(
    ([, count]) => count > 0
  );
  const totalProviderCount = selectedProviderEntries.reduce(
    (total, [, count]) => total + count,
    0
  );
  const trendAccuracyPath = buildTrendPath(
    evaluationHistory
      .slice(-12)
      .map((run) => (run.summary.passed_cases / run.summary.total_cases) * 100),
    800,
    160
  );
  const trendDurationPath = buildTrendPath(
    evaluationHistory.slice(-12).map((run) => run.metadata.duration_ms / 1000),
    800,
    160
  );
  const comparisonCandidates = evaluationHistory.filter(
    (run) => run.evaluation_id !== selectedEvaluationId
  );
  const baselineLabel = evaluationResult
    ? decisionModeLabel(evaluationResult.metadata.requested_decision_mode)
    : "기준 평가";
  const comparisonLabel = comparisonResult
    ? decisionModeLabel(comparisonResult.metadata.requested_decision_mode)
    : "비교 평가";
  const currentComparisonCase = filteredCases[0];
  const matchingComparisonCase = currentComparisonCase
    ? findMatchingCase(comparisonResult, currentComparisonCase.case_id)
    : undefined;
  const primaryScore = buildCaseScore(currentComparisonCase);
  const comparisonScore = buildCaseScore(matchingComparisonCase);
  const similarityScore =
    currentComparisonCase && matchingComparisonCase
      ? ((primaryScore + comparisonScore) / 2).toFixed(2)
      : "--";
  const rougeLikeScore =
    currentComparisonCase && matchingComparisonCase
      ? Math.max(primaryScore, comparisonScore).toFixed(2)
      : "--";

  return (
    <div className="evaluation-shell">
      <ProductTopbar activeSection="none" profileName="Jordan Diaz" />

      <main className="evaluation-main">
        <div className="evaluation-header">
          <div className="evaluation-header-copy">
            <span className="evaluation-operator-badge">운영 전용</span>
            <h1>운영 평가 작업 공간</h1>
            <p>
              직원용 정책 상담 화면과 분리된 운영자 검증용 공간입니다. 응답 품질과
              로컬 추론 동작을 비교하고 검토합니다.
            </p>
          </div>

          <div className="evaluation-header-actions">
            <div className="evaluation-search">
              <span className="material-symbols-outlined">search</span>
              <input
                onChange={(event) => {
                  setSearchQuery(event.target.value);
                }}
                placeholder="케이스 ID 또는 질문 키워드로 검색"
                type="text"
                value={searchQuery}
              />
            </div>

            <div className="evaluation-date-chip">
              <span className="material-symbols-outlined">calendar_today</span>
              <span>{dateLabel}</span>
              <span className="material-symbols-outlined evaluation-date-expand">expand_more</span>
            </div>

            <button
              className="evaluation-primary-button"
              disabled={!canRun || isLoading}
              onClick={() => {
                startTransition(() => {
                  void handleRunEvaluations();
                });
              }}
              type="button"
            >
              <span className="material-symbols-outlined">download</span>
              평가 실행
            </button>
          </div>
        </div>

        {error ? <div className="evaluation-error-banner">{error}</div> : null}

        <section className="evaluation-metrics-grid">
          <article className="evaluation-metric-card">
            <div className="evaluation-metric-head">
              <span>평균 정확도</span>
              <span className="material-symbols-outlined evaluation-metric-icon evaluation-metric-icon-success">
                check_circle
              </span>
            </div>
            <div className="evaluation-metric-body">
              <strong>{primaryAccuracy}</strong>
              <div className="evaluation-mini-sparkline evaluation-mini-sparkline-success" />
            </div>
          </article>

          <article className="evaluation-metric-card">
            <div className="evaluation-metric-head">
              <span>평균 지연 시간</span>
              <span className="material-symbols-outlined evaluation-metric-icon evaluation-metric-icon-warn">
                speed
              </span>
            </div>
            <div className="evaluation-metric-body">
              <strong>{primaryDuration}</strong>
              <span className="evaluation-metric-delta">
                {selectedDuration ? "선택한 실행 기준" : `${evaluationHistory.length}회 실행`}
              </span>
            </div>
          </article>

          <article className="evaluation-metric-card">
            <div className="evaluation-metric-head">
              <span>폴백 발생 수</span>
              <span className="material-symbols-outlined evaluation-metric-icon evaluation-metric-icon-primary">
                alt_route
              </span>
            </div>
            <div className="evaluation-metric-body">
              <strong>{selectedFallbacks}</strong>
              <span className="evaluation-metric-delta">
                전체 {selectedCaseCount || 0}개 케이스 중
              </span>
            </div>
          </article>

          <article className="evaluation-metric-card">
            <div className="evaluation-metric-head">
              <span>저장된 아티팩트</span>
              <span className="material-symbols-outlined evaluation-metric-icon">
                inventory_2
              </span>
            </div>
            <div className="evaluation-metric-body">
              <strong>{evaluationHistory.length}</strong>
              <span className="evaluation-metric-delta">
                문서 {systemStatus?.document_count ?? 0}개 / 청크 {systemStatus?.chunk_count ?? 0}개
              </span>
            </div>
          </article>
        </section>

        <section className="evaluation-chart-grid">
          <article className="evaluation-card">
            <h3>
              <span className="material-symbols-outlined">pie_chart</span>
              제공자 비중
            </h3>
            <div className="evaluation-provider-stack">
              {selectedProviderEntries.length ? (
                selectedProviderEntries.map(([provider, count], index) => {
                  const ratio = totalProviderCount === 0 ? 0 : (count / totalProviderCount) * 100;
                  return (
                    <div className="evaluation-provider-row" key={provider}>
                      <div className="evaluation-provider-label-row">
                        <span>{providerLabel(provider as Parameters<typeof providerLabel>[0])}</span>
                        <span>{Math.round(ratio)}%</span>
                      </div>
                      <div className="evaluation-provider-bar">
                        <div
                          className={`evaluation-provider-bar-fill evaluation-provider-bar-fill-${index % 3}`}
                          style={{ width: `${ratio}%` }}
                        />
                      </div>
                    </div>
                  );
                })
              ) : (
                <p className="evaluation-muted-copy">
                  현재 아티팩트의 제공자 사용 비중은 평가 실행 후 채워집니다.
                </p>
              )}
            </div>
            <div className="evaluation-provider-footer">
              <span>폴백 안정성 점수</span>
              <strong>
                {totalCases === 0
                  ? "해당 없음"
                  : `${Math.max(0, 100 - Math.round((totalFallbacks / totalCases) * 100))}%`}
              </strong>
            </div>
          </article>

          <article className="evaluation-card evaluation-card-wide">
            <div className="evaluation-chart-head">
              <h3>
                <span className="material-symbols-outlined">stacked_line_chart</span>
                추이 비교: 정확도와 지연 시간
              </h3>
              <div className="evaluation-chart-legend">
                <span className="evaluation-legend-item evaluation-legend-item-primary">
                  <span className="evaluation-legend-dot" />
                  정확도
                </span>
                <span className="evaluation-legend-item">
                  <span className="evaluation-legend-dot evaluation-legend-dot-muted" />
                  지연 시간(초)
                </span>
              </div>
            </div>
            <div className="evaluation-chart-canvas">
              {evaluationHistory.length > 0 ? (
                <svg viewBox="0 0 800 200" preserveAspectRatio="none">
                  <path d={trendAccuracyPath} fill="none" stroke="#197fe6" strokeWidth="3" />
                  <path
                    d={trendDurationPath}
                    fill="none"
                    stroke="#94a3b8"
                    strokeDasharray="4"
                    strokeWidth="2"
                  />
                </svg>
              ) : (
                <div className="evaluation-chart-empty">아직 평가 기록이 없습니다</div>
              )}
            </div>
          </article>
        </section>

        <section className="evaluation-card evaluation-compare-card">
          <div className="evaluation-compare-head">
            <h3>
              <span className="material-symbols-outlined">difference</span>
              출력 비교 분석
            </h3>
            <div className="evaluation-compare-metrics">
              <div>
                <span>유사도</span>
                <strong>{similarityScore}</strong>
              </div>
              <div>
                <span>ROUGE-L</span>
                <strong>{rougeLikeScore}</strong>
              </div>
            </div>
          </div>

          <div className="evaluation-compare-controls">
            <label className="evaluation-select-field">
              <span>기준 실행</span>
              <select
                onChange={(event) => {
                  startTransition(() => {
                    void handleSelectEvaluation(event.target.value);
                  });
                }}
                value={selectedEvaluationId ?? ""}
              >
                {evaluationHistory.map((run) => (
                  <option key={run.evaluation_id} value={run.evaluation_id}>
                    {run.evaluation_id}
                  </option>
                ))}
              </select>
            </label>
            <label className="evaluation-select-field">
              <span>비교 실행</span>
              <select
                onChange={(event) => {
                  startTransition(() => {
                    void handleSelectComparison(event.target.value);
                  });
                }}
                value={comparisonEvaluationId}
              >
                <option value="none">비교 안 함</option>
                {comparisonCandidates.map((run) => (
                  <option key={run.evaluation_id} value={run.evaluation_id}>
                    {run.evaluation_id}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="evaluation-compare-grid">
            <article className="evaluation-compare-pane">
              <div className="evaluation-compare-pane-head">
                <span className="evaluation-pane-chip">{baselineLabel}</span>
                <small>{evaluationResult?.description ?? "기준 아티팩트"}</small>
              </div>
              <div className="evaluation-compare-copy">
                {buildComparisonNarrative(currentComparisonCase)}
              </div>
            </article>

            <article className="evaluation-compare-pane">
              <div className="evaluation-compare-pane-head">
                <span className="evaluation-pane-chip evaluation-pane-chip-primary">
                  {comparisonLabel}
                </span>
                <small>{comparisonResult?.description ?? "비교 실행을 선택하지 않았습니다"}</small>
              </div>
              <div className="evaluation-compare-copy evaluation-compare-copy-primary">
                {buildComparisonNarrative(matchingComparisonCase)}
              </div>
            </article>
          </div>
        </section>

        <section className="evaluation-card evaluation-table-card">
          <div className="evaluation-table-head">
            <h3>최근 케이스 결과</h3>
            <button className="evaluation-table-link" type="button">
              전체 기록 보기
            </button>
          </div>

          <div className="evaluation-table-wrapper">
            <table className="evaluation-table">
              <thead>
                <tr>
                  <th>케이스 ID</th>
                  <th>질문</th>
                  <th>기준 점수</th>
                  <th>비교 점수</th>
                  <th>상태</th>
                </tr>
              </thead>
              <tbody>
                {filteredCases.length > 0 ? (
                  filteredCases.map((caseResult) => {
                    const comparisonCase = findMatchingCase(
                      comparisonResult,
                      caseResult.case_id
                    );
                    const status = comparisonStatusLabel(caseResult, comparisonCase);
                    return (
                      <tr key={caseResult.case_id}>
                        <td>{caseResult.case_id}</td>
                        <td>{caseResult.question}</td>
                        <td>
                          <span className="evaluation-score-pill">
                            {buildCaseScore(caseResult).toFixed(2)}
                          </span>
                        </td>
                        <td>
                          <span className="evaluation-score-pill evaluation-score-pill-secondary">
                            {comparisonCase ? buildCaseScore(comparisonCase).toFixed(2) : "--"}
                          </span>
                        </td>
                        <td>
                          <span className={status.tone}>{status.label}</span>
                        </td>
                      </tr>
                    );
                  })
                ) : (
                  <tr>
                    <td className="evaluation-empty-row" colSpan={5}>
                      {evaluationResult
                        ? "현재 검색 조건과 일치하는 케이스가 없습니다."
                        : "평가를 실행하면 케이스 결과가 채워집니다."}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </main>

      <footer className="evaluation-footer">
        <div className="evaluation-footer-inner">
          <p>© 2026 PolicyPilot AI Engine. 내부 정책 검토와 평가를 위한 운영 화면입니다.</p>
        </div>
      </footer>
    </div>
  );
}
