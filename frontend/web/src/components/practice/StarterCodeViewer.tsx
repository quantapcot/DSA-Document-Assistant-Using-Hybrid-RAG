import hljs from "highlight.js/lib/core";
import cpp from "highlight.js/lib/languages/cpp";
import python from "highlight.js/lib/languages/python";
import { Check, Copy, Info } from "lucide-react";
import { useMemo, useState } from "react";
import { LANGUAGE_META } from "@/components/practice/practiceDisplay";
import type { SupportedLanguage } from "@/types/practice";

hljs.registerLanguage("python", python);
hljs.registerLanguage("cpp", cpp);

export function StarterCodeViewer({
  language,
  sourceCode,
}: {
  language: SupportedLanguage;
  sourceCode: string;
}) {
  const [copied, setCopied] = useState(false);
  const meta = LANGUAGE_META[language];

  const highlightedHtml = useMemo(() => {
    try {
      return hljs.highlight(sourceCode, { language: meta.hljsLang }).value;
    } catch {
      return null;
    }
  }, [meta.hljsLang, sourceCode]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(sourceCode);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable
    }
  };

  return (
    <div className="min-w-0 space-y-3">
      <div className="min-w-0 overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--code-bg)]">
        <div className="flex items-center justify-between gap-2 border-b border-[var(--border)] px-3 py-2 text-xs text-[var(--text-muted)]">
          <span className="font-mono font-medium">{meta.label}</span>
          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium hover:bg-[var(--surface)] hover:text-[var(--text)] cursor-pointer"
            aria-label="Sao chép mã khởi tạo"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>{copied ? "Đã chép" : "Sao chép"}</span>
          </button>
        </div>
        <pre
          data-testid="starter-code-pre"
          className="max-h-[32rem] overflow-x-auto overflow-y-auto p-4 text-xs leading-relaxed text-[var(--code-text)]"
        >
          {highlightedHtml !== null ? (
            <code
              className={`hljs language-${meta.hljsLang} block whitespace-pre font-mono`}
              dangerouslySetInnerHTML={{ __html: highlightedHtml }}
            />
          ) : (
            <code className="block whitespace-pre font-mono">{sourceCode}</code>
          )}
        </pre>
      </div>

      <div
        role="note"
        className="flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/60 px-3 py-2.5 text-xs text-[var(--text-muted)]"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--primary)]" aria-hidden="true" />
        <p>
          Chức năng chạy thử và nộp bài chấm tự động chưa được bật ở phiên bản này. Hiện tại bạn có thể đọc đề, xem ví dụ và sao chép mã khởi tạo cho {meta.label}.
        </p>
      </div>
    </div>
  );
}
