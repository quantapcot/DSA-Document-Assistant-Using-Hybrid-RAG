import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  GraduationCap,
  Loader2,
  MessageSquare,
  RotateCcw,
  Square,
  XCircle,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { apiClient, USE_MOCK_API } from "@/api/client";
import { ApiClientError, getGenerationErrorMessage, isAbortError } from "@/api/errors";
import {
  MAX_QUIZ_QUESTIONS,
  MAX_TOPIC_LENGTH,
  MIN_QUIZ_QUESTIONS,
  validateQuizCount,
  validateTopicInput,
} from "@/api/validation";
import { CitationList } from "@/components/shared/CitationList";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { GenerationModeBanner } from "@/components/shared/GenerationModeBanner";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { cn } from "@/lib/utils";
import { useAuth } from "@/auth/context";
import { useSession } from "@/session/SessionContext";
import { useWorkspaceStore } from "@/session/StudyWorkspaceStore";
import type { QuizApiResult, QuizAttemptResponse, QuizMode } from "@/types/api";

function attemptToQuizResult(attempt: QuizAttemptResponse): QuizApiResult {
  return {
    query: attempt.topic,
    answer: attempt.message ?? "",
    citations: [],
    confidence_score: attempt.generated_count > 0 ? 1 : 0,
    is_safe: true,
    generation_mode: attempt.generation_status,
    generation_error: attempt.status === "empty" ? attempt.generation_status : null,
    requested_count: attempt.requested_count,
    generated_count: attempt.generated_count,
    process_time_ms: null,
    questions: attempt.questions.map((q) => ({
      topic: q.topic,
      question: q.question,
      options: q.options,
      correct_index: q.correct_index ?? -1,
      explanation: q.explanation ?? "",
      sources: [],
      evidence: q.evidence ?? [],
    })),
  };
}

