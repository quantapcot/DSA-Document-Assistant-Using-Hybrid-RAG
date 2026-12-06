import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Compass,
  GraduationCap,
  HelpCircle,
  Loader2,
  MessageSquare,
  RefreshCw,
  Search,
  Square,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { apiClient } from "@/api/client";
import { ApiClientError, isAbortError } from "@/api/errors";
import { MAX_TOPIC_LENGTH, validateTopicInput } from "@/api/validation";
import { CitationList } from "@/components/shared/CitationList";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { EvidenceStatusPill } from "@/components/shared/EvidenceStatusPill";
import { GenerationModeBanner } from "@/components/shared/GenerationModeBanner";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { useSession } from "@/session/SessionContext";
import { useWorkspaceStore } from "@/session/StudyWorkspaceStore";
import type { ConceptRecord } from "@/types/api";

function groupByCategory(concepts: ConceptRecord[]): Array<[string, ConceptRecord[]]> {
  const groups = new Map<string, ConceptRecord[]>();
  for (const item of concepts) {
    const key = item.category?.trim() || "Khái niệm DSA khác";
    const list = groups.get(key) ?? [];
    list.push(item);
    groups.set(key, list);
  }
  return Array.from(groups.entries());
}

export function StudyTopicsPage() {
  const navigate = useNavigate();
  const { session, status, sessionEpoch, isEpochCurrent } = useSession();
  const { studyTopicsState, setStudyTopicsState, setChatDraft, setQuizState } = useWorkspaceStore();

  const [filterInput, setFilterInput] = useState(studyTopicsState.topicFilter);
  const [filterError, setFilterError] = useState<string | null>(null);
  const [roadmapLoading, setRoadmapLoading] = useState(false);
  const [roadmapValidationError, setRoadmapValidationError] = useState<string | null>(null);
  const roadmapAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    setFilterInput(studyTopicsState.topicFilter);
  }, [studyTopicsState.topicFilter]);

  useEffect(() => {
    return () => {
      roadmapAbortRef.current?.abort();
      roadmapAbortRef.current = null;
      setRoadmapLoading(false);
    };
  }, [sessionEpoch]);

  const topicsQuery = useQuery({
    queryKey: [
      "study-topics",
      session?.workspace_id,
      studyTopicsState.topicFilter,
      studyTopicsState.includeMentionedOnly,
    ],
    queryFn: ({ signal }) =>
      apiClient.getStudyTopics(
        session!.token,
        {
          topic_filter: studyTopicsState.topicFilter || null,
          include_mentioned_only: studyTopicsState.includeMentionedOnly,
        },
        signal,
      ),
    enabled: Boolean(session?.token && status === "active"),
  });

  const handleApplyFilter = (e: FormEvent) => {
    e.preventDefault();
    const check = validateTopicInput(filterInput, false);
    if (!check.valid) {
      setFilterError(check.error || "Bộ lọc không hợp lệ.");
      return;
    }
    setFilterError(null);
    setStudyTopicsState((prev) => ({ ...prev, topicFilter: check.value }));
  };

  const handleClearFilter = () => {
    setFilterInput("");
    setFilterError(null);
    setStudyTopicsState((prev) => ({ ...prev, topicFilter: "" }));
  };

  const handleToggleMentioned = (checked: boolean) => {
    setStudyTopicsState((prev) => ({ ...prev, includeMentionedOnly: checked }));
  };

  const handleAskInChat = (concept: ConceptRecord) => {
    const prompt =
      concept.evidence_status === "supported"
        ? `Giải thích khái niệm ${concept.name} và độ phức tạp hoặc ứng dụng theo tài liệu?`
        : `Tài liệu có đề cập gì về ${concept.name}?`;
    setChatDraft(prompt);
    navigate("/chat");
  };

  const handleCreateQuizForConcept = (concept: ConceptRecord) => {
    setQuizState((prev) => ({
      ...prev,
      topicInput: concept.name,
      quiz: null,
      selectedAnswers: {},
      submittedAnswers: null,
      currentIndex: 0,
      error: null,
    }));
    navigate("/quiz");
  };

  const handleGenerateRoadmap = async (e: FormEvent) => {
    e.preventDefault();
    if (!session || status !== "active" || roadmapLoading) return;

    const check = validateTopicInput(studyTopicsState.roadmapTopic, true);
    if (!check.valid) {
      setRoadmapValidationError(check.error || "Nhập chủ đề muốn tạo lộ trình.");
      return;
    }

    setRoadmapValidationError(null);
    const capturedEpoch = sessionEpoch;
    const capturedWorkspace = session.workspace_id;
    const controller = new AbortController();
    roadmapAbortRef.current = controller;
    setRoadmapLoading(true);
    setStudyTopicsState((prev) => ({ ...prev, roadmapError: null }));

    try {
      const res = await apiClient.createRoadmap(session.token, check.value, controller.signal);
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;
      setStudyTopicsState((prev) => ({ ...prev, roadmapResult: res, roadmapError: null }));
    } catch (err) {
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;
      const msg = isAbortError(err)
        ? "Đã dừng chờ phản hồi trên trình duyệt. Backend có thể vẫn đang tiếp tục xử lý."
        : err instanceof ApiClientError
          ? err.message
          : "Không thể tạo lộ trình ôn tập.";
      setStudyTopicsState((prev) => ({ ...prev, roadmapError: msg }));
    } finally {
      if (isEpochCurrent(capturedEpoch, capturedWorkspace)) {
        roadmapAbortRef.current = null;
        setRoadmapLoading(false);
      }
    }
  };

  const data = topicsQuery.data;
  const topics = data?.topics ?? [];
  const grouped = groupByCategory(topics);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Chủ đề học tập & Ôn tập</h1>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          Tổng hợp khái niệm DSA trích xuất trực tiếp từ tài liệu trong phiên (không dùng LLM, phân tách rõ mức độ bằng chứng).
        </p>
      </div>

      <Tabs defaultValue="study-topics">
        <TabsList aria-label="Chế độ xem ôn tập">
          <TabsTrigger value="study-topics">
            <BookOpen className="h-4 w-4" aria-hidden="true" />
            <span>Chủ đề học tập (Study Topics)</span>
          </TabsTrigger>
          <TabsTrigger value="legacy-roadmap">
            <Compass className="h-4 w-4" aria-hidden="true" />
            <span>Lộ trình ôn tập (Legacy Roadmap)</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="study-topics" className="space-y-5">
          {/* Filter & Controls */}
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>Lọc khái niệm từ tài liệu hiện tại</CardTitle>
                  <CardDescription>
                    Ưu tiên các khái niệm <strong>Đầy đủ bằng chứng (Supported)</strong> khi tạo bài kiểm tra trắc nghiệm.
                  </CardDescription>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void topicsQuery.refetch()}
                  loading={topicsQuery.isFetching}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Làm mới chủ đề</span>
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <form onSubmit={handleApplyFilter} className="flex flex-col gap-3 sm:flex-row sm:items-start">
                <div className="flex-1">
                  <label htmlFor="study-topic-filter" className="sr-only">
                    Lọc theo tên khái niệm, alias hoặc nhóm chủ đề
                  </label>
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
                    <Input
                      id="study-topic-filter"
                      value={filterInput}
                      maxLength={MAX_TOPIC_LENGTH}
                      onChange={(e) => {
                        setFilterInput(e.target.value);
                        if (filterError) setFilterError(null);
                      }}
                      placeholder="Lọc theo chủ đề hoặc nhóm (ví dụ: Tree, AVL, Dijkstra, Graphs)…"
                      className="pl-9"
                    />
                  </div>
                  {filterError && (
                    <p role="alert" className="mt-1 text-xs text-[var(--danger-text)]">
                      {filterError}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button type="submit" disabled={topicsQuery.isFetching}>
                    Áp dụng lọc
                  </Button>
                  {studyTopicsState.topicFilter && (
                    <Button type="button" variant="outline" onClick={handleClearFilter}>
                      Xóa bộ lọc
                    </Button>
                  )}
                </div>
              </form>

              <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={studyTopicsState.includeMentionedOnly}
                  onChange={(e) => handleToggleMentioned(e.target.checked)}
                  className="h-4 w-4 rounded border-[var(--border-strong)] accent-[var(--primary)]"
                />
                <span>Hiển thị cả khái niệm chỉ nhắc qua (mentioned_only)</span>
              </label>
            </CardContent>
          </Card>

          {topicsQuery.isError && (
            <ErrorBanner
              title="Không tải được danh sách Chủ đề học tập"
              message={topicsQuery.error instanceof Error ? topicsQuery.error.message : "Lỗi kết nối Backend."}
              onRetry={() => void topicsQuery.refetch()}
            />
          )}

          {topicsQuery.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-36 w-full" />
              <Skeleton className="h-36 w-full" />
            </div>
          ) : data ? (
            <>
              {/* Summary counts */}
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Card>
                  <CardContent className="flex items-center justify-between p-4">
                    <div>
                      <p className="text-xs text-[var(--text-muted)]">Tổng khái niệm</p>
                      <p className="mt-0.5 text-2xl font-bold" data-testid="topics-total-count">
                        {data.total}
                      </p>
                    </div>
                    <BookOpen className="h-5 w-5 text-[var(--primary)]" aria-hidden="true" />
                  </CardContent>
                </Card>

                <Card>
                  <CardContent className="flex items-center justify-between p-4">
                    <div>
                      <p className="text-xs text-[var(--text-muted)]">Đầy đủ bằng chứng</p>
                      <p className="mt-0.5 text-2xl font-bold text-emerald-600 dark:text-emerald-400" data-testid="topics-supported-count">
                        {data.supported_count}
                      </p>
                    </div>
                    <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
                  </CardContent>
                </Card>

                <Card>
                  <CardContent className="flex items-center justify-between p-4">
                    <div>
                      <p className="text-xs text-[var(--text-muted)]">Chỉ nhắc qua</p>
                      <p className="mt-0.5 text-2xl font-bold text-amber-600 dark:text-amber-400" data-testid="topics-mentioned-count">
                        {data.mentioned_only_count}
                      </p>
                    </div>
                    <AlertTriangle className="h-5 w-5 text-amber-600 dark:text-amber-400" aria-hidden="true" />
                  </CardContent>
                </Card>

                <Card>
                  <CardContent className="flex items-center justify-between p-4">
                    <div>
                      <p className="text-xs text-[var(--text-muted)]">Chưa chắc chắn</p>
                      <p className="mt-0.5 text-2xl font-bold text-[var(--text-muted)]" data-testid="topics-uncertain-count">
                        {data.uncertain_count}
                      </p>
                    </div>
                    <HelpCircle className="h-5 w-5 text-[var(--text-muted)]" aria-hidden="true" />
                  </CardContent>
                </Card>
              </div>

              <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-muted)]">
                <Badge variant="outline">LLM calls: {data.llm_calls}</Badge>
                <Badge variant="outline">Phiên bản trích xuất: {data.extraction_version}</Badge>
                {data.cache_hit && <Badge variant="info">Cache hit</Badge>}
              </div>

              {data.warnings.length > 0 && (
                <div
                  role="status"
                  className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] px-4 py-3 text-sm text-[var(--warning-text)]"
                >
                  {data.warnings.map((w) => (
                    <p key={w}>{w}</p>
                  ))}
                </div>
              )}

              {topics.length === 0 ? (
                <EmptyState
                  icon={<BookOpen className="h-5 w-5" aria-hidden="true" />}
                  title="Chưa có khái niệm phù hợp để hiển thị"
                  description={
                    studyTopicsState.topicFilter
                      ? `Không có khái niệm nào khớp với bộ lọc "${studyTopicsState.topicFilter}". Hãy thử xóa bộ lọc hoặc bật hiển thị khái niệm chỉ nhắc qua.`
                      : "Phiên hiện tại chưa có tài liệu hoặc chưa trích xuất được khái niệm DSA nào."
                  }
                  action={
                    <>
                      {studyTopicsState.topicFilter && (
                        <Button type="button" variant="outline" onClick={handleClearFilter}>
                          Xóa bộ lọc
                        </Button>
                      )}
                      <Button asChild>
                        <Link to="/documents">Quản lý tài liệu</Link>
                      </Button>
                    </>
                  }
                />
              ) : (
                <div className="space-y-6">
                  {grouped.map(([category, items]) => (
                    <section key={category} className="space-y-3" aria-label={`Nhóm ${category}`}>
                      <div className="flex items-center justify-between border-b border-[var(--border)] pb-2">
                        <h2 className="text-base font-semibold">{category}</h2>
                        <Badge variant="default">{items.length} khái niệm</Badge>
                      </div>

                      <div className="grid gap-4 lg:grid-cols-2">
                        {items.map((concept) => {
                          const isSupported = concept.evidence_status === "supported";
                          return (
                            <Card key={concept.canonical_id} className="flex flex-col justify-between">
                              <CardHeader className="pb-2">
                                <div className="flex items-start justify-between gap-2">
                                  <div className="min-w-0 flex-1">
                                    <CardTitle className="text-base">{concept.name}</CardTitle>
                                    {concept.aliases.length > 0 && (
                                      <p className="mt-1 text-xs text-[var(--text-muted)]">
                                        Tên gọi khác: {concept.aliases.slice(0, 4).join(", ")}
                                      </p>
                                    )}
                                  </div>
                                  <EvidenceStatusPill status={concept.evidence_status} />
                                </div>
                              </CardHeader>

                              <CardContent className="space-y-3 pt-1">
                                {!isSupported && (
                                  <p className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)]/70 px-3 py-2 text-xs text-[var(--warning-text)]">
                                    {concept.evidence_status === "mentioned_only"
                                      ? "Khái niệm này chỉ mới xuất hiện trong mục lục hoặc được nhắc qua; tài liệu chưa trình bày sâu để tạo Quiz."
                                      : "Mức độ giải thích trong tài liệu chưa rõ ràng; nên kiểm tra thêm trong AI Chat hoặc tải bổ sung slide."}
                                  </p>
                                )}

                                {concept.sources.length > 0 && (
                                  <CitationList
                                    citations={concept.sources}
                                    title="Đoạn nguồn liên quan"
                                    defaultOpen={false}
                                  />
                                )}

                                <div className="flex flex-wrap items-center gap-2 pt-1">
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => handleAskInChat(concept)}
                                  >
                                    <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                                    <span>Hỏi AI về chủ đề này</span>
                                  </Button>

                                  {isSupported && (
                                    <Button
                                      type="button"
                                      size="sm"
                                      onClick={() => handleCreateQuizForConcept(concept)}
                                    >
                                      <GraduationCap className="h-3.5 w-3.5" aria-hidden="true" />
                                      <span>Tạo Quiz</span>
                                    </Button>
                                  )}
                                </div>
                              </CardContent>
                            </Card>
                          );
                        })}
                      </div>
                    </section>
                  ))}
                </div>
              )}
            </>
          ) : null}
        </TabsContent>

        <TabsContent value="legacy-roadmap" className="space-y-5">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>Lộ trình ôn tập kế thừa (Legacy Roadmap)</CardTitle>
                  <CardDescription>
                    Giữ tương thích ngược với API <code>POST /api/roadmap</code>. Lưu ý: đây không phải lộ trình cá nhân hóa; chế độ chính thức được khuyến nghị là tab <strong>Chủ đề học tập</strong>.
                  </CardDescription>
                </div>
                <Badge variant="outline">Legacy Mode</Badge>
              </div>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleGenerateRoadmap} className="flex flex-col gap-3 sm:flex-row sm:items-start">
                <div className="flex-1">
                  <label htmlFor="legacy-roadmap-topic" className="sr-only">
                    Chủ đề muốn lập lộ trình ôn tập
                  </label>
                  <Input
                    id="legacy-roadmap-topic"
                    value={studyTopicsState.roadmapTopic}
                    maxLength={MAX_TOPIC_LENGTH}
                    disabled={!session || roadmapLoading}
                    onChange={(e) => {
                      setStudyTopicsState((prev) => ({ ...prev, roadmapTopic: e.target.value }));
                      if (roadmapValidationError) setRoadmapValidationError(null);
                    }}
                    placeholder="Nhập 1 chủ đề DSA (ví dụ: Tree, Graph, Sorting, Dijkstra)…"
                  />
                  {roadmapValidationError && (
                    <p role="alert" className="mt-1 text-xs text-[var(--danger-text)]">
                      {roadmapValidationError}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button type="submit" disabled={!session || roadmapLoading} loading={roadmapLoading}>
                    <span>{roadmapLoading ? "Đang tạo lộ trình…" : "Tạo lộ trình ôn tập"}</span>
                  </Button>
                  {roadmapLoading && (
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => roadmapAbortRef.current?.abort()}
                    >
                      <Square className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Dừng chờ</span>
                    </Button>
                  )}
                </div>
              </form>

              {roadmapLoading && (
                <div className="mt-4 flex items-center gap-2 text-xs text-[var(--text-muted)]" role="status">
                  <Loader2 className="h-4 w-4 animate-spin text-[var(--primary)]" aria-hidden="true" />
                  <span>Đang quét tài liệu phiên và tổng hợp các bước ôn tập (timeout tối đa 240s)…</span>
                </div>
              )}
            </CardContent>
          </Card>

          {studyTopicsState.roadmapError && (
            <ErrorBanner title="Không thể tạo lộ trình ôn tập" message={studyTopicsState.roadmapError} />
          )}

          {studyTopicsState.roadmapResult && (
            <div className="space-y-4">
              <GenerationModeBanner
                mode={studyTopicsState.roadmapResult.generation_mode}
                errorCode={studyTopicsState.roadmapResult.generation_error}
                isSafe={studyTopicsState.roadmapResult.is_safe}
              />

              <Card>
                <CardContent className="space-y-3 p-5">
                  <p className="text-sm font-medium">{studyTopicsState.roadmapResult.answer}</p>
                  {studyTopicsState.roadmapResult.warnings.map((w) => (
                    <div
                      key={w}
                      className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2 text-xs text-[var(--warning-text)]"
                    >
                      {w}
                    </div>
                  ))}
                  {studyTopicsState.roadmapResult.uncovered_topics.length > 0 && (
                    <div className="text-xs text-[var(--text-muted)]">
                      <strong>Chủ đề chưa được bao phủ đầy đủ:</strong>{" "}
                      {studyTopicsState.roadmapResult.uncovered_topics.join(", ")}
                    </div>
                  )}
                </CardContent>
              </Card>

              {studyTopicsState.roadmapResult.items.map((step, idx) => (
                <Card key={step.id}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <CardTitle>
                        Bước {idx + 1} — {step.title}
                      </CardTitle>
                      {step.sources.length > 0 && (
                        <div className="flex gap-1">
                          {step.sources.map((src) => (
                            <Badge key={src} variant="info" className="font-mono">
                              [{src}]
                            </Badge>
                          ))}
                        </div>
                      )}
                    </div>
                    <CardDescription>Mục tiêu: {step.objective}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                        Kiến thức trọng tâm
                      </p>
                      <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm">
                        {step.key_knowledge.map((pt) => (
                          <li key={pt}>{pt}</li>
                        ))}
                      </ul>
                    </div>
                    <blockquote className="border-l-2 border-[var(--border-strong)] pl-3 text-xs italic text-[var(--text-muted)]">
                      “{step.support_quote}”
                    </blockquote>
                    {step.prerequisites.length > 0 && (
                      <p className="text-xs text-[var(--text-muted)]">
                        Kiến thức nền liên quan: {step.prerequisites.join(", ")}
                      </p>
                    )}
                  </CardContent>
                </Card>
              ))}

              {studyTopicsState.roadmapResult.citations.length > 0 && (
                <CitationList citations={studyTopicsState.roadmapResult.citations} title="Nguồn trích dẫn lộ trình" />
              )}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
