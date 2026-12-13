import {
  Code2,
  FileText,
  Menu,
  Moon,
  PlusCircle,
  Sun,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { NavLink, useLocation } from "react-router-dom";
import { AccountActions } from "@/auth/AccountActions";
import { ACCOUNT_PATHS } from "@/auth/pages";
import { apiClient, USE_MOCK_API } from "@/api/client";
import { BackendStatusBadge } from "@/components/shared/BackendStatusBadge";
import { SessionStatusBar } from "@/components/shared/SessionStatusBar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Toaster } from "@/components/ui/Toaster";
import { cn } from "@/lib/utils";
import { useSession } from "@/session/SessionContext";
import { useTheme } from "@/session/ThemeContext";

const NAV_ITEMS = [
  { to: "/", label: "Tổng quan", end: true },
  { to: "/dashboard", label: "Bảng điều khiển", end: false },
  { to: "/documents", label: "Tài liệu", end: false },
  { to: "/chat", label: "Hỏi đáp AI", end: false },
  { to: "/quiz", label: "Trắc nghiệm", end: false },
  { to: "/study-topics", label: "Chủ đề học tập", end: false },
  { to: "/practice", label: "Luyện Code", end: false },
];

export function AppShell({ children }: { children: ReactNode }) {
  const normalizedPath = useLocation().pathname.replace(/\/+$/, "").toLowerCase();
  const isAccountPage = ACCOUNT_PATHS.has(normalizedPath);
  const isPracticePage = normalizedPath === "/practice" || normalizedPath.startsWith("/practice/");
  const isPracticeDetail = /^\/practice\/[^/]+$/.test(normalizedPath);
  const isDashboardPage = normalizedPath === "/dashboard";
  const bypassStudySessionOverlay = isAccountPage || isPracticePage || isDashboardPage;
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { theme, toggleTheme } = useTheme();
  const { session, status, notice, clearNotice, errorMessage, startNewSession, isBusy } = useSession();

  const docsQuery = useQuery({
    queryKey: ["documents", session?.workspace_id],
    queryFn: ({ signal }) => apiClient.listDocuments(session!.token, signal),
    enabled: Boolean(session?.token && status === "active"),
  });

  const docCount = docsQuery.data?.total ?? 0;

  const renderSidebarContent = (onCloseDrawer?: () => void) => (
    <div className="flex h-full flex-col justify-between gap-4 p-4">
      <div className="space-y-5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--primary)] text-[var(--primary-fg)] font-bold">
              DSA
            </div>
            <div>
              <p className="text-sm font-bold leading-tight">DSA Study Assistant</p>
              <p className="text-xs text-[var(--text-muted)]">Hybrid RAG Workspace</p>
            </div>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Chuyển sang giao diện sáng" : "Chuyển sang giao diện tối"}
            title={theme === "dark" ? "Giao diện sáng" : "Giao diện tối"}
          >
            {theme === "dark" ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
          </Button>
        </div>

        <nav aria-label="Điều hướng chính" className="space-y-1">
          {NAV_ITEMS.map(({ to, label, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => onCloseDrawer?.()}
              className={({ isActive }) =>
                cn(
                  "flex items-center justify-between gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-[var(--accent-soft)] text-[var(--accent-text)]"
                    : "text-[var(--text-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)]",
                )
              }
            >
              <span className="flex items-center gap-2.5">
                {to === "/practice" && <Code2 className="h-4 w-4 shrink-0" aria-hidden="true" />}
                <span>{label}</span>
              </span>
              {to === "/documents" && session && (
                <Badge variant={docCount > 0 ? "info" : "outline"} className="px-2 py-0 text-[11px]">
                  {docsQuery.isLoading ? "…" : docCount}
                </Badge>
              )}
            </NavLink>
          ))}
        </nav>
      </div>

      <SessionStatusBar onActionComplete={onCloseDrawer} />
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg)] text-[var(--text)]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-72 shrink-0 border-r border-[var(--border)] bg-[var(--surface)] lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">{renderSidebarContent()}</div>
      </aside>

      {/* Mobile/Tablet Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            aria-hidden="true"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-50 w-72 max-w-[85vw] border-r border-[var(--border)] bg-[var(--surface)] shadow-xl">
            <div className="flex justify-end p-2 pb-0">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Đóng menu điều hướng"
                onClick={() => setMobileMenuOpen(false)}
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
            {renderSidebarContent(() => setMobileMenuOpen(false))}
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface)]/95 px-4 py-3 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-2.5">
            <Button
              type="button"
              variant="outline"
              size="icon"
              className="lg:hidden"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Mở menu điều hướng"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </Button>
            <BackendStatusBadge />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {session ? (
              <Badge
                variant={docCount > 0 ? "success" : "warning"}
                data-testid="document-availability-badge"
              >
                <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {docsQuery.isLoading
                    ? "Đang kiểm tra tài liệu…"
                    : docCount > 0
                      ? `${docCount} tài liệu sẵn sàng`
                      : "Chưa có tài liệu trong phiên"}
                </span>
              </Badge>
            ) : (
              <Badge variant="outline">Chưa có phiên hoạt động</Badge>
            )}
            <AccountActions />
          </div>
        </header>

        {USE_MOCK_API && (
          <div className="border-b border-blue-200 bg-[var(--accent-soft)] px-4 py-2 text-xs text-[var(--accent-text)] dark:border-blue-900 sm:px-6">
            Đang chạy ở <strong>Chế độ Mock API (MSW)</strong> — không gửi yêu cầu tới Groq hay Backend thật. Dữ liệu hiển thị là fixture phục vụ phát triển và kiểm thử UI.
          </div>
        )}

        <main className={cn("mx-auto w-full min-w-0 flex-1 px-4 py-6 sm:px-6", isPracticeDetail ? "max-w-[100rem]" : "max-w-6xl")}>
          {!bypassStudySessionOverlay && notice && (
            <div
              role="status"
              className={cn(
                "mb-5 flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm",
                notice.variant === "success" && "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
                notice.variant === "warning" && "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
                notice.variant === "info" && "border-blue-200 bg-[var(--accent-soft)] text-[var(--accent-text)] dark:border-blue-800",
                notice.variant === "error" && "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
              )}
            >
              <p>{notice.text}</p>
              <button
                type="button"
                onClick={clearNotice}
                aria-label="Đóng thông báo phiên"
                className="rounded p-0.5 opacity-75 hover:opacity-100 cursor-pointer"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          )}

          {!bypassStudySessionOverlay && status === "error" && !session && (
            <div className="mb-5 rounded-xl border border-[var(--danger-border)] bg-[var(--danger-bg)] p-5 text-sm text-[var(--danger-text)]">
              <p className="font-semibold">Không thể khởi tạo phiên học với Backend</p>
              <p className="mt-1">{errorMessage || "Vui lòng kiểm tra kết nối FastAPI Backend rồi thử lại."}</p>
              <Button
                type="button"
                variant="outline"
                size="sm"
                loading={isBusy}
                onClick={() => void startNewSession("retry")}
                className="mt-3"
              >
                Thử khởi tạo lại phiên
              </Button>
            </div>
          )}

          {!bypassStudySessionOverlay && status === "deleted" && !session ? (
            <div className="flex flex-col items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--surface)] px-6 py-12 text-center">
              <h2 className="text-lg font-semibold">Phiên học đã kết thúc</h2>
              <p className="mt-1.5 max-w-md text-sm text-[var(--text-muted)]">
                Lịch sử hội thoại, kết quả trắc nghiệm và bộ nhớ đệm của phiên trước đã được xóa sạch khỏi giao diện.
              </p>
              <Button
                type="button"
                loading={isBusy}
                onClick={() => void startNewSession("manual")}
                className="mt-5"
              >
                <PlusCircle className="h-4 w-4" aria-hidden="true" />
                <span>Bắt đầu phiên học mới</span>
              </Button>
            </div>
          ) : (
            children
          )}
        </main>
      </div>

      <Toaster />
    </div>
  );
}
