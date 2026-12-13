import { asRecord } from "@/auth/types";
import { SUPPORTED_LANGUAGES, type SupportedLanguage } from "@/types/practice";
import type {
  ExecutionAccepted, ExecutionCapabilities, ExecutionResult, ExecutionStatus, ExecutionSummary,
  PublicTestcaseResult, SubmissionHistory, Verdict,
} from "@/types/practiceWorkspace";

const statuses: readonly ExecutionStatus[] = ["queued", "running", "completed", "failed"];
const verdicts: readonly Verdict[] = [
  "accepted", "wrong_answer", "compilation_error", "runtime_error", "time_limit_exceeded",
  "memory_limit_exceeded", "output_limit_exceeded", "resource_limit_exceeded", "internal_error",
];

function oneOf<T extends string>(values: readonly T[], value: unknown): value is T {
  return typeof value === "string" && (values as readonly string[]).includes(value);
}

function isId(value: unknown): value is string {
  return typeof value === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(value);
}

function isMetric(value: unknown): value is number | null {
  return value === null || (typeof value === "number" && Number.isSafeInteger(value) && value >= 0);
}

export function parseCapabilities(value: unknown): ExecutionCapabilities | null {
  const { ready, languages } = asRecord(value);
  if (typeof ready !== "boolean" || !Array.isArray(languages)) return null;
  const profiles = languages.filter((item): item is SupportedLanguage => oneOf(SUPPORTED_LANGUAGES, item));
  return { ready, languages: profiles };
}

export function parseAccepted(value: unknown): ExecutionAccepted | null {
  const { id, status } = asRecord(value);
  return isId(id) && oneOf(statuses, status) ? { id, status } : null;
}

function parseSummary(value: unknown): ExecutionSummary | null {
  const accepted = parseAccepted(value);
  const { language, acceptedAt, verdict, runtimeMs, memoryKiB } = asRecord(value);
  if (!accepted || !oneOf(SUPPORTED_LANGUAGES, language) || typeof acceptedAt !== "string" ||
      Number.isNaN(Date.parse(acceptedAt)) || (verdict !== null && !oneOf(verdicts, verdict)) ||
      !isMetric(runtimeMs) || !isMetric(memoryKiB)) return null;
  return { ...accepted, language, acceptedAt, verdict, runtimeMs, memoryKiB };
}

export function parseExecution(value: unknown): ExecutionResult | null {
  const summary = parseSummary(value);
  const { problemId, problemVersionId, kind, publicTestcases } = asRecord(value);
  if (!summary || !isId(problemId) || !isId(problemVersionId) ||
      (kind !== "run" && kind !== "submit") || !Array.isArray(publicTestcases)) return null;
  const cases: PublicTestcaseResult[] = [];
  for (const raw of publicTestcases) {
    const { position, verdict, stdout, runtimeMs, memoryKiB } = asRecord(raw);
    if (typeof position !== "number" || !Number.isSafeInteger(position) || position < 1 ||
        !oneOf(verdicts, verdict) || (stdout !== null && typeof stdout !== "string") ||
        !isMetric(runtimeMs) || !isMetric(memoryKiB)) return null;
    cases.push({ position, verdict, stdout, runtimeMs, memoryKiB });
  }
  return { ...summary, problemId, problemVersionId, kind, publicTestcases: cases };
}

export function parseHistory(value: unknown): SubmissionHistory | null {
  const { items, nextCursor } = asRecord(value);
  if (!Array.isArray(items) || (nextCursor !== null &&
      (typeof nextCursor !== "string" || !/^[A-Za-z0-9_-]{32}$/.test(nextCursor)))) return null;
  const summaries = [];
  for (const item of items) {
    const summary = parseSummary(item);
    if (!summary) return null;
    summaries.push(summary);
  }
  return { items: summaries, nextCursor };
}
