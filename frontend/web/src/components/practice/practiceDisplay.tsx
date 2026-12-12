import { Badge } from "@/components/ui/Badge";
import type { Difficulty, StarterCode, SupportedLanguage } from "@/types/practice";

export const DIFFICULTY_META: Record<
  Difficulty,
  { label: string; variant: "success" | "warning" | "danger" }
> = {
  easy: { label: "Dễ", variant: "success" },
  medium: { label: "Trung bình", variant: "warning" },
  hard: { label: "Khó", variant: "danger" },
};

export const LANGUAGE_META: Record<
  SupportedLanguage,
  { label: string; editorLanguage: "python" | "cpp" }
> = {
  python3: { label: "Python 3", editorLanguage: "python" },
  cpp17: { label: "C++17", editorLanguage: "cpp" },
  cpp20: { label: "C++20", editorLanguage: "cpp" },
  cpp23: { label: "C++23", editorLanguage: "cpp" },
};

export function DifficultyBadge({
  difficulty,
  className,
}: {
  difficulty: Difficulty;
  className?: string;
}) {
  const meta = DIFFICULTY_META[difficulty];
  return (
    <Badge variant={meta.variant} className={className}>
      {meta.label}
    </Badge>
  );
}

export function getDefaultLanguage(languages: StarterCode[]): SupportedLanguage | null {
  if (languages.some((item) => item.language === "cpp17")) {
    return "cpp17";
  }
  return languages[0]?.language ?? null;
}

export function formatCpuLimit(cpuLimitMs: number): string {
  return `${cpuLimitMs} ms`;
}

export function formatMemoryLimit(memoryLimitKib: number): string {
  if (memoryLimitKib >= 1024) {
    const mib = memoryLimitKib / 1024;
    return Number.isInteger(mib) ? `${mib} MB` : `${mib.toFixed(1)} MB`;
  }
  return `${memoryLimitKib} KiB`;
}
