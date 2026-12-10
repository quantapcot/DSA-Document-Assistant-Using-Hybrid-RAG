import {
  ArrowLeft,
  Clock,
  Code2,
  Cpu,
  FileCode2,
  HardDrive,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useLocation, useParams } from "react-router-dom";
import { createPracticeApi, PracticeApiError } from "@/api/practice";
import { useAuth } from "@/auth/context";
import type { Account } from "@/auth/types";
import { ExampleCaseList } from "@/components/practice/ExampleCaseList";
import { PracticeAuthGate } from "@/components/practice/PracticeAuthGate";
import {
  DifficultyBadge,
  formatCpuLimit,
  formatMemoryLimit,
  getDefaultLanguage,
  LANGUAGE_META,
} from "@/components/practice/practiceDisplay";
import { StarterCodeViewer } from "@/components/practice/StarterCodeViewer";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { MarkdownContent } from "@/components/shared/MarkdownContent";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import type { SupportedLanguage } from "@/types/practice";

function readBackSearch(state: unknown): string {
  if (!state || typeof state !== "object" || !("fromSearch" in state)) return "";
  const raw = (state as { fromSearch?: unknown }).fromSearch;
  if (typeof raw !== "string" || !raw.startsWith("?")) return "";
  return raw;
}

function PracticeProblemContent({
  user,
  slug,
  backHref,
}: {
  user: Account;
  slug: string;
  backHref: string;
}) {
  const { auth } = useAuth();
  const practiceApi = useMemo(() => createPracticeApi(auth), [auth]);

  const problemQuery = useQuery({
    queryKey: ["practice", "problem", user.id, slug],
    queryFn: ({ signal }) => practiceApi.getProblem(slug, signal),
    enabled: Boolean(slug),
  });

  const problem = problemQuery.data;
  const [selectedLanguage, setSelectedLanguage] = useState<SupportedLanguage | null>(null);

  useEffect(() => {
    if (!problem) {
      setSelectedLanguage(null);
      return;
    }
    setSelectedLanguage(getDefaultLanguage(problem.languages));
  }, [problem?.id, problem?.version_id]);

  if (problemQuery.isLoading) {
    return (
      <div className="space-y-5" role="status" aria-label="Đang tải chi tiết bài tập">
        <Skeleton className="h-24 w-full rounded-xl" />
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <Skeleton className="h-48 w-full rounded-xl" />
            <Skeleton className="h-40 w-full rounded-xl" />
          </div>
          <div className="lg:col-span-5">
            <Skeleton className="h-80 w-full rounded-xl" />
          </div>
        </div>
      </div>
    );
  }

  if (problemQuery.isError) {
    const isNotFound =
      problemQuery.error instanceof PracticeApiError && problemQuery.error.status === 404;

    if (isNotFound) {
      return (
        <EmptyState
          icon={<Code2 className="h-5 w-5" aria-hidden="true" />}
          title="Không tìm thấy bài tập"
          description={`Bài tập "${slug}" không tồn tại, đã được lưu trữ hoặc hiện chưa được phát hành.`}
          action={
            <Button asChild>
              <Link to={backHref}>
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                <span>Quay lại kho bài tập</span>
              </Link>
            </Button>
          }
        />
      );
    }

    return (
      <ErrorBanner
        title="Không thể tải chi tiết bài tập"
        message={
          problemQuery.error instanceof Error
            ? problemQuery.error.message
            : "Đã xảy ra lỗi khi tải bài tập."
        }
        onRetry={() => void problemQuery.refetch()}
      />
    );
  }

  if (!problem) return null;

  const activeLanguage =
    selectedLanguage && problem.languages.some((item) => item.language === selectedLanguage)
      ? selectedLanguage
      : getDefaultLanguage(problem.languages);

  const activeStarter = problem.languages.find((item) => item.language === activeLanguage) ?? null;

  return (
    <div className="space-y-6">
      {/* Problem Header */}
      <Card>
        <CardHeader className="space-y-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight break-words">{problem.title}</h1>
            <DifficultyBadge difficulty={problem.difficulty} />
            <Badge variant="outline" className="font-mono">
              v{problem.version}
            </Badge>
          </div>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-[var(--text-muted)]">
            <span className="inline-flex items-center gap-1.5 font-mono">
              <FileCode2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{problem.slug}</span>
            </span>
            <span className="inline-flex items-center gap-1.5" data-testid="problem-cpu-limit">
              <Clock className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Giới hạn thời gian: {formatCpuLimit(problem.cpu_limit_ms)}</span>
            </span>
            <span className="inline-flex items-center gap-1.5" data-testid="problem-memory-limit">
              <HardDrive className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Giới hạn bộ nhớ: {formatMemoryLimit(problem.memory_limit_kib)}</span>
            </span>
          </div>

          {problem.topics.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              {problem.topics.map((topic) => (
                <Badge key={topic.slug} variant="default">
                  {topic.label}
                </Badge>
              ))}
            </div>
          )}
        </CardHeader>
      </Card>

      {/* Main Responsive Split Layout */}
      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        {/* Left Pane: Statement & Public Examples */}
        <div className="min-w-0 space-y-6 lg:col-span-7">
          <Card>
            <CardHeader>
              <CardTitle>Mô tả bài toán</CardTitle>
            </CardHeader>
            <CardContent className="space-y-5">
              <section aria-label="Đề bài">
                <MarkdownContent content={problem.description_md} />
              </section>

              <section
                aria-label="Định dạng đầu vào"
                className="space-y-2 border-t border-[var(--border)] pt-4"
              >
                <h2 className="text-sm font-semibold text-[var(--text)]">Định dạng đầu vào</h2>
                <MarkdownContent content={problem.input_md} />
              </section>

              <section
                aria-label="Định dạng đầu ra"
                className="space-y-2 border-t border-[var(--border)] pt-4"
              >
                <h2 className="text-sm font-semibold text-[var(--text)]">Định dạng đầu ra</h2>
                <MarkdownContent content={problem.output_md} />
              </section>

              <section
                aria-label="Ràng buộc"
                className="space-y-2 border-t border-[var(--border)] pt-4"
              >
                <h2 className="text-sm font-semibold text-[var(--text)]">Ràng buộc</h2>
                <MarkdownContent content={problem.constraints_md} />
              </section>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Ví dụ công khai ({problem.examples.length})</CardTitle>
              <CardDescription>
                Dữ liệu mẫu vào/ra qua luồng chuẩn (stdin/stdout) kèm giải thích.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ExampleCaseList examples={problem.examples} />
            </CardContent>
          </Card>
        </div>

        {/* Right Pane: Language Selector & Starter Code */}
        <div className="min-w-0 lg:sticky lg:top-20 lg:col-span-5">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                <span>Mã khởi tạo (Starter Code)</span>
              </CardTitle>
              <CardDescription>
                Chọn ngôn ngữ lập trình để xem khung mã nguồn đọc/ghi chuẩn cho bài toán.
              </CardDescription>
            </CardHeader>
            <CardContent className="min-w-0 space-y-4">
              {problem.languages.length === 0 ? (
                <p className="text-sm text-[var(--text-muted)]">
                  Bài tập này hiện chưa có mã khởi tạo cho ngôn ngữ nào.
                </p>
              ) : (
                <>
                  <Tabs
                    value={activeLanguage ?? undefined}
                    onValueChange={(value) => setSelectedLanguage(value as SupportedLanguage)}
                  >
                    <TabsList aria-label="Chọn ngôn ngữ lập trình" className="w-full justify-start">
                      {problem.languages.map((item) => (
                        <TabsTrigger key={item.language} value={item.language}>
                          {LANGUAGE_META[item.language].label}
                        </TabsTrigger>
                      ))}
                    </TabsList>
                  </Tabs>

                  {activeStarter && (
                    <StarterCodeViewer
                      language={activeStarter.language}
                      sourceCode={activeStarter.source_code}
                    />
                  )}
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

export function PracticeProblemPage() {
  const { slug = "" } = useParams<{ slug: string }>();
  const location = useLocation();
  const backHref = `/practice${readBackSearch(location.state)}`;

  return (
    <div className="space-y-5">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to={backHref}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Quay lại danh sách bài tập</span>
          </Link>
        </Button>
      </div>

      <PracticeAuthGate>
        {(user) => <PracticeProblemContent user={user} slug={slug} backHref={backHref} />}
      </PracticeAuthGate>
    </div>
  );
}
