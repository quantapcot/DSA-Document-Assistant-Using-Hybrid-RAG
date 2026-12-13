import { BookOpen, ChevronDown, ChevronUp, FileText } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import type { Citation, ConceptSource } from "@/types/api";

export interface CitationItemData {
  label?: number | null;
  filename: string;
  page?: number | null;
  section?: string | null;
  snippet?: string;
}

export function CitationCard({
  citation,
  fallbackLabel,
}: {
  citation: CitationItemData;
  fallbackLabel?: number;
}) {
  const label = citation.label ?? fallbackLabel;
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        {label !== undefined && label !== null && (
          <Badge variant="info" className="font-mono">
            [{label}]
          </Badge>
        )}
        <span className="inline-flex items-center gap-1.5 font-medium text-[var(--text)]">
          <FileText className="h-3.5 w-3.5 text-[var(--text-muted)]" aria-hidden="true" />
          <span className="break-all">{citation.filename}</span>
        </span>
        {typeof citation.page === "number" && citation.page > 0 && (
          <span className="text-xs text-[var(--text-muted)]">· Trang {citation.page}</span>
        )}
      </div>
      {citation.section && (
        <p className="mt-1 text-xs font-medium text-[var(--text-muted)]">Mục: {citation.section}</p>
      )}
      {citation.snippet && (
        <blockquote className="mt-2 border-l-2 border-[var(--border-strong)] pl-3 text-xs leading-relaxed text-[var(--text-muted)]">
          {citation.snippet}
        </blockquote>
      )}
    </div>
  );
}

export function CitationList({
  citations,
  title = "Nguồn minh chứng",
  defaultOpen = false,
}: {
  citations: Array<Citation | ConceptSource | CitationItemData>;
  title?: string;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);

  if (!citations || citations.length === 0) return null;

  return (
    <div className="mt-3 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/60">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs font-medium text-[var(--text)] hover:bg-[var(--surface-muted)] rounded-lg cursor-pointer"
      >
        <span className="inline-flex items-center gap-1.5">
          <BookOpen className="h-3.5 w-3.5 text-[var(--primary)]" aria-hidden="true" />
          <span>
            {title} ({citations.length})
          </span>
        </span>
        {open ? <ChevronUp className="h-4 w-4" aria-hidden="true" /> : <ChevronDown className="h-4 w-4" aria-hidden="true" />}
      </button>
      {open && (
        <div className="space-y-2 border-t border-[var(--border)] p-3">
          {citations.map((item, idx) => (
            <CitationCard
              key={`${item.filename}-${item.page}-${idx}`}
              citation={item}
              fallbackLabel={"label" in item ? (item.label ?? idx + 1) : idx + 1}
            />
          ))}
        </div>
      )}
    </div>
  );
}
