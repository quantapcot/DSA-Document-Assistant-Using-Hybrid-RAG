import { Lock, LogIn, UserPlus } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/auth/context";
import type { Account } from "@/auth/types";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";

export function PracticeAuthGate({
  children,
}: {
  children: (user: Account) => ReactNode;
}) {
  const { auth, status, user, error } = useAuth();
  const [retrying, setRetrying] = useState(false);

  if (status === "loading") {
    return (
      <div className="space-y-4" role="status" aria-label="Đang kiểm tra phiên đăng nhập">
        <p className="text-sm text-[var(--text-muted)]">Đang kiểm tra trạng thái đăng nhập tài khoản…</p>
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-32 w-full" />
      </div>
    );
  }

  if (status === "unavailable") {
    return (
      <ErrorBanner
        title="Không thể xác thực tài khoản"
        message={error.message}
        retryLabel={retrying ? "Đang thử lại…" : "Thử kết nối lại"}
        onRetry={() => {
          if (retrying) return;
          setRetrying(true);
          void auth.refresh().catch(() => {}).finally(() => setRetrying(false));
        }}
      />
    );
  }

  if (status !== "authenticated" || !user) {
    return (
      <EmptyState
        icon={<Lock className="h-5 w-5" aria-hidden="true" />}
        title="Đăng nhập để sử dụng Luyện Code"
        description="Kho bài tập lập trình DSA sử dụng tài khoản cá nhân để xác thực truy cập, tách biệt với phiên học tài liệu ẩn danh. Vui lòng đăng nhập hoặc tạo tài khoản mới để tiếp tục."
        action={
          <>
            <Button asChild>
              <Link to="/login">
                <LogIn className="h-4 w-4" aria-hidden="true" />
                <span>Đăng nhập</span>
              </Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/register">
                <UserPlus className="h-4 w-4" aria-hidden="true" />
                <span>Đăng ký tài khoản</span>
              </Link>
            </Button>
          </>
        }
      />
    );
  }

  return <>{children(user)}</>;
}