export function QuizPage() {
  const navigate = useNavigate();
  const { status: authStatus, auth } = useAuth();
  const { session, status, workspaceMode, sessionEpoch, isEpochCurrent } = useSession();
  const { quizState, setQuizState, resetQuizAttempt, setChatDraft } = useWorkspaceStore();

  const isAccountQuizMode = workspaceMode === "account" && authStatus === "authenticated";
  const [quizMode, setQuizMode] = useState<QuizMode>("exam");
  const [serverAttempt, setServerAttempt] = useState<QuizAttemptResponse | null>(null);
  const [isSubmittingServer, setIsSubmittingServer] = useState(false);

  const [isGenerating, setIsGenerating] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitWarning, setSubmitWarning] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const inFlightRef = useRef(false);

  useEffect(() => {
    setServerAttempt(null);
    return () => {
      abortRef.current?.abort();
      abortRef.current = null;
      inFlightRef.current = false;
      setIsGenerating(false);
    };
  }, [sessionEpoch]);

  // Fetch supported concepts directly from Study Topics for one-click selection
  const supportedTopicsQuery = useQuery({
    queryKey: ["study-topics", session?.workspace_id, "quiz-suggestions"],
    queryFn: ({ signal }) =>
      apiClient.getStudyTopics(session!.token, { include_mentioned_only: false }, signal),
    enabled: Boolean(session?.token && status === "active"),
  });

  const supportedConcepts = (supportedTopicsQuery.data?.topics ?? []).filter(
    (c) => c.evidence_status === "supported",
  );

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    if (!session || status !== "active" || inFlightRef.current || isGenerating) return;

    const topicCheck = validateTopicInput(quizState.topicInput, true);
    if (!topicCheck.valid) {
      setFormError(topicCheck.error || "Vui lòng nhập chủ đề hợp lệ.");
      return;
    }
    const countCheck = validateQuizCount(quizState.requestedCount);
    if (!countCheck.valid) {
      setFormError(countCheck.error || "Số câu hỏi không hợp lệ.");
      return;
    }

    setFormError(null);
    setSubmitWarning(null);
    const capturedEpoch = sessionEpoch;
    const capturedWorkspace = session.workspace_id;
    const controller = new AbortController();
    abortRef.current = controller;
    inFlightRef.current = true;
    setIsGenerating(true);
    setQuizState((prev) => ({
      ...prev,
      error: null,
      quiz: null,
      selectedAnswers: {},
      submittedAnswers: null,
      currentIndex: 0,
    }));

    try {
      if (isAccountQuizMode) {
        const attempt = await auth.requestWithAccess((token) =>
          apiClient.createQuizAttempt(token, topicCheck.value, countCheck.value, quizMode, controller.signal),
        );
        if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;
        setServerAttempt(attempt);
        setQuizState((prev) => ({
          ...prev,
          topicInput: topicCheck.value,
          quiz: attemptToQuizResult(attempt),
          selectedAnswers: {},
          submittedAnswers: null,
          currentIndex: 0,
          error: null,
        }));
      } else {
        setServerAttempt(null);
        const result = await apiClient.createQuiz(
          session.token,
          topicCheck.value,
          countCheck.value,
          controller.signal,
        );
        if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;

        setQuizState((prev) => ({
          ...prev,
          topicInput: topicCheck.value,
          quiz: result,
          selectedAnswers: {},
          submittedAnswers: null,
          currentIndex: 0,
          error: null,
        }));
      }
    } catch (err) {
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;
      const msg = isAbortError(err)
        ? "Đã hủy tạo bài trắc nghiệm."
        : err instanceof ApiClientError
          ? err.message
          : "Không thể tạo bài trắc nghiệm.";
      setQuizState((prev) => ({ ...prev, error: msg }));
    } finally {
      if (isEpochCurrent(capturedEpoch, capturedWorkspace)) {
        inFlightRef.current = false;
        abortRef.current = null;
        setIsGenerating(false);
      }
    }
  };

  const quiz = quizState.quiz;
  const questions = quiz?.questions ?? [];
  const totalAvailable = questions.length;
  const answeredCount = questions.filter((_, idx) => quizState.selectedAnswers[idx] !== undefined).length;
  const isSubmitted = quizState.submittedAnswers !== null;

  const handleSelectOption = (questionIndex: number, optionIndex: number) => {
    if (isSubmitted) return;
    setSubmitWarning(null);
    setQuizState((prev) => ({
      ...prev,
      selectedAnswers: { ...prev.selectedAnswers, [questionIndex]: optionIndex },
    }));
  };

  const handleSubmitQuiz = async () => {
    if (!quiz || totalAvailable === 0) return;
    if (serverAttempt && serverAttempt.attempt_id) {
      setSubmitWarning(null);
      setIsSubmittingServer(true);
      try {
        const payload = questions.map((_, idx) => ({
          question_index: idx,
          selected_index: quizState.selectedAnswers[idx] ?? null,
        }));
        const graded = await auth.requestWithAccess((token) =>
          apiClient.submitQuizAttempt(token, serverAttempt.attempt_id!, payload),
        );
        setServerAttempt(graded);
        const submittedMap: Record<number, number> = {};
        graded.questions.forEach((q) => {
          if (q.selected_index !== null) {
            submittedMap[q.question_index] = q.selected_index;
          }
        });
        setQuizState((prev) => ({
          ...prev,
          quiz: attemptToQuizResult(graded),
          submittedAnswers: submittedMap,
        }));
      } catch (err) {
        setSubmitWarning(
          err instanceof ApiClientError ? err.message : "Không thể nộp bài lên máy chủ. Vui lòng thử lại.",
        );
      } finally {
        setIsSubmittingServer(false);
      }
      return;
    }

    if (answeredCount < totalAvailable) {
      setSubmitWarning(`Bạn mới trả lời ${answeredCount}/${totalAvailable} câu. Hãy chọn đáp án cho tất cả câu hỏi trước khi nộp bài.`);
      return;
    }
    setSubmitWarning(null);
    setQuizState((prev) => ({
      ...prev,
      submittedAnswers: { ...prev.selectedAnswers },
    }));
  };

  // C62: For authenticated server-graded attempts, Backend is the sole source of truth for score.
  const actualScore =
    serverAttempt && serverAttempt.status === "submitted"
      ? serverAttempt.correct_count
      : quiz && quizState.submittedAnswers
        ? questions.reduce(
            (sum, q, idx) => sum + (quizState.submittedAnswers![idx] === q.correct_index ? 1 : 0),
            0,
          )
        : 0;

  const currentQuestion = questions[quizState.currentIndex];

  const isPartial =
    quiz !== null &&
    totalAvailable > 0 &&
    quiz.requested_count > 0 &&
    totalAvailable < quiz.requested_count;

  const weakTopics =
    quiz && quizState.submittedAnswers
      ? Array.from(
          new Set(
            questions
              .filter((q, idx) => quizState.submittedAnswers![idx] !== q.correct_index)
              .map((q) => q.topic),
          ),
        )
      : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Luyện tập Trắc nghiệm DSA</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Tạo từ 1 đến 5 câu hỏi trắc nghiệm theo chủ đề dựa trên tài liệu trong phiên học.
          </p>
        </div>
        {quiz && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setServerAttempt(null);
              resetQuizAttempt();
            }}
            disabled={isGenerating}
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Tạo bài trắc nghiệm khác</span>
          </Button>
        )}
      </div>

      {/* Quiz Setup Card */}
      {!quiz && (
        <Card>
          <CardHeader>
            <CardTitle>Thiết lập bài kiểm tra</CardTitle>
            <CardDescription>
              Nhập một chủ đề hoặc nhóm kiến thức liên quan (ví dụ: AVL, Tree & BST, Dijkstra). Không gộp nhiều chủ đề rời rạc trong cùng một bài.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {supportedConcepts.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                  Chọn nhanh chủ đề đủ bằng chứng từ Study Topics
                </p>
                <div className="flex flex-wrap gap-2">
                  {supportedConcepts.map((concept) => {
                    const selected =
                      quizState.topicInput.trim().toLowerCase() === concept.name.toLowerCase();
                    return (
                      <button
                        key={concept.canonical_id}
                        type="button"
                        onClick={() => {
                          setFormError(null);
                          setQuizState((prev) => ({ ...prev, topicInput: concept.name }));
                        }}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors cursor-pointer",
                          selected
                            ? "border-[var(--primary)] bg-[var(--accent-soft)] text-[var(--accent-text)]"
                            : "border-[var(--border)] bg-[var(--surface-muted)]/60 hover:border-[var(--primary)]",
                        )}
                      >
                        <CheckCircle2 className="h-3 w-3 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
                        <span>{concept.name}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <form onSubmit={handleGenerate} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-[1fr_180px]">
                <div>
                  <label htmlFor="quiz-topic-input" className="mb-1.5 block text-sm font-medium">
                    Chủ đề DSA
                  </label>
                  <Input
                    id="quiz-topic-input"
                    value={quizState.topicInput}
                    maxLength={MAX_TOPIC_LENGTH}
                    disabled={!session || isGenerating}
                    onChange={(e) => {
                      setQuizState((prev) => ({ ...prev, topicInput: e.target.value }));
                      if (formError) setFormError(null);
                    }}
                    placeholder="Ví dụ: AVL hoặc Dijkstra"
                  />
                  <p className="mt-1 text-xs text-[var(--text-muted)]">
                    {quizState.topicInput.trim().length}/{MAX_TOPIC_LENGTH} ký tự
                  </p>
                </div>

                <div>
                  <label htmlFor="quiz-count-select" className="mb-1.5 block text-sm font-medium">
                    Số câu hỏi
                  </label>
                  <select
                    id="quiz-count-select"
                    value={quizState.requestedCount}
                    disabled={!session || isGenerating}
                    onChange={(e) =>
                      setQuizState((prev) => ({ ...prev, requestedCount: Number(e.target.value) }))
                    }
                    className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] px-3 text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none"
                  >
                    {Array.from({ length: MAX_QUIZ_QUESTIONS - MIN_QUIZ_QUESTIONS + 1 }, (_, i) => i + 1).map(
                      (num) => (
                        <option key={num} value={num}>
                          {num} câu hỏi
                        </option>
                      ),
                    )}
                  </select>
                </div>
              </div>

              {isAccountQuizMode && (
                <div className="flex flex-wrap items-center gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/50 px-3.5 py-2.5 text-xs">
                  <span className="font-semibold">Chế độ làm bài (Tài khoản):</span>
                  <label className="inline-flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      name="quiz-mode"
                      value="exam"
                      checked={quizMode === "exam"}
                      onChange={() => setQuizMode("exam")}
                    />
                    <span>Kiểm tra (Ẩn đáp án, máy chủ chấm điểm)</span>
                  </label>
                  <label className="inline-flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      name="quiz-mode"
                      value="practice"
                      checked={quizMode === "practice"}
                      onChange={() => setQuizMode("practice")}
                    />
                    <span>Luyện tập (Xem đáp án ngay — không tính kiểm tra độc lập)</span>
                  </label>
                </div>
              )}

              {formError && (
                <p role="alert" className="text-xs text-[var(--danger-text)]">
                  {formError}
                </p>
              )}

              {USE_MOCK_API && (
                <div className="rounded-lg border border-blue-200 bg-[var(--accent-soft)] px-3.5 py-2.5 text-xs text-[var(--accent-text)] dark:border-blue-900">
                  <strong>Mẹo thử Mock Mode:</strong> Chọn <code>AVL</code> (5/5 câu), <code>Dijkstra</code> với 5 câu (trả về partial <code>3/5</code>), <code>Segment Tree</code> (empty 0 câu), <code>quota</code> (lỗi <code>unavailable</code>), hoặc <code>Tree, Graph, Sorting</code> (HTTP 422).
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2">
                <Button type="submit" disabled={!session || isGenerating} loading={isGenerating}>
                  <GraduationCap className="h-4 w-4" aria-hidden="true" />
                  <span>{isGenerating ? "Đang tạo & kiểm chứng câu hỏi…" : "Tạo bài trắc nghiệm"}</span>
                </Button>
                {isGenerating && (
                  <Button type="button" variant="outline" onClick={() => abortRef.current?.abort()}>
                    <Square className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Hủy</span>
                  </Button>
                )}
              </div>
            </form>

            {isGenerating && (
              <div
                role="status"
                className="flex items-start gap-2.5 rounded-xl border border-blue-200 bg-[var(--accent-soft)]/70 p-4 text-xs text-[var(--accent-text)] dark:border-blue-900"
              >
                <Loader2 className="mt-0.5 h-4 w-4 animate-spin shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-semibold">Đang tạo câu hỏi từ tài liệu…</p>
                  <p className="mt-0.5 opacity-90">
                    Quá trình đối chiếu nguồn và đáp án có thể mất vài giây.
                  </p>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {quizState.error && <ErrorBanner title="Không thể tạo bài trắc nghiệm" message={quizState.error} />}

      {/* Empty Quiz Result */}
      {quiz && totalAvailable === 0 && (
        <Card>
          <CardContent className="space-y-4 p-6">
            <GenerationModeBanner
              mode={quiz.generation_mode}
              errorCode={quiz.generation_error}
              isSafe={quiz.is_safe}
            />
            <EmptyState
              icon={<AlertTriangle className="h-5 w-5 text-amber-600" aria-hidden="true" />}
              title={`Chưa thể tạo câu hỏi cho "${quiz.query}"`}
              description={quiz.answer || "Tài liệu hiện tại chưa đủ bằng chứng đạt chuẩn kiểm chứng cho chủ đề này."}
              action={
                <>
                  <Button type="button" onClick={resetQuizAttempt}>
                    Chọn chủ đề khác
                  </Button>
                  <Button asChild variant="outline">
                    <Link to="/study-topics">
                      <BookOpen className="h-4 w-4" aria-hidden="true" />
                      <span>Xem Study Topics</span>
                    </Link>
                  </Button>
                </>
              }
            />
          </CardContent>
        </Card>
      )}

      {/* Active Quiz Attempt OR Submitted Review */}
      {quiz && totalAvailable > 0 && (
        <div className="space-y-5">
          {isPartial && (
            <div
              role="status"
              data-testid="partial-quiz-banner"
              className="flex items-start gap-2.5 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-sm text-[var(--warning-text)]"
            >
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold">
                  Chỉ tạo được {totalAvailable}/{quiz.requested_count} câu đạt kiểm chứng
                </p>
                <p className="mt-0.5 text-xs">
                  {quiz.answer} Bài làm và điểm số bên dưới được tính trên đúng{" "}
                  <strong>{totalAvailable} câu khả dụng</strong>.
                  {quiz.generation_error && (
                    <span className="ml-1">
                      ({getGenerationErrorMessage(quiz.generation_error) || quiz.generation_error})
                    </span>
                  )}
                </p>
              </div>
            </div>
          )}

          {/* Post-submission Score Summary */}
          {isSubmitted && (
            <Card className="border-[var(--success-border)] bg-[var(--success-bg)]/40">
              <CardContent className="space-y-3 p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                      Kết quả bài làm · {quiz.query}
                    </p>
                    <h2 className="mt-1 text-2xl font-bold" data-testid="quiz-final-score">
                      {actualScore}/{totalAvailable} câu đúng (
                      {Math.round((actualScore / totalAvailable) * 100)}%)
                    </h2>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button type="button" variant="outline" size="sm" onClick={resetQuizAttempt}>
                      Làm bài mới
                    </Button>
                  </div>
                </div>

                {weakTopics.length > 0 && (
                  <p className="text-xs text-[var(--text-muted)]">
                    <strong>Chủ đề cần ôn lại:</strong> {weakTopics.join(", ")}
                  </p>
                )}
              </CardContent>
            </Card>
          )}

          {/* Question Navigator + Progress */}
          {!isSubmitted && currentQuestion && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3">
                <div className="flex flex-wrap items-center gap-1.5" role="navigation" aria-label="Danh sách câu hỏi">
                  {questions.map((_, idx) => {
                    const answered = quizState.selectedAnswers[idx] !== undefined;
                    const active = idx === quizState.currentIndex;
                    return (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => setQuizState((prev) => ({ ...prev, currentIndex: idx }))}
                        aria-label={`Chuyển đến câu ${idx + 1}${answered ? " (đã chọn)" : ""}`}
                        aria-current={active ? "step" : undefined}
                        className={cn(
                          "flex h-8 w-8 items-center justify-center rounded-lg border text-xs font-semibold transition-colors cursor-pointer",
                          active
                            ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-fg)]"
                            : answered
                              ? "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]"
                              : "border-[var(--border)] bg-[var(--surface-muted)] text-[var(--text-muted)] hover:border-[var(--primary)]",
                        )}
                      >
                        {idx + 1}
                      </button>
                    );
                  })}
                </div>
                <span className="text-xs font-medium text-[var(--text-muted)]" data-testid="quiz-answered-tracker">
                  Đã trả lời: <strong className="text-[var(--text)]">{answeredCount}/{totalAvailable}</strong> câu
                </span>
              </div>

              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Badge variant="info">
                      Câu {quizState.currentIndex + 1}/{totalAvailable}
                    </Badge>
                    <span className="text-xs text-[var(--text-muted)]">Chủ đề: {currentQuestion.topic}</span>
                  </div>
                  <CardTitle className="mt-2 text-base leading-relaxed">
                    {currentQuestion.question}
                  </CardTitle>
                </CardHeader>

                <CardContent className="space-y-4">
                  <fieldset className="space-y-2.5">
                    <legend className="sr-only">Chọn 1 trong 4 đáp án</legend>
                    {currentQuestion.options.map((opt, optIdx) => {
                      const chosen = quizState.selectedAnswers[quizState.currentIndex] === optIdx;
                      return (
                        <label
                          key={optIdx}
                          className={cn(
                            "flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 text-sm transition-colors",
                            chosen
                              ? "border-[var(--primary)] bg-[var(--accent-soft)]/70 font-medium"
                              : "border-[var(--border)] bg-[var(--surface)] hover:border-[var(--primary)]/60",
                          )}
                        >
                          <input
                            type="radio"
                            name={`quiz-q-${quizState.currentIndex}`}
                            checked={chosen}
                            onChange={() => handleSelectOption(quizState.currentIndex, optIdx)}
                            className="mt-1 h-4 w-4 accent-[var(--primary)]"
                          />
                          <span>
                            <span className="mr-1.5 font-mono text-xs text-[var(--text-muted)]">
                              {String.fromCharCode(65 + optIdx)}.
                            </span>
                            {opt}
                          </span>
                        </label>
                      );
                    })}
                  </fieldset>

                  {submitWarning && (
                    <p role="alert" className="text-xs text-[var(--danger-text)]">
                      {submitWarning}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-4">
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={quizState.currentIndex === 0}
                        onClick={() =>
                          setQuizState((prev) => ({
                            ...prev,
                            currentIndex: Math.max(0, prev.currentIndex - 1),
                          }))
                        }
                      >
                        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Câu trước</span>
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={quizState.currentIndex >= totalAvailable - 1}
                        onClick={() =>
                          setQuizState((prev) => ({
                            ...prev,
                            currentIndex: Math.min(totalAvailable - 1, prev.currentIndex + 1),
                          }))
                        }
                      >
                        <span>Câu tiếp</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </div>

                    <Button type="button" onClick={() => void handleSubmitQuiz()} loading={isSubmittingServer} disabled={isSubmittingServer}>
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                      <span>Nộp bài &amp; Chấm điểm</span>
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </>
          )}

          {/* Post-submission Detailed Review for All Available Questions */}
          {isSubmitted && quizState.submittedAnswers && (
            <div className="space-y-4">
              {questions.map((q, idx) => {
                const chosen = quizState.submittedAnswers![idx];
                const correct = chosen === q.correct_index;
                return (
                  <Card key={idx} data-testid={`quiz-review-${idx}`}>
                    <CardHeader className="pb-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge variant={correct ? "success" : "danger"}>
                          {correct ? (
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                          <span>
                            Câu {idx + 1} · {correct ? "Đúng" : "Sai"}
                          </span>
                        </Badge>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setChatDraft(`Giải thích thêm về câu hỏi DSA: "${q.question}"`);
                            navigate("/chat");
                          }}
                          className="h-7 text-xs"
                        >
                          <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Hỏi thêm AI</span>
                        </Button>
                      </div>
                      <CardTitle className="mt-2 text-base leading-relaxed">{q.question}</CardTitle>
                    </CardHeader>

                    <CardContent className="space-y-3">
                      <ul className="space-y-1.5 text-sm">
                        {q.options.map((opt, optIdx) => {
                          const isCorrectOpt = optIdx === q.correct_index;
                          const isChosenOpt = optIdx === chosen;
                          return (
                            <li
                              key={optIdx}
                              className={cn(
                                "rounded-lg border px-3 py-2",
                                isCorrectOpt &&
                                  "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)] font-medium",
                                !isCorrectOpt &&
                                  isChosenOpt &&
                                  "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
                                !isCorrectOpt &&
                                  !isChosenOpt &&
                                  "border-[var(--border)] bg-[var(--surface-muted)]/30 text-[var(--text-muted)]",
                              )}
                            >
                              <span className="mr-1.5 font-mono text-xs">
                                {String.fromCharCode(65 + optIdx)}.
                              </span>
                              <span>{opt}</span>
                              {isCorrectOpt && <span className="ml-2 text-xs">(Đáp án đúng)</span>}
                              {isChosenOpt && !isCorrectOpt && <span className="ml-2 text-xs">(Bạn đã chọn)</span>}
                            </li>
                          );
                        })}
                      </ul>

                      <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/40 p-3 text-sm">
                        <p className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                          Giải thích
                        </p>
                        <p className="mt-1 leading-relaxed">{q.explanation}</p>
                      </div>

                      {q.evidence && q.evidence.length > 0 && (
                        <CitationList
                          citations={q.evidence}
                          title="Nguồn minh chứng của câu hỏi"
                          defaultOpen={false}
                        />
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
