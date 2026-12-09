import { UserRound } from "lucide-react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/DropdownMenu";
import { useToast } from "@/session/ToastContext";
import { useAuth } from "./context";

export function AccountActions() {
  const { auth, status, user } = useAuth();
  const { pushToast } = useToast();

  function logout(all: boolean) {
    void auth.logout(all).then(() => {
      pushToast({ variant: "success", title: all ? "Đã đăng xuất khỏi tất cả thiết bị" : "Đã đăng xuất" });
    }).catch((error: unknown) => {
      pushToast({
        variant: "error",
        title: "Chưa xác nhận được đăng xuất",
        description: error instanceof Error ? error.message : "Vui lòng thử lại khi có kết nối.",
      });
    });
  }

  if (status === "loading") return <span role="status" className="text-xs text-[var(--text-muted)]">Đang kiểm tra tài khoản…</span>;
  if (!user) {
    return (
      <nav aria-label="Tài khoản" className="flex flex-wrap gap-1">
        <Button asChild variant="ghost" size="sm"><Link to="/login">Đăng nhập</Link></Button>
        <Button asChild variant="outline" size="sm"><Link to="/register">Đăng ký</Link></Button>
      </nav>
    );
  }
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size="sm" aria-label="Menu tài khoản" className="max-w-48">
          <UserRound className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="truncate">{user.email}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem asChild><Link to="/account">Tài khoản</Link></DropdownMenuItem>
        <DropdownMenuItem asChild><Link to="/account#change-password">Đổi mật khẩu</Link></DropdownMenuItem>
        <DropdownMenuItem onSelect={() => logout(false)}>Đăng xuất</DropdownMenuItem>
        <DropdownMenuItem onSelect={() => logout(true)}>Đăng xuất mọi thiết bị</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
