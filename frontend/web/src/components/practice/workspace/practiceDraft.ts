import type { SupportedLanguage } from "@/types/practice";

export interface DraftScope {
  accountId: string;
  problemId: string;
  versionId: string;
  language: SupportedLanguage;
}

export type DraftStatus = "starter" | "saved" | "unavailable";

export function draftKey(scope: DraftScope): string {
  const parts = [scope.accountId, scope.problemId, scope.versionId, scope.language];
  return ["dsa:practice:draft:v1", ...parts.map(encodeURIComponent)].join(":");
}

const fallback = new Map<string, Map<string, string | null>>();

export function clearDraftFallback(accountId: string): void {
  fallback.delete(accountId);
}

export function readPracticeDraft(scope: DraftScope, starter: string): { code: string; status: DraftStatus } {
  const key = draftKey(scope);
  const pending = fallback.get(scope.accountId)?.get(key);
  if (pending !== undefined) {
    return { code: pending ?? starter, status: "unavailable" };
  }
  try {
    const saved = window.localStorage.getItem(key);
    return saved === null ? { code: starter, status: "starter" } : { code: saved, status: "saved" };
  } catch {
    return { code: starter, status: "unavailable" };
  }
}

/** null represents a reset, including a reset whose storage removal could not complete. */
export function storePracticeDraft(scope: DraftScope, code: string | null): DraftStatus {
  const key = draftKey(scope);
  try {
    if (code === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, code);
    fallback.get(scope.accountId)?.delete(key);
    return code === null ? "starter" : "saved";
  } catch {
    const entries = fallback.get(scope.accountId) ?? new Map<string, string | null>();
    entries.set(key, code);
    fallback.set(scope.accountId, entries);
    return "unavailable";
  }
}
