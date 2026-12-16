import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  Code2,
  FilterX,
  RefreshCw,
  Search,
  Tag,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { createPracticeApi } from "@/api/practice";
import { useAuth } from "@/auth/context";
import type { Account } from "@/auth/types";
import { PracticeAuthGate } from "@/components/practice/PracticeAuthGate";
import { DIFFICULTY_META, DifficultyBadge } from "@/components/practice/practiceDisplay";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { cn } from "@/lib/utils";
import {
  DIFFICULTIES,
  type Difficulty,
  type ProblemListParams,
} from "@/types/practice";

const DEFAULT_PAGE_SIZE = 20;
const SEARCH_DEBOUNCE_MS = 250;
const MAX_SEARCH_LENGTH = 100;

function parseDifficultyParam(raw: string | null): Difficulty | undefined {
  if (!raw) return undefined;
  return (DIFFICULTIES as readonly string[]).includes(raw) ? (raw as Difficulty) : undefined;
}

function parsePageParam(raw: string | null): number {
  if (!raw || !/^\d+$/.test(raw)) return 1;
  const parsed = Number(raw);
  return Number.isSafeInteger(parsed) && parsed >= 1 ? parsed : 1;
}

function PracticeBankContent({ user }: { user: Account }) {
  const { auth } = useAuth();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();

  const practiceApi = useMemo(() => createPracticeApi(auth), [auth]);

  const activeQ = (searchParams.get("q") ?? "").trim();
  const activeDifficulty = parseDifficultyParam(searchParams.get("difficulty"));
  const activeTopic = (searchParams.get("topic") ?? "").trim() || undefined;
  const activePage = parsePageParam(searchParams.get("page"));

  const [searchInput, setSearchInput] = useState(activeQ);
  const [topicMenuOpen, setTopicMenuOpen] = useState(false);
  const topicMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setSearchInput(activeQ);
  }, [activeQ]);

  useEffect(() => {
    if (!topicMenuOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      if (topicMenuRef.current && !topicMenuRef.current.contains(event.target as Node)) {
        setTopicMenuOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setTopicMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [topicMenuOpen]);

  const updateFilters = (patch: {
    q?: string | null;
    difficulty?: Difficulty | null;
    topic?: string | null;
    page?: number;
  }) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);

      if (patch.q !== undefined) {
        const trimmed = (patch.q ?? "").trim();
        if (trimmed) next.set("q", trimmed);
        else next.delete("q");
      }

      if (patch.difficulty !== undefined) {
        if (patch.difficulty) next.set("difficulty", patch.difficulty);
        else next.delete("difficulty");
      }

      if (patch.topic !== undefined) {
        const trimmed = (patch.topic ?? "").trim();
        if (trimmed) next.set("topic", trimmed);
        else next.delete("topic");
      }

      const nextPage = patch.page ?? 1;
      if (nextPage > 1) next.set("page", String(nextPage));
      else next.delete("page");

      return next;
    });
  };

  useEffect(() => {
    const trimmed = searchInput.trim();
    if (trimmed === activeQ) return;
    const timer = window.setTimeout(() => {
      updateFilters({ q: trimmed, page: 1 });
    }, SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchInput, activeQ]);

  const queryParams = useMemo<ProblemListParams>(
    () => ({
      ...(activeQ ? { q: activeQ } : {}),
      ...(activeDifficulty ? { difficulty: activeDifficulty } : {}),
      ...(activeTopic ? { topic: activeTopic } : {}),
      page: activePage,
      page_size: DEFAULT_PAGE_SIZE,
    }),
    [activeDifficulty, activePage, activeQ, activeTopic],
  );

  const topicsQuery = useQuery({
    queryKey: ["practice", "topics", user.id],
    queryFn: ({ signal }) => practiceApi.listTopics(signal),
  });

  const problemsQuery = useQuery({
    queryKey: ["practice", "problems", user.id, queryParams],
    queryFn: ({ signal }) => practiceApi.listProblems(queryParams, signal),
  });

  const handleSearchSubmit = () => {
    updateFilters({ q: searchInput.trim(), page: 1 });
  };

  const handleClearSearch = () => {
    setSearchInput("");
    updateFilters({ q: null, page: 1 });
  };

  const handleResetAllFilters = () => {
    setSearchInput("");
    setSearchParams(new URLSearchParams());
  };

  const hasActiveFilters = Boolean(activeQ || activeDifficulty || activeTopic);
  const pageData = problemsQuery.data;
  const items = pageData?.items ?? [];
  const total = pageData?.total ?? 0;
  const pageSize = pageData?.page_size ?? DEFAULT_PAGE_SIZE;
  const currentPage = pageData?.page ?? activePage;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const rangeStart = total === 0 || items.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const rangeEnd = total === 0 || items.length === 0 ? 0 : rangeStart + items.length - 1;

  const topics = topicsQuery.data ?? [];
  const activeTopicObj = topics.find((t) => t.slug === activeTopic);

  return (
    <div className="space-y-4">
      {/* Compact single-surface toolbar: Search + Difficulty + Topic Popover */}
      <Card>
        <CardContent className="space-y-3 p-4">
          <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center">
            <div role="search" className="flex flex-1 gap-2">
              <div className="relative flex-1">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]"
                  aria-hidden="true"
                />
                <Input
                  id="practice-search-input"
                  type="text"
                  value={searchInput}
                  maxLength={MAX_SEARCH_LENGTH}
                  onChange={(event) => setSearchInput(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      handleSearchSubmit();
                    }
                  }}
                  placeholder="Tìm bài tập (ví dụ: Two Sum, binary-search)…"
                  aria-label="Tìm kiếm bài tập lập trình"
                  className="pl-9 pr-9"
                />
                {searchInput && (
                  <button
                    type="button"
                    onClick={handleClearSearch}
                    aria-label="Xóa từ khóa tìm kiếm"
                    className="absolute right-2.5 top-2 rounded p-0.5 text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)] cursor-pointer"
                  >
                    <X className="h-4 w-4" aria-hidden="true" />
                  </button>
                )}
              </div>
              <Button type="button" variant="secondary" onClick={handleSearchSubmit}>
                Tìm kiếm
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {/* Collapsible Topic Popover */}
              <div ref={topicMenuRef} className="relative">
                <Button
                  type="button"
                  variant={activeTopic ? "primary" : "outline"}
                  size="sm"
                  aria-haspopup="true"
                  aria-expanded={topicMenuOpen}
                  onClick={() => setTopicMenuOpen((prev) => !prev)}
                  data-testid="practice-topic-dropdown-trigger"
                >
                  <Tag className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>
                    {activeTopicObj
                      ? `${activeTopicObj.label} (${activeTopicObj.problem_count})`
                      : activeTopic ?? "Chủ đề"}
                  </span>
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>

                {topicMenuOpen && (
                  <div
                    role="group"
                    aria-label="Lọc theo chủ đề"
                    className="absolute left-0 z-30 mt-1.5 max-h-72 w-72 overflow-y-auto rounded-xl border border-[var(--border-strong)] bg-[var(--surface)] p-2 shadow-lg lg:left-auto lg:right-0"
                  >
                    {topicsQuery.isLoading ? (
                      <div className="space-y-1.5 p-1" aria-label="Đang tải danh sách chủ đề">
                        <Skeleton className="h-7 w-full rounded-md" />
                        <Skeleton className="h-7 w-full rounded-md" />
                      </div>
                    ) : topicsQuery.isError ? (
                      <ErrorBanner
                        title="Không tải được chủ đề"
                        message={
                          topicsQuery.error instanceof Error
                            ? topicsQuery.error.message
                            : "Không thể kết nối đến máy chủ."
                        }
                        onRetry={() => void topicsQuery.refetch()}
                      />
                    ) : (
                      <div className="flex flex-col gap-1">
                        <button
                          type="button"
                          aria-pressed={!activeTopic}
                          onClick={() => {
                            updateFilters({ topic: null, page: 1 });
                            setTopicMenuOpen(false);
                          }}
                          className={cn(
                            "flex items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs font-medium transition-colors cursor-pointer",
                            !activeTopic
                              ? "bg-[var(--accent-soft)] text-[var(--accent-text)]"
                              : "text-[var(--text)] hover:bg-[var(--surface-muted)]",
                          )}
                        >
                          <span>Tất cả chủ đề</span>
                        </button>
                        {topics.map((topic) => {
                          const selected = activeTopic === topic.slug;
                          return (
                            <button
                              key={topic.slug}
                              type="button"
                              aria-pressed={selected}
                              onClick={() => {
                                updateFilters({ topic: selected ? null : topic.slug, page: 1 });
                                setTopicMenuOpen(false);
                              }}
                              className={cn(
                                "flex items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs font-medium transition-colors cursor-pointer",
                                selected
                                  ? "bg-[var(--accent-soft)] text-[var(--accent-text)]"
                                  : "text-[var(--text)] hover:bg-[var(--surface-muted)]",
                              )}
                            >
                              <span>{topic.label}</span>
                              <span
                                className={cn(
                                  "rounded-full px-1.5 py-0.5 text-[10px] font-semibold",
                                  selected
                                    ? "bg-[var(--primary)] text-[var(--primary-fg)]"
                                    : "bg-[var(--surface-muted)] text-[var(--text-muted)]",
                                )}
                              >
                                {topic.problem_count}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {hasActiveFilters && (
                <Button type="button" variant="ghost" size="sm" onClick={handleResetAllFilters}>
                  <FilterX className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Xóa bộ lọc</span>
                </Button>
              )}

              <Button
                type="button"
                variant="outline"
                size="sm"
                loading={problemsQuery.isFetching || topicsQuery.isFetching}
                onClick={() => {
                  void problemsQuery.refetch();
                  void topicsQuery.refetch();
                }}
                aria-label="Làm mới danh sách bài tập"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="sr-only sm:not-sr-only">Làm mới</span>
              </Button>
            </div>
          </div>

          {/* Inline Difficulty Pills */}
          <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Lọc theo độ khó">
            <Button
              type="button"
              size="sm"
              variant={!activeDifficulty ? "primary" : "outline"}
              aria-pressed={!activeDifficulty}
              onClick={() => updateFilters({ difficulty: null, page: 1 })}
            >
              Tất cả
            </Button>
            {DIFFICULTIES.map((diff) => {
              const selected = activeDifficulty === diff;
              return (
                <Button
                  key={diff}
                  type="button"
                  size="sm"
                  variant={selected ? "primary" : "outline"}
                  aria-pressed={selected}
                  onClick={() => updateFilters({ difficulty: selected ? null : diff, page: 1 })}
                >
                  {DIFFICULTY_META[diff].label}
                </Button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Problem List Section */}
      {problemsQuery.isError && (
        <ErrorBanner
          title="Không thể tải danh sách bài tập"
          message={
            problemsQuery.error instanceof Error
              ? problemsQuery.error.message
              : "Đã có lỗi xảy ra khi tải danh sách bài tập."
          }
          onRetry={() => void problemsQuery.refetch()}
        />
      )}

      {problemsQuery.isLoading ? (
        <div className="space-y-3" role="status" aria-label="Đang tải danh sách bài tập">
          <Skeleton className="h-24 w-full rounded-xl" />
          <Skeleton className="h-24 w-full rounded-xl" />
          <Skeleton className="h-24 w-full rounded-xl" />
        </div>
      ) : !problemsQuery.isError && items.length === 0 ? (
        <EmptyState
          icon={<Code2 className="h-5 w-5" aria-hidden="true" />}
          title="Không có bài tập phù hợp"
          description={
            hasActiveFilters
              ? "Không tìm thấy bài tập nào khớp với bộ lọc hiện tại. Hãy thử thay đổi từ khóa hoặc xóa bộ lọc."
              : "Kho bài tập Luyện Code hiện chưa có bài tập nào được phát hành."
          }
          action={
            hasActiveFilters ? (
              <Button type="button" variant="outline" onClick={handleResetAllFilters}>
                <FilterX className="h-4 w-4" aria-hidden="true" />
                <span>Xóa tất cả bộ lọc</span>
              </Button>
            ) : undefined
          }
        />
      ) : !problemsQuery.isError ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-muted)]">
            <p data-testid="practice-results-summary">
              Hiển thị <strong>{rangeStart}–{rangeEnd}</strong> trong tổng số{" "}
              <strong>{total}</strong> bài tập
            </p>
            <p>
              Trang <strong>{currentPage}</strong> / <strong>{totalPages}</strong>
            </p>
          </div>

          <div className="space-y-3" data-testid="practice-problem-list">
            {items.map((problem) => (
              <Card
                key={problem.id}
                data-testid={`problem-card-${problem.slug}`}
                className="transition-colors hover:border-[var(--border-strong)]"
              >
                <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0 flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/practice/${encodeURIComponent(problem.slug)}`}
                        state={{ fromSearch: location.search }}
                        className="text-base font-semibold text-[var(--text)] hover:text-[var(--primary)] hover:underline underline-offset-4 break-words"
                      >
                        {problem.title}
                      </Link>
                      <DifficultyBadge difficulty={problem.difficulty} />
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-mono text-xs text-[var(--text-muted)]">
                        {problem.slug}
                      </span>
                      {problem.topics.length > 0 && (
                        <span className="text-xs text-[var(--text-muted)]" aria-hidden="true">
                          ·
                        </span>
                      )}
                      {problem.topics.map((topic) => (
                        <Badge key={topic.slug} variant="default" className="text-[11px]">
                          {topic.label}
                        </Badge>
                      ))}
                    </div>
                  </div>

                  <div className="shrink-0">
                    <Button asChild variant="outline" size="sm" className="w-full sm:w-auto">
                      <Link
                        to={`/practice/${encodeURIComponent(problem.slug)}`}
                        state={{ fromSearch: location.search }}
                      >
                        <span>Xem đề bài</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Pagination */}
          <nav
            aria-label="Phân trang danh sách bài tập"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3"
          >
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={currentPage <= 1 || problemsQuery.isFetching}
              onClick={() => updateFilters({ page: Math.max(1, currentPage - 1) })}
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Trang trước</span>
            </Button>

            <span className="text-xs font-medium text-[var(--text-muted)]">
              Trang {currentPage} / {totalPages}
            </span>

            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={currentPage >= totalPages || problemsQuery.isFetching}
              onClick={() => updateFilters({ page: currentPage + 1 })}
            >
              <span>Trang sau</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </nav>
        </div>
      ) : null}
    </div>
  );
}

export function PracticeBankPage() {
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold tracking-tight">Luyện Code DSA</h1>

      <PracticeAuthGate>{(user) => <PracticeBankContent user={user} />}</PracticeAuthGate>
    </div>
  );
}
