import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { MarkdownContent } from "@/components/shared/MarkdownContent";
import { Badge } from "@/components/ui/Badge";
import type { PublicExample } from "@/types/practice";

function ExampleIoBlock({
  label,
  value,
  copyAriaLabel,
}: {
  label: string;
  value: string;
  copyAriaLabel: string;
}) {
  const [copied, setCopied] = useState(false);
  const isEmpty = value.length === 0;
  const isBlankOnly = !isEmpty && value.trim().length === 0;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard unavailable
    }
  };

  return (
    <div className="min-w-0 overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--code-bg)]">
      <div className="flex items-center justify-between gap-2 border-b border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-muted)]">
        <div className="flex items-center gap-2">
          <span className="font-medium">{label}</span>
          {(isEmpty || isBlankOnly) && (
            <Badge variant="outline" className="px-1.5 py-0 text-[11px]">
              {isEmpty ? "Rỗng" : "Dòng trống"}
            </Badge>
          )}
        </div>
        <button
          type="button"
          onClick={() => void handleCopy()}
          className="inline-flex items-center gap-1 rounded px-2 py-0.5 hover:bg-[var(--surface)] hover:text-[var(--text)] cursor-pointer"
          aria-label={copyAriaLabel}
        >
          {copied ? (
            <Check className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
          ) : (
            <Copy className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>{copied ? "Đã chép" : "Sao chép"}</span>
        </button>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-xs leading-relaxed text-[var(--code-text)] whitespace-pre">
        {isEmpty || isBlankOnly ? (
          <span className="italic text-[var(--text-muted)]">
            {isEmpty ? "(Không có dữ liệu)" : "(Chuỗi trống / chỉ gồm ký tự xuống dòng)"}
          </span>
        ) : (
          <code>{value}</code>
        )}
      </pre>
    </div>
  );
}

export function ExampleCaseList({ examples }: { examples: PublicExample[] }) {
  if (examples.length === 0) {
    return (
      <p className="text-sm text-[var(--text-muted)]">
        Bài tập này hiện chưa có ví dụ công khai.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      {examples.map((example) => (
        <div
          key={example.position}
          data-testid={`example-case-${example.position}`}
          className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/30 p-4"
        >
          <h3 className="text-sm font-semibold text-[var(--text)]">
            Ví dụ {example.position}
          </h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <ExampleIoBlock
              label="Đầu vào (stdin)"
              value={example.stdin}
              copyAriaLabel={`Sao chép đầu vào ví dụ ${example.position}`}
            />
            <ExampleIoBlock
              label="Đầu ra kỳ vọng (stdout)"
              value={example.expected_stdout}
              copyAriaLabel={`Sao chép đầu ra ví dụ ${example.position}`}
            />
          </div>
          {example.explanation_md && example.explanation_md.trim().length > 0 && (
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5">
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                Giải thích
              </p>
              <MarkdownContent content={example.explanation_md} />
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
