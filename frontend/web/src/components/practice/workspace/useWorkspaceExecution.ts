import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createPracticeApi, PracticeApiError } from "@/api/practice";
import { useAuth } from "@/auth/context";
import type { ProblemDetail } from "@/types/practice";
import type { ExecutionInput, ExecutionKind, ExecutionResult, ExecutionStatus } from "@/types/practiceWorkspace";
import { draftKey, type DraftScope } from "./practiceDraft";

type Operation = {
  scope: string;
  input: ExecutionInput;
  key: string;
  kind: ExecutionKind;
  id?: string;
};

type View = {
  scope: string;
  kind: ExecutionKind;
  status?: ExecutionStatus;
  result?: ExecutionResult;
  busy: boolean;
  error?: string;
  canRetry?: boolean;
};

const POLL_INTERVAL = 1000;
const POLL_WINDOW = (5 + 3) * 60_000 + 15_000;

export function submissionHistoryKey(scope: Pick<DraftScope, "accountId" | "problemId" | "versionId">) {
  return ["practice", "submissions", scope.accountId, scope.problemId, scope.versionId] as const;
}

function waitForPoll(signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    if (signal.aborted) { resolve(); return; }
    const timer = window.setTimeout(done, POLL_INTERVAL);
    function done() {
      window.clearTimeout(timer);
      signal.removeEventListener("abort", done);
      resolve();
    }
    signal.addEventListener("abort", done, { once: true });
  });
}

function canRetry(error: unknown) {
  return error instanceof PracticeApiError && (error.status === 0 || error.status >= 500);
}

export function useWorkspaceExecution(problem: ProblemDetail, scope: DraftScope | undefined) {
  const { auth } = useAuth();
  const api = useMemo(() => createPracticeApi(auth), [auth]);
  const queryClient = useQueryClient();
  const scopeKey = scope ? draftKey(scope) : "";
  const [view, setView] = useState<View | null>(null);
  const currentScope = useRef("");
  const operation = useRef<Operation | null>(null);
  const request = useRef<AbortController | null>(null);
  const latestResult = useRef<{ scope: string; source: string; result: ExecutionResult } | null>(null);
  const account = scope?.accountId;
  const capabilities = useQuery({
    queryKey: ["practice", "execution-capabilities", account],
    queryFn: ({ signal }) => api.getExecutionCapabilities(signal),
    enabled: Boolean(account),
    refetchInterval: 10_000,
    retry: false,
  });

  useLayoutEffect(() => {
    currentScope.current = scopeKey;
    setView(null);
    return () => {
      currentScope.current = "";
      request.current?.abort();
      request.current = null;
      operation.current = null;
      latestResult.current = null;
    };
  }, [scopeKey]);

  const selected = view?.scope === scopeKey ? view : null;
  const ready = Boolean(scope && !capabilities.isError && capabilities.data?.ready &&
    capabilities.data.languages.includes(scope.language));

  async function follow(active: Operation) {
    if (!scope || request.current || active.scope !== currentScope.current ||
        auth.getSnapshot().user?.id !== scope.accountId) return;
    const controller = new AbortController();
    request.current = controller;
    const current = () => request.current === controller && currentScope.current === active.scope &&
      !controller.signal.aborted && auth.getSnapshot().user?.id === scope.accountId;
    const update = (next: Omit<View, "scope" | "kind">) => {
      if (current()) setView({ ...next, scope: active.scope, kind: active.kind });
    };
    const refreshHistory = () => {
      if (active.kind === "submit") void queryClient.invalidateQueries({ queryKey: submissionHistoryKey(scope) });
    };
    update({ busy: true });
    try {
      if (!active.id) {
        const accepted = await api.createExecution(active.kind, active.input, active.key, controller.signal);
        if (!current()) return;
        active.id = accepted.id;
        update({ busy: true, status: accepted.status });
        refreshHistory();
      }

      const deadline = performance.now() + POLL_WINDOW;
      const publicPositions = new Set(problem.examples.map(({ position }) => position));
      while (current()) {
        if (performance.now() >= deadline) throw new PracticeApiError(0, "timeout", "Chưa nhận được kết quả chấm.");
        const result = await api.getExecution(active.id, controller.signal);
        if (!current()) return;
        if (result.id !== active.id || result.kind !== active.kind || result.problemId !== scope.problemId ||
            result.problemVersionId !== scope.versionId || result.language !== scope.language) {
          throw new PracticeApiError(0, "invalid_response");
        }
        if (result.status === "completed" || result.status === "failed") {
          const filtered = { ...result, publicTestcases: result.publicTestcases.filter(
            ({ position }) => publicPositions.has(position),
          ) };
          latestResult.current = { scope: active.scope, source: active.input.sourceCode, result: filtered };
          operation.current = null;
          update({ busy: false, status: result.status, result: filtered });
          refreshHistory();
          return;
        }
        update({ busy: true, status: result.status });
        await waitForPoll(controller.signal);
      }
    } catch (error) {
      if (!current()) return;
      if (!canRetry(error)) operation.current = null;
      if (error instanceof PracticeApiError && error.code === "execution_unavailable") void capabilities.refetch();
      update({ busy: false, canRetry: canRetry(error), error:
        error instanceof PracticeApiError ? error.message : "Không thể theo dõi yêu cầu thực thi.",
      });
    } finally {
      if (request.current === controller) request.current = null;
    }
  }

  function start(kind: ExecutionKind, sourceCode: string) {
    if (!scope || !ready || operation.current || request.current || currentScope.current !== scopeKey ||
        auth.getSnapshot().user?.id !== scope.accountId) return;
    latestResult.current = null;
    if (new TextEncoder().encode(sourceCode).length > 64 * 1024 || !sourceCode || sourceCode.includes("\0")) {
      setView({ scope: scopeKey, kind, busy: false, error: "Mã nguồn phải có từ 1 đến 65.536 byte UTF-8 và không chứa ký tự NUL." });
      return;
    }
    const active: Operation = {
      scope: scopeKey, input: { problemId: scope.problemId, problemVersionId: scope.versionId,
        language: scope.language, sourceCode }, key: crypto.randomUUID(), kind,
    };
    operation.current = active;
    void follow(active);
  }

  function retry() {
    const active = operation.current;
    if (active && (active.id || ready)) void follow(active);
  }

  function resultFor(sourceCode: string) {
    const latest = latestResult.current;
    return scope && currentScope.current === scopeKey && auth.getSnapshot().user?.id === scope.accountId &&
      latest?.scope === scopeKey && latest.source === sourceCode ? latest.result : undefined;
  }

  return { view: selected, ready, start, retry, resultFor,
    checking: capabilities.isPending && capabilities.fetchStatus === "fetching",
    canRetryNow: Boolean(selected?.canRetry && (operation.current?.id || ready)) };
}
