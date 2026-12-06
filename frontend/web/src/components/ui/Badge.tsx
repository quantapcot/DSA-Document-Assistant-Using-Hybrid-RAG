import type { HTMLAttributes } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
  {
    variants: {
      variant: {
        default: "border-[var(--border)] bg-[var(--surface-muted)] text-[var(--text)]",
        info: "border-blue-200 bg-[var(--accent-soft)] text-[var(--accent-text)] dark:border-blue-800",
        success: "border-[var(--success-border)] bg-[var(--success-bg)] text-[var(--success-text)]",
        warning: "border-[var(--warning-border)] bg-[var(--warning-bg)] text-[var(--warning-text)]",
        danger: "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--danger-text)]",
        outline: "border-[var(--border-strong)] bg-transparent text-[var(--text-muted)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
