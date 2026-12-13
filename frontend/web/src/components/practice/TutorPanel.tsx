import {
  AlertTriangle,
  Bot,
  ChevronDown,
  ChevronUp,
  Clock,
  Info,
  Loader2,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { useQuery } from "@tanstack/react-query";
import { createTutorApi, TutorApiError } from "@/api/tutor";
import { useAuth } from "@/auth/context";
import { CitationList } from "@/components/shared/CitationList";
import { ErrorBanner } from "@/components/shared/EmptyAndError";
import { MarkdownContent } from "@/components/shared/MarkdownContent";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import type { ProblemDetail } from "@/types/practice";
import type { WorkspaceHandle } from "@/types/practiceWorkspace";
import type {
  TutorAssistResponse,
  TutorDiagnosticSeverity,
  TutorHintLevel,
  TutorMode,
  TutorModeDescriptor,
  TutorServerProvenance,
} from "@/types/tutor";

const PROVENANCE_LABELS: Record<TutorServerProvenance, { label: string; variant: "default" | "info" | "success" }> = {
  ai_inferred: { label: "AI suy luận", variant: "default" },
  problem_statement: { label: "Từ đề bài", variant: "info" },
  rag_grounded: { label: "Có căn cứ RAG", variant: "success" },
  judge_confirmed: { label: "Xác nhận từ Judge", variant: "success" },
};

const SEVERITY_BADGES: Record<TutorDiagnosticSeverity, { label: string; variant: "danger" | "warning" | "info" }> = {
  high: { label: "Cao", variant: "danger" },
  medium: { label: "Trung bình", variant: "warning" },
  low: { label: "Thấp", variant: "info" },
};

const HINT_LEVEL_OPTIONS: ReadonlyArray<{ level: TutorHintLevel; label: string; description: string }> = [
  { level: 1, label: "Cấp 1 — Hướng tiếp cận", description: "Định hướng ý tưởng tổng quát, chưa nêu cấu trúc chi tiết." },
  { level: 2, label: "Cấp 2 — Cấu trúc & bất biến", description: "Gợi ý cấu trúc dữ liệu, bất biến và trường hợp biên." },
  { level: 3, label: "Cấp 3 — Khung mã giả từng phần", description: "Khung từng bước không cung cấp lời giải hoàn chỉnh." },
];

const UTF8_ENCODER = new TextEncoder();

function byteLengthUtf8(value: string): number {
  return UTF8_ENCODER.encode(value).byteLength;
}

export function TutorPanel({
  accountId,
  problem,
  workspaceRef,
  defaultOpen = false,
}: {
  accountId: string;
  problem: ProblemDetail;
  workspaceRef: RefObject<WorkspaceHandle | null>;
  defaultOpen?: boolean;
}) {
  const { auth } = useAuth();
  const tutorApi = useMemo(() => createTutorApi(auth), [auth]);

  const [open, setOpen] = useState(defaultOpen);
  const [selectedMode, setSelectedMode] = useState<TutorMode>("explain_code");
  const [hintLevel, setHintLevel] = useState<TutorHintLevel>(1);
  const [question, setQuestion] = useState("");
  const [includeRag, setIncludeRag] = useState(true);

  const [loading, setLoading] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<TutorApiError | null>(null);
  const [response, setResponse] = useState<TutorAssistResponse | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef(0);

  // Strict account, problem, and version isolation: abort in-flight request & clear state on scope change.
  const scopeKey = `${accountId}:${problem.id}:${problem.version_id}`;
  useEffect(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    requestSeqRef.current += 1;
    setLoading(false);
    setValidationError(null);
    setRequestError(null);
    setResponse(null);
    setQuestion("");
    setHintLevel(1);
  }, [scopeKey]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const modesQuery = useQuery({
    queryKey: ["practice", "tutor", "modes", accountId],
    queryFn: ({ signal }) => tutorApi.listModes(signal),
    enabled: open,
    staleTime: 60_000,
  });

  const modesData = modesQuery.data;
  const activeDescriptor: TutorModeDescriptor | undefined = useMemo(() => {
    if (!modesData) return undefined;
    return modesData.modes.find((item) => item.mode === selectedMode) ?? modesData.modes[0];
  }, [modesData, selectedMode]);

  const maxQuestionChars = modesData?.limits.max_user_question_chars ?? 1000;
  const maxSourceCodeBytes = modesData?.limits.max_source_code_bytes ?? 32_768;
  const ragActive = modesData?.rag_integration_status === "active";
  const judgeActive = modesData?.judge_integration_status === "active";

  const handleSelectMode = (descriptor: TutorModeDescriptor) => {
    if (!descriptor.enabled) return;
    setSelectedMode(descriptor.mode);
    setValidationError(null);
    setRequestError(null);
  };

  const handleCancel = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
  };

  const handleSubmit = async () => {
    setValidationError(null);
    setRequestError(null);

    if (!activeDescriptor || !activeDescriptor.enabled) {
      setValidationError("Chế độ AI Code Tutor đã chọn hiện chưa khả dụng.");
      return;
    }

    const ctx = workspaceRef.current?.getTutorContext() ?? null;
    if (!ctx) {
      setValidationError("Không thể đọc ngữ cảnh trình soạn thảo hiện tại. Vui lòng kiểm tra trạng thái đăng nhập.");
      return;
    }

    if (ctx.problemId !== problem.id || ctx.problemVersionId !== problem.version_id) {
      setValidationError("Ngữ cảnh bài tập đang thay đổi. Vui lòng thử lại sau giây lát.");
      return;
    }

    const trimmedQuestion = question.trim();
    if (activeDescriptor.requires_source_code && !ctx.sourceCode.trim()) {
      setValidationError(`Chế độ "${activeDescriptor.label_vi}" yêu cầu mã nguồn trong trình soạn thảo.`);
      return;
    }
    if (activeDescriptor.requires_user_question && !trimmedQuestion) {
      setValidationError(`Chế độ "${activeDescriptor.label_vi}" yêu cầu nhập câu hỏi cụ thể.`);
      return;
    }
    if (trimmedQuestion.length > maxQuestionChars) {
      setValidationError(`Câu hỏi vượt quá giới hạn ${maxQuestionChars} ký tự.`);
      return;
    }
    if (byteLengthUtf8(ctx.sourceCode) > maxSourceCodeBytes) {
      setValidationError(
        `Mã nguồn vượt quá giới hạn ${Math.floor(maxSourceCodeBytes / 1024)} KiB UTF-8 cho phép.`,
      );
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const seq = ++requestSeqRef.current;
    setLoading(true);

    try {
      const shouldUseRag =
        ragActive &&
        (activeDescriptor.mode === "dsa_knowledge" || (activeDescriptor.uses_rag_knowledge && includeRag));
      const verifiedExecId =
        judgeActive &&
        ctx.executionResult &&
        (ctx.executionResult.status === "completed" || ctx.executionResult.status === "failed")
          ? ctx.executionResult.id
          : null;

      const result = await tutorApi.assist(
        {
          problem_id: ctx.problemId,
          problem_version_id: ctx.problemVersionId,
          language: ctx.language,
          source_code: ctx.sourceCode,
          mode: activeDescriptor.mode,
          hint_level: activeDescriptor.supports_hint_level ? hintLevel : 1,
          user_question: trimmedQuestion || null,
          submission_id: verifiedExecId,
          include_rag_knowledge: shouldUseRag,
        },
        controller.signal,
      );

      if (seq !== requestSeqRef.current) return;
      setResponse(result);
    } catch (error) {
      if (seq !== requestSeqRef.current) return;
      if (error instanceof TutorApiError) {
        if (error.code === "aborted") {
          setValidationError("Đã hủy chờ phản hồi trên giao diện. Yêu cầu không làm thay đổi mã nguồn của bạn.");
        } else {
          setRequestError(error);
        }
      } else {
        setRequestError(new TutorApiError(0, "network_error"));
      }
    } finally {
      if (seq === requestSeqRef.current) {
        setLoading(false);
        abortRef.current = null;
      }
    }
  };

  return (
    <Card className="overflow-hidden p-0" data-testid="tutor-panel">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface-muted)]/60 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--primary)]/10 text-[var(--primary)]">
            <Bot className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-[var(--text)]">AI Code Tutor</h2>
              <Badge variant="info">Phân tích tĩnh</Badge>
              {ragActive && <Badge variant="success">Hybrid RAG</Badge>}
            </div>
            <p className="text-xs text-[var(--text-muted)]">
              Hỗ trợ giải thích, gỡ lỗi tĩnh, gợi ý từng bước và kiến thức DSA từ ngữ cảnh trình soạn thảo hiện tại.
            </p>
          </div>
        </div>

        <Button
          type="button"
          variant={open ? "secondary" : "primary"}
          size="sm"
          onClick={() => setOpen((current) => !current)}
          aria-expanded={open}
          data-testid="tutor-toggle-button"
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{open ? "Thu gọn AI Code Tutor" : "Mở AI Code Tutor"}</span>
          {open ? (
            <ChevronUp className="h-4 w-4" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-4 w-4" aria-hidden="true" />
          )}
        </Button>
      </div>

      {open && (
        <div className="space-y-4 p-4">
          {/* Judge status banner */}
          {!judgeActive ? (
            <div
              className="flex items-start gap-2.5 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2.5 text-xs text-[var(--text)]"
              role="note"
              data-testid="tutor-judge-unavailable-notice"
            >
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" aria-hidden="true" />
              <p className="leading-relaxed">
                <strong>Chưa tích hợp hệ thống chấm bài Judge (chế độ phân tích tĩnh):</strong> AI Code Tutor phân tích
                trực tiếp từ đề bài công khai, mã nguồn trong trình soạn thảo hiện tại và kho tri thức DSA (không giả
                lập kết quả chạy hay verdict).
              </p>
            </div>
          ) : (
            <div
              className="flex items-start gap-2.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2.5 text-xs text-[var(--text)]"
              role="note"
              data-testid="tutor-judge-active-notice"
            >
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
              <p className="leading-relaxed">
                <strong>Đã tích hợp Judge (State 6.5 / 6.6.2B):</strong> Khi mã nguồn hiện tại khớp với lần Chạy thử
                hoặc Nộp bài gần nhất đã hoàn tất, AI Code Tutor tự động đính kèm <code>submission_id</code> đã xác
                thực phía máy chủ (chỉ dữ liệu công khai, tuyệt đối không lộ hidden testcases).
              </p>
            </div>
          )}

          {modesQuery.isLoading && (
            <div className="flex items-center gap-2 text-sm text-[var(--text-muted)]" role="status">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Đang tải danh sách chế độ AI Code Tutor...</span>
            </div>
          )}

          {modesQuery.isError && (
            <ErrorBanner
              title="Không thể tải cấu hình AI Code Tutor"
              message={
                modesQuery.error instanceof Error
                  ? modesQuery.error.message
                  : "Dịch vụ AI Code Tutor hiện tạm thời không khả dụng."
              }
              onRetry={() => void modesQuery.refetch()}
            />
          )}

          {modesData && (
            <>
              {/* 9 Tutor Modes Selector */}
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                    Chọn chế độ hỗ trợ ({modesData.modes.filter((m) => m.enabled).length}/{modesData.modes.length} khả
                    dụng)
                  </span>
                  <span className="text-xs text-[var(--text-muted)]">
                    Không tự động sửa mã nguồn hoặc bản nháp của bạn
                  </span>
                </div>

                <div
                  className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3"
                  role="radiogroup"
                  aria-label="Chế độ AI Code Tutor"
                >
                  {modesData.modes.map((descriptor) => {
                    const selected = activeDescriptor?.mode === descriptor.mode;
                    return (
                      <button
                        key={descriptor.mode}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        disabled={!descriptor.enabled || loading}
                        onClick={() => handleSelectMode(descriptor)}
                        data-testid={`tutor-mode-${descriptor.mode}`}
                        className={[
                          "rounded-lg border p-2.5 text-left transition-colors",
                          descriptor.enabled
                            ? "cursor-pointer hover:border-[var(--primary)]"
                            : "cursor-not-allowed opacity-60",
                          selected
                            ? "border-[var(--primary)] bg-[var(--primary)]/10 ring-1 ring-[var(--primary)]"
                            : "border-[var(--border)] bg-[var(--surface)]",
                        ].join(" ")}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-[var(--text)]">{descriptor.label_vi}</span>
                          {!descriptor.enabled && <Badge variant="warning">Chưa bật</Badge>}
                          {descriptor.enabled && descriptor.uses_rag_knowledge && (
                            <Badge variant="success">RAG</Badge>
                          )}
                        </div>
                        <p className="mt-1 line-clamp-2 text-[11px] leading-snug text-[var(--text-muted)]">
                          {descriptor.description_vi}
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Progressive Hints Level Selector + Anti-spoiler Notice */}
              {activeDescriptor?.supports_hint_level && (
                <div
                  className="space-y-2 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/50 p-3"
                  data-testid="tutor-hint-level-section"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--text)]">
                      <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
                      <span>Cấp độ gợi ý (Chống lộ lời giải hoàn chỉnh)</span>
                    </span>
                    <Badge variant="success">Anti-spoiler</Badge>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-3">
                    {HINT_LEVEL_OPTIONS.map((option) => (
                      <button
                        key={option.level}
                        type="button"
                        disabled={loading}
                        onClick={() => setHintLevel(option.level)}
                        data-testid={`tutor-hint-level-${option.level}`}
                        className={[
                          "cursor-pointer rounded-md border p-2 text-left text-xs transition-colors",
                          hintLevel === option.level
                            ? "border-[var(--primary)] bg-[var(--primary)]/10 font-medium text-[var(--text)]"
                            : "border-[var(--border)] bg-[var(--surface)] text-[var(--text-muted)] hover:border-[var(--primary)]",
                        ].join(" ")}
                      >
                        <div className="font-semibold text-[var(--text)]">{option.label}</div>
                        <div className="mt-0.5 text-[11px] text-[var(--text-muted)]">{option.description}</div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Optional RAG Toggle (only for modes with optional RAG when RAG is active) */}
              {ragActive && activeDescriptor?.uses_rag_knowledge && activeDescriptor.mode !== "dsa_knowledge" && (
                <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[var(--text)]">
                  <input
                    type="checkbox"
                    checked={includeRag}
                    disabled={loading}
                    onChange={(event) => setIncludeRag(event.target.checked)}
                    className="h-4 w-4 rounded border-[var(--border)]"
                    data-testid="tutor-include-rag-checkbox"
                  />
                  <span>Kết hợp truy xuất tri thức DSA từ Hybrid RAG (kèm trích dẫn nguồn)</span>
                </label>
              )}

              {/* Question Input */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <label htmlFor="tutor-question-input" className="text-xs font-medium text-[var(--text)]">
                    Câu hỏi hoặc ghi chú cho AI Code Tutor{" "}
                    {activeDescriptor?.requires_user_question ? (
                      <span className="text-rose-600 dark:text-rose-400">(bắt buộc)</span>
                    ) : (
                      <span className="text-[var(--text-muted)]">(tùy chọn)</span>
                    )}
                  </label>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {question.trim().length}/{maxQuestionChars} ký tự
                  </span>
                </div>
                <textarea
                  id="tutor-question-input"
                  rows={3}
                  value={question}
                  disabled={loading}
                  maxLength={maxQuestionChars + 50}
                  onChange={(event) => {
                    setQuestion(event.target.value);
                    if (validationError) setValidationError(null);
                  }}
                  placeholder={
                    activeDescriptor?.requires_user_question
                      ? "Nhập câu hỏi cụ thể về bài tập hoặc khái niệm DSA..."
                      : "Ví dụ: Đoạn vòng lặp của mình có bị vượt giới hạn thời gian không?"
                  }
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm text-[var(--text)] placeholder:text-[var(--text-muted)] focus:border-[var(--primary)] focus:outline-none"
                  data-testid="tutor-question-input"
                />
              </div>

              {/* Action Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="text-xs text-[var(--text-muted)]">
                  Ngữ cảnh gửi đi: đề bài công khai + mã nguồn hiện tại trên trình soạn thảo (không gửi verdict).
                </span>
                <div className="flex items-center gap-2">
                  {loading && (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={handleCancel}
                      data-testid="tutor-cancel-button"
                    >
                      <Square className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Hủy chờ</span>
                    </Button>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    disabled={loading || !activeDescriptor?.enabled}
                    onClick={() => void handleSubmit()}
                    data-testid="tutor-submit-button"
                  >
                    {loading ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                        <span>Đang phân tích...</span>
                      </>
                    ) : (
                      <>
                        <Send className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Gửi yêu cầu AI Tutor</span>
                      </>
                    )}
                  </Button>
                </div>
              </div>

              {/* Validation Error */}
              {validationError && (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-[var(--text)]"
                  data-testid="tutor-validation-error"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" aria-hidden="true" />
                  <span>{validationError}</span>
                </div>
              )}

              {/* API / Rate-limit / Timeout Error */}
              {requestError && (
                <div data-testid="tutor-api-error">
                  <ErrorBanner
                    title={
                      requestError.code === "rate_limited"
                        ? "Đã chạm giới hạn tần suất AI Code Tutor"
                        : "Không thể hoàn tất yêu cầu AI Code Tutor"
                    }
                    message={
                      requestError.retryAfterSeconds
                        ? `${requestError.message} Vui lòng thử lại sau ${requestError.retryAfterSeconds} giây.`
                        : requestError.message
                    }
                    onRetry={loading ? undefined : () => void handleSubmit()}
                  />
                </div>
              )}

              {/* Structured Response Output */}
              {response && (
                <div
                  className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/30 p-4"
                  data-testid="tutor-response-card"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={response.generation_mode === "abstained" ? "warning" : "info"}>
                        {response.generation_mode === "abstained"
                          ? "Từ chối trả lời (thiếu bằng chứng)"
                          : "Phản hồi AI Code Tutor"}
                      </Badge>
                      {response.judge_context_status === "attached_verified" ? (
                        <Badge variant="success" data-testid="tutor-judge-verified-badge">
                          Judge đã xác thực{response.judge_verdict ? `: ${response.judge_verdict}` : ""}
                        </Badge>
                      ) : (
                        <Badge variant="default">Chưa có dữ liệu Judge</Badge>
                      )}
                      {response.mode === "progressive_hints" && (
                        <Badge variant="success" data-testid="tutor-antispiler-badge">
                          Chống lộ lời giải · Cấp {response.hint_level}
                        </Badge>
                      )}
                    </div>
                    <span className="font-mono text-[11px] text-[var(--text-muted)]">
                      ID: {response.request_id}
                    </span>
                  </div>

                  {/* Summary */}
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                      Tóm tắt
                    </h3>
                    <p className="mt-1 text-sm leading-relaxed text-[var(--text)]" data-testid="tutor-summary">
                      {response.summary}
                    </p>
                  </div>

                  {/* Sections with Provenance */}
                  <div className="space-y-3">
                    {response.sections.map((section, idx) => {
                      const prov = PROVENANCE_LABELS[section.source_basis] ?? PROVENANCE_LABELS.ai_inferred;
                      return (
                        <section
                          key={`${section.title}-${idx}`}
                          className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3"
                        >
                          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                            <h4 className="text-sm font-semibold text-[var(--text)]">{section.title}</h4>
                            <Badge variant={prov.variant}>{prov.label}</Badge>
                          </div>
                          <MarkdownContent content={section.content_md} />
                        </section>
                      );
                    })}
                  </div>

                  {/* Diagnostics */}
                  {response.diagnostics.length > 0 && (
                    <div className="space-y-2">
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                        Phát hiện phân tích tĩnh ({response.diagnostics.length})
                      </h3>
                      <div className="space-y-2">
                        {response.diagnostics.map((diag, idx) => {
                          const sev = SEVERITY_BADGES[diag.severity] ?? SEVERITY_BADGES.medium;
                          return (
                            <div
                              key={`${diag.category}-${idx}`}
                              className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-xs"
                            >
                              <div className="flex flex-wrap items-center gap-2">
                                <Badge variant={sev.variant}>Mức độ: {sev.label}</Badge>
                                <Badge variant="default">{diag.category}</Badge>
                                {diag.line_range && (
                                  <span className="font-mono text-[11px] text-[var(--text-muted)]">
                                    Dòng {diag.line_range[0]}–{diag.line_range[1]}
                                  </span>
                                )}
                                <span className="ml-auto text-[11px] text-[var(--text-muted)]">AI suy luận</span>
                              </div>
                              <p className="mt-1.5 font-medium text-[var(--text)]">{diag.message}</p>
                              <p className="mt-1 text-[var(--text-muted)]">Gợi ý: {diag.suggestion}</p>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Complexity Estimate */}
                  {response.complexity && (
                    <div
                      className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-xs"
                      data-testid="tutor-complexity-card"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <Clock className="h-3.5 w-3.5 text-[var(--primary)]" aria-hidden="true" />
                        <span className="font-semibold text-[var(--text)]">Ước lượng độ phức tạp</span>
                        <Badge variant="default">Độ tin cậy: {response.complexity.confidence}</Badge>
                        {response.complexity.meets_problem_limits !== null && (
                          <Badge variant={response.complexity.meets_problem_limits ? "success" : "warning"}>
                            {response.complexity.meets_problem_limits
                              ? "Phù hợp giới hạn đề bài"
                              : "Có nguy cơ vượt giới hạn"}
                          </Badge>
                        )}
                      </div>
                      <div className="mt-2 grid gap-2 sm:grid-cols-2">
                        <div>
                          <span className="text-[var(--text-muted)]">Thời gian: </span>
                          <code className="font-mono font-semibold text-[var(--text)]">
                            {response.complexity.time_complexity}
                          </code>
                        </div>
                        <div>
                          <span className="text-[var(--text-muted)]">Bộ nhớ phụ: </span>
                          <code className="font-mono font-semibold text-[var(--text)]">
                            {response.complexity.space_complexity}
                          </code>
                        </div>
                      </div>
                      <p className="mt-1.5 text-[var(--text-muted)]">{response.complexity.reasoning}</p>
                    </div>
                  )}

                  {/* Next Steps */}
                  {response.next_steps.length > 0 && (
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                        Bước tiếp theo gợi ý
                      </h3>
                      <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-[var(--text)]">
                        {response.next_steps.map((step, idx) => (
                          <li key={idx}>{step}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Citations */}
                  {response.citations.length > 0 && (
                    <CitationList
                      citations={response.citations}
                      title="Nguồn trích dẫn tri thức DSA"
                      defaultOpen={true}
                    />
                  )}

                  {/* Server-controlled Disclaimer */}
                  <p
                    className="border-t border-[var(--border)] pt-2.5 text-[11px] leading-relaxed text-[var(--text-muted)]"
                    data-testid="tutor-disclaimer"
                  >
                    {response.disclaimer}
                  </p>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </Card>
  );
}
