import { Clock, PlusCircle, ShieldCheck, Trash2, UserCheck } from "lucide-react";
import { useState } from "react";
import { useAuth } from "@/auth/context";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { useSession } from "@/session/SessionContext";

function formatExpiry(expiresAt: number): string {
  const diffSec = Math.max(0, Math.floor(expiresAt - Date.now() / 1000));
  const hours = Math.floor(diffSec / 3600);
  const mins = Math.floor((diffSec % 3600) / 60);
  if (hours > 0) return `Còn ${hours}g ${mins}p`;
  return `Còn ${mins} phút`;
}

export function SessionStatusBar({ onActionComplete }: { onActionComplete?: () => void }) {
  const { status: authStatus, user } = useAuth();
  const {
    session,
    status,
    workspaceMode,
    isBusy,
    startNewSession,
    deleteCurrentSession,
    switchToAccountWorkspace,
    switchToGuestWorkspace,
  } = useSession();
  const [confirmNewOpen, setConfirmNewOpen] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

  return (
    <>
      <div className="space-y-2.5 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/60 p-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)] whitespace-nowrap">
            {workspaceMode === "account" ? "Không gian tài khoản" : "Phiên ẩn danh"}
          </span>
          {status === "active" && session && (
            <Badge variant="success" className="whitespace-nowrap">
              <ShieldCheck className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span>Đang hoạt động</span>
            </Badge>
          )}
          {status === "initializing" && <Badge variant="default" className="whitespace-nowrap">Đang khởi tạo…</Badge>}
          {status === "deleted" && <Badge variant="warning" className="whitespace-nowrap">Đã kết thúc</Badge>}
          {status === "error" && <Badge variant="danger" className="whitespace-nowrap">Lỗi phiên</Badge>}
        </div>

        {session ? (
          <div className="space-y-1 text-xs text-[var(--text-muted)]">
            <p className="truncate font-mono text-[11px]" title={session.workspace_id}>
              Workspace: <span className="text-[var(--text)]">{session.workspace_id.slice(0, 18)}…</span>
            </p>
            <p className="inline-flex items-center gap-1">
              <Clock className="h-3 w-3" aria-hidden="true" />
              <span>
                {workspaceMode === "account"
                  ? `Lưu bền vững (${user?.email ?? "tài khoản"})`
                  : formatExpiry(session.expires_at)}
              </span>
            </p>
          </div>
        ) : (
          <p className="text-xs text-[var(--text-muted)]">
            {status === "deleted"
              ? "Phiên trước đã kết thúc. Bấm nút bên dưới để mở phiên mới."
              : "Chưa có phiên học đang hoạt động."}
          </p>
        )}

        <div className="flex flex-col gap-1.5 pt-1">
          {authStatus === "authenticated" && (
            <Button
              type="button"
              variant={workspaceMode === "account" ? "outline" : "primary"}
              size="sm"
              loading={isBusy}
              onClick={() => {
                if (workspaceMode === "account") {
                  void switchToGuestWorkspace().then(() => onActionComplete?.());
                } else {
                  void switchToAccountWorkspace().then(() => onActionComplete?.());
                }
              }}
              className="w-full justify-start"
            >
              <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {workspaceMode === "account"
                  ? "Chuyển sang phiên ẩn danh"
                  : "Dùng không gian tài khoản"}
              </span>
            </Button>
          )}

          {workspaceMode === "guest" && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={isBusy}
              onClick={() => {
                if (session) {
                  setConfirmNewOpen(true);
                } else {
                  void startNewSession("manual");
                }
              }}
              className="w-full justify-start"
            >
              <PlusCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Tạo phiên học mới</span>
            </Button>
          )}

          {workspaceMode === "guest" && session && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={isBusy}
              onClick={() => setConfirmDeleteOpen(true)}
              className="w-full justify-start text-red-600 hover:bg-red-50 hover:text-red-700 dark:text-red-400 dark:hover:bg-red-950/50"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Xóa phiên hiện tại</span>
            </Button>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={confirmNewOpen}
        onOpenChange={setConfirmNewOpen}
        title="Tạo phiên học mới?"
        description="Phiên mới sẽ bắt đầu với kho tài liệu trống, lịch sử hội thoại trống và kết quả trắc nghiệm mới. Phiên cũ sẽ không còn hiển thị trên giao diện này."
        confirmLabel="Mở phiên mới"
        variant="primary"
        loading={isBusy}
        onConfirm={async () => {
          await startNewSession("manual");
          setConfirmNewOpen(false);
          onActionComplete?.();
        }}
      />

      <ConfirmDialog
        open={confirmDeleteOpen}
        onOpenChange={setConfirmDeleteOpen}
        title="Xóa phiên học hiện tại?"
        description="Thao tác này sẽ thu hồi quyền truy cập của phiên hiện tại, xóa toàn bộ tài liệu đã tải lên cùng chỉ mục RAG thuộc phiên và xóa sạch lịch sử học tập cục bộ."
        confirmLabel="Xác nhận xóa phiên"
        variant="danger"
        loading={isBusy}
        onConfirm={async () => {
          await deleteCurrentSession();
          setConfirmDeleteOpen(false);
          onActionComplete?.();
        }}
      />
    </>
  );
}
