import { describe, expect, it } from "vitest";
import { clearDraftFallback, draftKey, readPracticeDraft, storePracticeDraft, type DraftScope } from "@/components/practice/workspace/practiceDraft";

const scope: DraftScope = { accountId: "a", problemId: "p", versionId: "v", language: "cpp17" };

describe("Practice draft storage", () => {
  it("isolates account, problem, version and language and restores an intentionally blank draft", () => {
    expect(readPracticeDraft(scope, "starter")).toEqual({ code: "starter", status: "starter" });
    expect(storePracticeDraft(scope, "")).toBe("saved");
    expect(readPracticeDraft(scope, "starter")).toEqual({ code: "", status: "saved" });
    const otherScopes: DraftScope[] = [
      { ...scope, accountId: "b" }, { ...scope, problemId: "q" },
      { ...scope, versionId: "v2" }, { ...scope, language: "python3" },
    ];
    expect(new Set([scope, ...otherScopes].map(draftKey)).size).toBe(5);
    for (const other of otherScopes) expect(readPracticeDraft(other, "starter").status).toBe("starter");
    expect(storePracticeDraft(scope, null)).toBe("starter");
    expect(localStorage.getItem(draftKey(scope))).toBeNull();
  });

  it("preserves the in-memory draft and reset when storage fails, then forgets it on account change", () => {
    const descriptor = Object.getOwnPropertyDescriptor(window, "localStorage")!;
    try {
      storePracticeDraft(scope, "previously saved");
      const availableStorage = window.localStorage;
      Object.defineProperty(window, "localStorage", {
        configurable: true,
        value: {
          getItem: (key: string) => availableStorage.getItem(key),
          setItem: () => { throw new DOMException("Quota exceeded", "QuotaExceededError"); },
          removeItem: () => { throw new DOMException("Permission denied", "SecurityError"); },
        },
      });
      expect(storePracticeDraft(scope, "memory only")).toBe("unavailable");
      expect(readPracticeDraft(scope, "starter")).toEqual({ code: "memory only", status: "unavailable" });
      expect(storePracticeDraft(scope, null)).toBe("unavailable");
      expect(readPracticeDraft(scope, "starter")).toEqual({ code: "starter", status: "unavailable" });
      clearDraftFallback(scope.accountId);
      expect(readPracticeDraft(scope, "starter")).toEqual({ code: "previously saved", status: "saved" });
      Object.defineProperty(window, "localStorage", {
        configurable: true,
        get: () => { throw new DOMException("Storage blocked", "SecurityError"); },
      });
      expect(readPracticeDraft(scope, "starter")).toEqual({ code: "starter", status: "unavailable" });
    } finally {
      Object.defineProperty(window, "localStorage", descriptor);
      clearDraftFallback(scope.accountId);
    }
  });

  it("keeps older language drafts intact when saving and resetting an active profile", () => {
    const retiredKeys = ["cpp20", "cpp23"].map((language) => `dsa:practice:draft:v1:a:p:v:${language}`);
    for (const key of retiredKeys) localStorage.setItem(key, "retired draft");
    try {
      storePracticeDraft(scope, "active draft");
      storePracticeDraft(scope, null);
      for (const key of retiredKeys) expect(localStorage.getItem(key)).toBe("retired draft");
    } finally {
      for (const key of retiredKeys) localStorage.removeItem(key);
    }
  });
});
