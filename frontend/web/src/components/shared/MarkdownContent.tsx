import { Check, Copy } from "lucide-react";
import katex from "katex";
import { useState, type ReactNode } from "react";
import ReactMarkdown, { defaultUrlTransform } from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import rehypeKatex from "rehype-katex";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import { cn } from "@/lib/utils";

const SANITIZE_SCHEMA = {
  ...defaultSchema,
  tagNames: [
    ...(defaultSchema.tagNames || []),
    "math",
    "semantics",
    "mrow",
    "mi",
    "mo",
    "mn",
    "msup",
    "msub",
    "msubsup",
    "mfrac",
    "msqrt",
    "mroot",
    "mtable",
    "mtr",
    "mtd",
    "mtext",
    "mspace",
    "munder",
    "mover",
    "munderover",
    "annotation",
    "span",
    "div",
    "svg",
    "path",
    "line",
    "rect",
    "g",
  ],
  attributes: {
    ...defaultSchema.attributes,
    "*": [...(defaultSchema.attributes?.["*"] || []), "className", "ariaHidden"],
    span: ["className", "style", "ariaHidden"],
    div: ["className", "style"],
    code: ["className"],
    pre: ["className"],
    math: ["xmlns", "display"],
    annotation: ["encoding"],
    svg: ["xmlns", "width", "height", "viewBox", "preserveAspectRatio"],
    path: ["d"],
  },
};

export function CodeBlock({
  code,
  language,
  className,
}: {
  code: string;
  language?: string;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard unavailable
    }
  };

  return (
    <div className={cn("my-3 overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--code-bg)]", className)}>
      <div className="flex items-center justify-between border-b border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-muted)]">
        <span className="font-mono uppercase">{language || "code"}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 rounded px-2 py-0.5 hover:bg-[var(--surface)] hover:text-[var(--text)] cursor-pointer"
          aria-label="Sao chép đoạn mã"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
          <span>{copied ? "Đã chép" : "Sao chép"}</span>
        </button>
      </div>
      <pre className="overflow-x-auto p-3 text-xs leading-relaxed text-[var(--code-text)]">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export function MathBlock({ expression, displayMode = false }: { expression: string; displayMode?: boolean }) {
  const html = katex.renderToString(expression, {
    displayMode,
    throwOnError: false,
    strict: false,
  });
  return (
    <span
      className={displayMode ? "my-2 block overflow-x-auto" : "inline-block align-middle"}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

function extractText(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractText).join("");
  if (node && typeof node === "object" && "props" in node) {
    return extractText((node as { props?: { children?: ReactNode } }).props?.children);
  }
  return "";
}

function MarkdownPre({ children }: { children?: ReactNode }) {
  const [copied, setCopied] = useState(false);
  const first = Array.isArray(children) ? children[0] : children;
  const codeClass =
    first && typeof first === "object" && "props" in first
      ? String((first as { props?: { className?: string } }).props?.className || "")
      : "";
  const langMatch = codeClass.match(/language-([a-zA-Z0-9_+-]+)/);
  const rawCode = extractText(children).replace(/\n$/, "");

  return (
    <div className="my-2.5 overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--code-bg)]">
      <div className="flex items-center justify-between border-b border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-muted)]">
        <span className="font-mono uppercase">{langMatch?.[1] || "code"}</span>
        <button
          type="button"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(rawCode);
              setCopied(true);
              window.setTimeout(() => setCopied(false), 1800);
            } catch {
              // Ignore clipboard errors
            }
          }}
          className="inline-flex items-center gap-1 rounded px-2 py-0.5 hover:bg-[var(--surface)] hover:text-[var(--text)] cursor-pointer"
          aria-label="Sao chép đoạn mã"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
          <span>{copied ? "Đã chép" : "Sao chép"}</span>
        </button>
      </div>
      <pre className="overflow-x-auto p-3 text-xs leading-relaxed text-[var(--code-text)]">
        {children}
      </pre>
    </div>
  );
}

export function MarkdownContent({ content, className }: { content: string; className?: string }) {
  return (
    <div className={cn("prose-dsa space-y-2.5 text-sm leading-relaxed break-words", className)}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[
          [rehypeKatex, { strict: false, throwOnError: false }],
          rehypeHighlight,
          [rehypeSanitize, SANITIZE_SCHEMA],
        ]}
        urlTransform={(url) => defaultUrlTransform(url)}
        components={{
          h1: ({ children }) => <h1 className="mt-3 text-lg font-bold">{children}</h1>,
          h2: ({ children }) => <h2 className="mt-3 text-base font-bold">{children}</h2>,
          h3: ({ children }) => <h3 className="mt-2.5 text-sm font-semibold">{children}</h3>,
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          ul: ({ children }) => <ul className="list-disc space-y-1 pl-5">{children}</ul>,
          ol: ({ children }) => <ol className="list-decimal space-y-1 pl-5">{children}</ol>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-[var(--primary)] pl-3 italic text-[var(--text-muted)]">
              {children}
            </blockquote>
          ),
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-[var(--primary)] underline underline-offset-2"
            >
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div className="my-2 overflow-x-auto rounded-lg border border-[var(--border)]">
              <table className="w-full border-collapse text-left text-xs">{children}</table>
            </div>
          ),
          th: ({ children }) => (
            <th className="border-b border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2 font-semibold">
              {children}
            </th>
          ),
          td: ({ children }) => <td className="border-t border-[var(--border)] px-3 py-2">{children}</td>,
          pre: ({ children }) => <MarkdownPre>{children}</MarkdownPre>,
          code: ({ className: codeCls, children, ...props }) => {
            const isBlock = Boolean(codeCls && (codeCls.includes("language-") || codeCls.includes("hljs")));
            if (isBlock) {
              return (
                <code className={cn("font-mono text-xs", codeCls)} {...props}>
                  {children}
                </code>
              );
            }
            return (
              <code
                className="rounded bg-[var(--code-bg)] px-1.5 py-0.5 font-mono text-[0.85em] text-[var(--code-text)]"
                {...props}
              >
                {children}
              </code>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
