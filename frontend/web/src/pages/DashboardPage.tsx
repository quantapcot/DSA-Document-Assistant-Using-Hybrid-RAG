import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Code2,
  Compass,
  GraduationCap,
  History,
  LayoutDashboard,
  MessageSquare,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiClient } from "@/api/client";
import { useAuth } from "@/auth/context";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";

const MASTERY_LABELS: Record<string, { label: string; variant: "default" | "success" | "warning" | "danger" }> = {
  proficient: { label: "Thành thạo", variant: "success" },
  developing: { label: "Đang tiến bộ", variant: "warning" },
  needs_review: { label: "Cần ôn tập", variant: "danger" },
  insufficient_evidence: { label: "Chưa đủ dữ liệu kiểm tra", variant: "default" },
};

export function DashboardPage() {
  const { status: authStatus, user, auth } = useAuth();
  const queryClient = useQueryClient();

  const dashboardQuery = useQuery({
    queryKey: ["learning", "dashboard", user?.id],
    queryFn: ({ signal }) =>
      auth.requestWithAccess((token) => apiClient.getPersonalDashboard(token, signal)),
    enabled: authStatus === "authenticated" && Boolean(user),
  });

  const toggleItemMutation = useMutation({
    mutationFn: ({ roadmapId, itemKey, completed }: { roadmapId: string; itemKey: string; completed: boolean }) =>
      auth.requestWithAccess((token) => apiClient.toggleRoadmapItem(token, roadmapId, itemKey, completed)),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["learning", "dashboard"] });
    },
  });

  const deleteRoadmapMutation = useMutation({
    mutationFn: (roadmapId: string) =>
      auth.requestWithAccess((token) => apiClient.deleteRoadmap(token, roadmapId)),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["learning", "dashboard"] });
    },
  });

  if (authStatus !== "authenticated" || !user) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold tracking-tight">Bảng điều khiển học tập cá nhân</h1>
        <Card>
          <CardContent className="p-6">
            <EmptyState
              icon={<LayoutDashboard className="h-5 w-5 text-[var(--primary)]" aria-hidden="true" />}
              title="Đăng nhập để xem tiến độ & lịch sử học tập"
              description="Bảng điều khiển lưu trữ kết quả trắc nghiệm do máy chủ chấm điểm, lộ trình đã lưu, chủ đề cần ôn tập và lịch sử hội thoại theo tài khoản."
              action={
                <Link to="/login">
                  <Button type="button">Đăng nhập ngay</Button>
                </Link>
              }
            />
          </CardContent>
        </Card>
      </div>
    );
  }

  const data = dashboardQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Bảng điều khiển học tập</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Tổng hợp dữ liệu học tập thực tế của <strong>{user.email}</strong> (không dùng dữ liệu giả).
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/quiz">
            <Button type="button" size="sm">
              <GraduationCap className="h-4 w-4" aria-hidden="true" />
              <span>Làm bài kiểm tra</span>
            </Button>
          </Link>
          <Link to="/chat">
            <Button type="button" variant="outline" size="sm">
              <MessageSquare className="h-4 w-4" aria-hidden="true" />
              <span>Hỏi đáp AI</span>
            </Button>
          </Link>
        </div>
      </div>

      {dashboardQuery.isError && (
        <ErrorBanner
          title="Không thể tải bảng điều khiển"
          message={
            dashboardQuery.error instanceof Error
              ? dashboardQuery.error.message
              : "Lỗi tải dữ liệu học tập từ máy chủ."
          }
        />
      )}

      {dashboardQuery.isLoading && (
        <Card>
          <CardContent className="p-6 text-sm text-[var(--text-muted)]">
            Đang tải dữ liệu học tập từ cơ sở dữ liệu…
          </CardContent>
        </Card>
      )}

      {data && data.is_empty && (
        <Card>
          <CardContent className="p-6">
            <EmptyState
              icon={<Sparkles className="h-5 w-5 text-[var(--primary)]" aria-hidden="true" />}
              title="Chưa có dữ liệu học tập nào được ghi nhận"
              description="Hãy chuyển sang Không gian tài khoản ở thanh bên, tải tài liệu DSA, làm bài kiểm tra (chế độ Kiểm tra) hoặc lưu một lộ trình học tập để bắt đầu theo dõi tiến độ thực tế."
              action={
                <Link to="/documents">
                  <Button type="button">Đi tới Tài liệu</Button>
                </Link>
              }
            />
          </CardContent>
        </Card>
      )}

      {data && !data.is_empty && (
        <>
          {/* Overview Stats */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Độ chính xác kiểm tra</CardDescription>
                <CardTitle className="text-2xl">
                  {data.overview.overall_quiz_accuracy !== null
                    ? `${data.overview.overall_quiz_accuracy.toFixed(1)}%`
                    : "Chưa có"}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-[var(--text-muted)]">
                {data.overview.total_questions_correct}/{data.overview.total_questions_graded} câu đúng ({data.overview.total_exam_attempts} bài kiểm tra)
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Chủ đề cần ôn tập</CardDescription>
                <CardTitle className="text-2xl">{data.overview.weak_topics_count}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-[var(--text-muted)]">
                {data.overview.proficient_topics_count} chủ đề thành thạo / {data.overview.tracked_topics_count} chủ đề theo dõi
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Lộ trình đã lưu</CardDescription>
                <CardTitle className="text-2xl">{data.overview.saved_roadmaps_count}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-[var(--text-muted)]">
                {data.overview.total_roadmap_items_completed} mục lộ trình đã hoàn thành
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Hội thoại &amp; Tutor</CardDescription>
                <CardTitle className="text-2xl">
                  {data.overview.conversations_count + data.overview.tutor_interactions_count}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-[var(--text-muted)]">
                {data.overview.conversations_count} hội thoại Chat · {data.overview.tutor_interactions_count} lượt Tutor
              </CardContent>
            </Card>
          </div>

          {/* Rule-based Recommendations */}
          {data.recommendations.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Compass className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                  <span>Gợi ý học tập tiếp theo (Rule-based)</span>
                </CardTitle>
                <CardDescription>
                  Suy luận hoàn toàn từ kết quả kiểm tra, tiên quyết lộ trình và hoạt động thực tế (không gọi LLM).
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {data.recommendations.map((rec, idx) => (
                  <div
                    key={`${rec.rule_code}-${idx}`}
                    className="flex flex-col gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/40 p-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={
                            rec.priority === "high"
                              ? "danger"
                              : rec.priority === "medium"
                                ? "warning"
                                : "default"
                          }
                        >
                          {rec.priority === "high" ? "Ưu tiên cao" : rec.priority === "medium" ? "Nên làm" : "Gợi ý"}
                        </Badge>
                        <span className="text-sm font-medium">{rec.title}</span>
                      </div>
                      <p className="text-xs text-[var(--text-muted)]">{rec.reason}</p>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {/* Topic Progress & Weak Topics */}
          {data.topic_progress.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <BookOpen className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                  <span>Tiến độ theo chủ đề (Tách biệt Mức độ tương tác &amp; Đánh giá)</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.topic_progress.map((tp) => {
                  const meta = MASTERY_LABELS[tp.estimated_mastery_level] ?? MASTERY_LABELS.insufficient_evidence;
                  return (
                    <div
                      key={tp.canonical_topic}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] px-3.5 py-2.5 text-sm"
                    >
                      <div>
                        <p className="font-medium">{tp.display_topic}</p>
                        <p className="text-xs text-[var(--text-muted)]">
                          Đánh giá: {tp.assessment.questions_correct}/{tp.assessment.questions_graded} câu đúng
                          {tp.assessment.quiz_accuracy !== null ? ` (${tp.assessment.quiz_accuracy.toFixed(1)}%)` : ""} · Tương tác: {tp.engagement.study_activities_count} hoạt động
                        </p>
                      </div>
                      <Badge variant={meta.variant}>{meta.label}</Badge>
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          )}

          {/* Saved Roadmaps */}
          {data.saved_roadmaps.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <CheckCircle2 className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                  <span>Lộ trình học tập đã lưu</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {data.saved_roadmaps.map((rm) => (
                  <div key={rm.roadmap_id} className="space-y-2.5 rounded-xl border border-[var(--border)] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold">{rm.title}</h3>
                          <Badge variant="default">v{rm.version}</Badge>
                          <Badge variant={rm.completion_percent >= 100 ? "success" : "warning"}>
                            {rm.completed_items}/{rm.total_items} ({rm.completion_percent.toFixed(0)}%)
                          </Badge>
                        </div>
                        <p className="text-xs text-[var(--text-muted)]">Chủ đề: {rm.topic}</p>
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => deleteRoadmapMutation.mutate(rm.roadmap_id)}
                        disabled={deleteRoadmapMutation.isPending}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Xóa</span>
                      </Button>
                    </div>
                    <div className="space-y-1.5">
                      {rm.items.map((item) => (
                        <label
                          key={item.item_key}
                          className="flex items-start gap-2.5 rounded-lg border border-[var(--border)]/70 px-3 py-2 text-xs cursor-pointer hover:bg-[var(--surface-muted)]/50"
                        >
                          <input
                            type="checkbox"
                            checked={item.completed}
                            disabled={toggleItemMutation.isPending}
                            onChange={(e) =>
                              toggleItemMutation.mutate({
                                roadmapId: rm.roadmap_id,
                                itemKey: item.item_key,
                                completed: e.target.checked,
                              })
                            }
                            className="mt-0.5"
                          />
                          <div className="min-w-0 flex-1">
                            <p className={item.completed ? "font-medium line-through opacity-70" : "font-medium"}>
                              {item.title}
                            </p>
                            <p className="text-[var(--text-muted)]">{item.objective}</p>
                            {item.prerequisites.length > 0 && (
                              <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                                Tiên quyết: {item.prerequisites.join(", ")}
                              </p>
                            )}
                          </div>
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {/* Recent Quiz Attempts & Recent Conversations */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <History className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                  <span>Lịch sử bài trắc nghiệm gần đây</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.recent_quiz_attempts.length === 0 ? (
                  <p className="text-xs text-[var(--text-muted)]">Chưa có lượt làm bài trắc nghiệm nào.</p>
                ) : (
                  data.recent_quiz_attempts.map((att) => (
                    <div
                      key={att.attempt_id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                    >
                      <div>
                        <p className="font-medium">{att.topic}</p>
                        <p className="text-[var(--text-muted)]">
                          {att.mode === "exam" ? "Kiểm tra" : "Luyện tập"} · {att.correct_count}/{att.generated_count} câu đúng
                        </p>
                      </div>
                      <Badge variant={att.status === "submitted" ? "success" : "default"}>
                        {att.score_percent !== null ? `${att.score_percent.toFixed(1)}%` : "Chưa nộp"}
                      </Badge>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <MessageSquare className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                  <span>Hội thoại &amp; Tutor gần đây</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.recent_conversations.length === 0 && data.recent_tutor_interactions.length === 0 ? (
                  <p className="text-xs text-[var(--text-muted)]">Chưa có cuộc hội thoại nào được lưu.</p>
                ) : (
                  <>
                    {data.recent_conversations.map((conv) => (
                      <div
                        key={conv.conversation_id}
                        className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                      >
                        <span className="truncate font-medium">{conv.title}</span>
                        <Badge variant="default">{conv.message_count ?? 0} tin nhắn</Badge>
                      </div>
                    ))}
                    {data.recent_tutor_interactions.map((ti) => (
                      <div
                        key={ti.interaction_id}
                        className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                      >
                        <span className="truncate">
                          Tutor ({ti.mode}){ti.problem_slug ? ` · ${ti.problem_slug}` : ""}
                        </span>
                        <Badge variant="default">{ti.generation_status}</Badge>
                      </div>
                    ))}
                  </>
                )}
              </CardContent>
            </Card>
          </div>

          {/* State 6.7.6: Coding Practice Progress (read-only Judge submission aggregation) */}
          {data.coding_practice_progress && data.coding_practice_progress.status === "active" ? (
            <Card data-testid="dashboard-coding-progress">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Code2 className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                    <span>Tiến độ Luyện tập Lập trình (Coding Practice)</span>
                  </CardTitle>
                  <Badge variant="success">
                    {data.coding_practice_progress.problems_accepted}/{data.coding_practice_progress.total_problems_available} bài đạt Accepted
                  </Badge>
                </div>
                <CardDescription>
                  Tổng hợp tự động từ lịch sử nộp bài đã xác thực của tài khoản ({data.coding_practice_progress.problems_attempted} bài đã thử · {data.coding_practice_progress.total_submissions} lượt nộp
                  {data.coding_practice_progress.acceptance_rate !== null
                    ? ` · Tỷ lệ AC: ${data.coding_practice_progress.acceptance_rate.toFixed(1)}%`
                    : ""})
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-3">
                  {(["easy", "medium", "hard"] as const).map((level) => {
                    const stats = data.coding_practice_progress?.by_difficulty[level] ?? { attempted: 0, accepted: 0 };
                    const label = level === "easy" ? "Dễ" : level === "medium" ? "Trung bình" : "Khó";
                    return (
                      <div key={level} className="rounded-lg border border-[var(--border)] px-3 py-2 text-xs">
                        <p className="text-[var(--text-muted)]">{label}</p>
                        <p className="mt-0.5 text-sm font-semibold">
                          {stats.accepted} AC / {stats.attempted} đã thử
                        </p>
                      </div>
                    );
                  })}
                </div>

                {data.coding_practice_progress.recent_submissions.length > 0 ? (
                  <div className="space-y-2">
                    <p className="text-xs font-medium text-[var(--text-muted)]">Lượt nộp bài gần đây</p>
                    {data.coding_practice_progress.recent_submissions.map((sub) => (
                      <div
                        key={sub.submission_id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                      >
                        <div className="min-w-0">
                          <Link
                            to={`/practice/${sub.problem_slug}`}
                            className="font-medium text-[var(--primary)] hover:underline"
                          >
                            {sub.problem_title}
                          </Link>
                          <p className="text-[var(--text-muted)]">
                            {sub.language}
                            {sub.runtime_ms !== null ? ` · ${sub.runtime_ms} ms` : ""}
                            {sub.memory_kib !== null ? ` · ${sub.memory_kib} KiB` : ""}
                          </p>
                        </div>
                        <Badge variant={sub.verdict === "accepted" ? "success" : "warning"}>
                          {sub.verdict ?? sub.status}
                        </Badge>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[var(--text-muted)]">
                    Chưa có lượt nộp bài nào. Hãy mở <Link to="/practice" className="text-[var(--primary)] underline">Kho bài tập DSA</Link> để bắt đầu.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : (
            <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/60 px-4 py-3 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{data.coding_practice_integration.message}</span>
            </div>
          )}
        </>
      )}
    </div>
  );
}
