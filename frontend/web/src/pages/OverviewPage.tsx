import { ArrowRight, BookOpen, FileText, GraduationCap, Layers, MessageSquare, UploadCloud } from "lucide-react";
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
  const totalChunks = documents.reduce((sum, doc) => sum + doc.chunk_count, 0);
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
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Tổng quan phiên học</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Tóm tắt tài liệu, khái niệm trích xuất và hoạt động học tập trong phiên ẩn danh hiện tại.
          </p>
        </div>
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
          message={docsQuery.error instanceof Error ? docsQuery.error.message : "Lỗi kết nối Backend."}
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
                {totalPages} trang · {totalChunks} chunks đã lập chỉ mục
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
              ? "Tải tài liệu để tổng hợp chủ đề (0 LLM call)"
              : `${topicsQuery.data?.mentioned_only_count ?? 0} chỉ nhắc qua · ${topicsQuery.data?.total ?? 0} tổng khái niệm`}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Hội thoại trong phiên</CardDescription>
            <CardTitle className="text-2xl">{userTurns}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-[var(--text-muted)]">
            {userTurns === 0 ? "Chưa có câu hỏi nào trong phiên này" : `${chatMessages.length} tin nhắn trong lịch sử cục bộ`}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Trắc nghiệm hiện tại</CardDescription>
            <CardTitle className="text-base font-semibold">{quizSummary}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-[var(--text-muted)]">
            Mỗi bài tối đa 5 câu dựa trên tài liệu phiên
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
          title="Kho tài liệu của phiên đang trống"
          description="Hãy tải lên slide bài giảng hoặc giáo trình môn Cấu trúc Dữ liệu & Giải thuật (PDF hoặc DOCX, tối đa 15 MB/tệp) để bắt đầu hỏi đáp, xem chủ đề học tập và luyện tập trắc nghiệm."
          action={
            <Button asChild>
              <Link to="/documents">
                <UploadCloud className="h-4 w-4" aria-hidden="true" />
                <span>Tải lên tài liệu đầu tiên</span>
              </Link>
            </Button>
          }
        />
      ) : (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Tài liệu đang sẵn sàng trong phiên</CardTitle>
              <CardDescription>
                Mọi câu trả lời Chat, Chủ đề học tập và Quiz đều chỉ truy xuất từ các tài liệu này.
              </CardDescription>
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
                    <span>·</span>
                    <span>{doc.chunk_count} chunks</span>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Quick navigation cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card className="flex flex-col justify-between">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <FileText className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
              <span>1. Tài liệu</span>
            </CardTitle>
            <CardDescription>Nạp PDF/DOCX, kiểm tra số trang/chunk và quản lý kho phiên.</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="outline" size="sm" className="w-full justify-between">
              <Link to="/documents">
                <span>Mở quản lý tài liệu</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardContent>
        </Card>

        <Card className="flex flex-col justify-between">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <BookOpen className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
              <span>2. Chủ đề học tập</span>
            </CardTitle>
            <CardDescription>Khám phá khái niệm DSA trích xuất trực tiếp với mức độ bằng chứng.</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="outline" size="sm" className="w-full justify-between">
              <Link to="/study-topics">
                <span>Xem chủ đề học tập</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardContent>
        </Card>

        <Card className="flex flex-col justify-between">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <MessageSquare className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
              <span>3. Hỏi đáp AI</span>
            </CardTitle>
            <CardDescription>Đặt câu hỏi đa lượt có công thức toán, code và trích dẫn nguồn.</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="outline" size="sm" className="w-full justify-between">
              <Link to="/chat">
                <span>Bắt đầu hỏi đáp</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardContent>
        </Card>

        <Card className="flex flex-col justify-between">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <GraduationCap className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
              <span>4. Trắc nghiệm</span>
            </CardTitle>
            <CardDescription>Tạo 1–5 câu hỏi theo 1 chủ đề DSA, làm bài và xem giải thích.</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="outline" size="sm" className="w-full justify-between">
              <Link to="/quiz">
                <span>Luyện tập Quiz</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>

      {session && (
        <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
          <Layers className="h-3.5 w-3.5" aria-hidden="true" />
          <span>
            Phiên làm việc cục bộ phạm vi <code className="font-mono">{session.corpus_id}</code> — Dữ liệu chỉ thuộc phiên này.
          </span>
        </div>
      )}
    </div>
  );
}
