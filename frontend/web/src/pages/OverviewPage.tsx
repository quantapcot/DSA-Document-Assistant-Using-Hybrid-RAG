import { ArrowRight, BookOpen, FileText, GraduationCap, MessageSquare, UploadCloud } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiClient } from "@/api/client";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useSession } from "@/session/SessionContext";
import { useWorkspaceStore } from "@/session/StudyWorkspaceStore";

export function OverviewPage() {
  const { session, status } = useSession();
  const { chatMessages, quizState } = useWorkspaceStore();

  const docsQuery = useQuery({
    queryKey: ["documents", session?.workspace_id],
    queryFn: ({ signal }) => apiClient.listDocuments(session!.token, signal),
    enabled: Boolean(session?.token && status === "active"),
  });

  const topicsQuery = useQuery({
    queryKey: ["study-topics", session?.workspace_id, "overview"],
    queryFn: ({ signal }) =>
      apiClient.getStudyTopics(session!.token, { include_mentioned_only: true }, signal),
    enabled: Boolean(session?.token && status === "active" && (docsQuery.data?.total ?? 0) > 0),
  });

  const documents = docsQuery.data?.documents ?? [];
  const totalPages = documents.reduce((sum, doc) => sum + doc.page_count, 0);

  const userTurns = chatMessages.filter((m) => m.role === "user").length;
  const quizSummary = quizState.quiz
    ? quizState.submittedAnswers
      ? `Đã chấm ${Object.entries(quizState.submittedAnswers).filter(([idx, ans]) => quizState.quiz!.questions[Number(idx)]?.correct_index === ans).length}/${quizState.quiz.questions.length} câu`
      : `Đang làm ${quizState.quiz.questions.length} câu (${quizState.quiz.query})`
    : "Chưa tạo bài trong phiên này";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <h1 className="text-2xl font-bold tracking-tight">Tổng quan phiên học</h1>
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="outline" size="sm">
            <Link to="/documents">
              <UploadCloud className="h-4 w-4" aria-hidden="true" />
              <span>Quản lý tài liệu</span>
            </Link>
          </Button>
          <Button asChild size="sm">
            <Link to="/chat">
              <MessageSquare className="h-4 w-4" aria-hidden="true" />
              <span>Hỏi đáp AI</span>
            </Link>
          </Button>
        </div>
      </div>

      {docsQuery.isError && (
        <ErrorBanner
          title="Không tải được danh sách tài liệu của phiên"
          message={docsQuery.error instanceof Error ? docsQuery.error.message : "Lỗi kết nối với server. Vui lòng thử lại."}
          onRetry={() => void docsQuery.refetch()}
        />
      )}

      {/* Session summary metrics — strictly from real session/API data */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Tài liệu trong phiên</CardDescription>
            <CardTitle className="text-2xl">
              {docsQuery.isLoading ? <Skeleton className="h-8 w-16" /> : documents.length}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-[var(--text-muted)]">
            {docsQuery.isLoading ? (
              <Skeleton className="h-4 w-36" />
            ) : (
              <span>
                Tổng cộng {totalPages} trang
              </span>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Khái niệm đầy đủ bằng chứng</CardDescription>
            <CardTitle className="text-2xl">
              {docsQuery.isLoading || (documents.length > 0 && topicsQuery.isLoading) ? (
                <Skeleton className="h-8 w-16" />
              ) : documents.length === 0 ? (
                0
              ) : (
                topicsQuery.data?.supported_count ?? 0
              )}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-[var(--text-muted)]">
            {documents.length === 0
              ? "Tải tài liệu để tổng hợp chủ đề"
              : `${topicsQuery.data?.mentioned_only_count ?? 0} chỉ nhắc qua · ${topicsQuery.data?.total ?? 0} tổng khái niệm`}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Hội thoại trong phiên</CardDescription>
            <CardTitle className="text-2xl">{userTurns}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-[var(--text-muted)]">
            {userTurns === 0 ? "Chưa có câu hỏi" : `${chatMessages.length} tin nhắn`}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Trắc nghiệm hiện tại</CardDescription>
            <CardTitle className="text-base font-semibold">{quizSummary}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-[var(--text-muted)]">
            1–5 câu theo chủ đề
          </CardContent>
        </Card>
      </div>

      {/* Loaded documents overview or onboarding empty state */}
      {docsQuery.isLoading ? (
        <Card>
          <CardHeader>
            <Skeleton className="h-5 w-48" />
            <Skeleton className="h-4 w-72" />
          </CardHeader>
          <CardContent className="space-y-3">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </CardContent>
        </Card>
      ) : documents.length === 0 ? (
        <EmptyState
          icon={<UploadCloud className="h-5 w-5" aria-hidden="true" />}
          title="Chưa có tài liệu trong phiên"
          description="Tải lên PDF, DOCX hoặc ảnh bài giảng DSA (tối đa 15 MB/tệp) để bắt đầu."
          action={
            <Button asChild>
              <Link to="/documents">
                <UploadCloud className="h-4 w-4" aria-hidden="true" />
                <span>Tải tài liệu</span>
              </Link>
            </Button>
          }
        />
      ) : (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Tài liệu đang sẵn sàng trong phiên</CardTitle>
            </div>
            <Button asChild variant="ghost" size="sm">
              <Link to="/documents">
                <span>Xem tất cả</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent>
            <div className="divide-y divide-[var(--border)]">
              {documents.slice(0, 5).map((doc) => (
                <div key={doc.document_id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <FileText className="h-4 w-4 shrink-0 text-[var(--primary)]" aria-hidden="true" />
                    <span className="truncate text-sm font-medium">{doc.filename}</span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-muted)]">
                    <Badge variant="outline">{doc.file_type.toUpperCase()}</Badge>
                    <span>{doc.page_count} trang</span>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Clickable quick navigation cards — minimal, no redundant numbering or buttons */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { to: "/documents", title: "Tài liệu", hint: "PDF, DOCX, ảnh OCR", icon: FileText },
          { to: "/study-topics", title: "Chủ đề học tập", hint: "Khái niệm & lộ trình", icon: BookOpen },
          { to: "/chat", title: "Hỏi đáp AI", hint: "Trả lời kèm trích dẫn", icon: MessageSquare },
          { to: "/quiz", title: "Trắc nghiệm", hint: "Kiểm tra & luyện tập", icon: GraduationCap },
        ].map(({ to, title, hint, icon: Icon }) => (
          <Link
            key={to}
            to={to}
            className="group flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 transition-colors hover:border-[var(--primary)] hover:bg-[var(--accent-soft)]/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
          >
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--primary)]">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-[var(--text)]">{title}</p>
                <p className="truncate text-xs text-[var(--text-muted)]">{hint}</p>
              </div>
            </div>
            <ArrowRight
              className="h-4 w-4 shrink-0 text-[var(--text-muted)] transition-transform group-hover:translate-x-0.5 group-hover:text-[var(--primary)]"
              aria-hidden="true"
            />
          </Link>
        ))}
      </div>
    </div>
  );
}
