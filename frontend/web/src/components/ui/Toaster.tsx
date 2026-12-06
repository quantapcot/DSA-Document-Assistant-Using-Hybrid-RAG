import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from "lucide-react";
import { useToast, type ToastVariant } from "@/session/ToastContext";
import { cn } from "@/lib/utils";

const STYLES: Record<ToastVariant, string> = {
  success: "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
  info: "border-blue-200 bg-[var(--accent-soft)] text-[var(--accent-text)] dark:border-blue-800",
  warning: "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
  error: "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
};

const ICONS: Record<ToastVariant, typeof Info> = {
  success: CheckCircle2,
  info: Info,
  warning: TriangleAlert,
  error: AlertCircle,
};

export function Toaster() {
  const { toasts, dismissToast } = useToast();
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      aria-label="Thông báo hệ thống"
      className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[min(92vw,380px)] flex-col gap-2"
    >
      {toasts.map((toast) => {
        const Icon = ICONS[toast.variant];
        return (
          <div
            key={toast.id}
            role="status"
            className={cn(
              "pointer-events-auto flex items-start gap-2.5 rounded-xl border p-3.5 shadow-lg",
              STYLES[toast.variant],
            )}
          >
            <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div className="min-w-0 flex-1 text-sm">
              <p className="font-semibold">{toast.title}</p>
              {toast.description && <p className="mt-0.5 text-xs opacity-90">{toast.description}</p>}
            </div>
            <button
              type="button"
              onClick={() => dismissToast(toast.id)}
              aria-label="Đóng thông báo"
              className="rounded p-0.5 opacity-75 hover:opacity-100"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
