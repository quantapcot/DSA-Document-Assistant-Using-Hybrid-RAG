import { Component, Suspense, lazy, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode, type Ref } from "react";
import { Group, Panel, Separator } from "react-resizable-panels";
import { useAuth } from "@/auth/context";
import { getDefaultLanguage } from "@/components/practice/practiceDisplay";
import { ErrorBanner } from "@/components/shared/EmptyAndError";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { useTheme } from "@/session/ThemeContext";
import { useToast } from "@/session/ToastContext";
import type { ProblemDetail, StarterCode, SupportedLanguage } from "@/types/practice";
import type { ExecutionKind, ExecutionResult, TutorWorkspaceContext, WorkspaceHandle } from "@/types/practiceWorkspace";
import { draftKey, readPracticeDraft, storePracticeDraft, type DraftScope, type DraftStatus } from "./practiceDraft";
import { ProblemStatement } from "./ProblemStatement";
import { WorkspaceResults } from "./WorkspaceResults";
import { WorkspaceToolbar } from "./WorkspaceToolbar";
import { useWorkspaceExecution } from "./useWorkspaceExecution";

const WorkspaceEditor = lazy(() => import("./WorkspaceEditor"));
const desktopQuery = "(min-width: 1024px)";
const separatorClass = "shrink-0 rounded bg-[var(--border)] hover:bg-[var(--primary)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]";

function subscribeViewport(listener: () => void) {
  const media = window.matchMedia?.(desktopQuery);
  media?.addEventListener("change", listener);
  return () => media?.removeEventListener("change", listener);
}

function isDesktop() {
  return window.matchMedia?.(desktopQuery).matches ?? false;
}

const draftStatusLabels: Record<DraftStatus, string> = {
  starter: "Đang dùng mã khởi tạo",
  saved: "Đã lưu nháp trên thiết bị",
  unavailable: "Không lưu được trên thiết bị. Bản nháp chỉ được giữ trong phiên hiện tại.",
};

class EditorErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? (
      <ErrorBanner
        title="Không tải được trình soạn thảo"
        message="Tải lại trang để thử lại."
        retryLabel="Tải lại trang"
        onRetry={() => window.location.reload()}
      />
    ) : this.props.children;
  }
}

export function CodingWorkspace({ accountId, problem, ref }: {
  accountId: string;
  problem: ProblemDetail;
  ref?: Ref<WorkspaceHandle>;
}) {
  const desktop = useSyncExternalStore(subscribeViewport, isDesktop, () => false);
  const [selection, setSelection] = useState<SupportedLanguage | null>(null);
  const [fontSize, setFontSize] = useState(14);
  const [maximized, setMaximized] = useState(false);
  const selectedLanguage = selection ?? getDefaultLanguage(problem.languages);
  const starter = problem.languages.find((item) => item.language === selectedLanguage) ?? problem.languages[0];
  const scope = starter && { accountId, problemId: problem.id, versionId: problem.version_id, language: starter.language };

  const execution = useWorkspaceExecution(problem, scope);
  const statement = <ProblemStatement problem={problem} />;
  const results = <WorkspaceResults key={scope && draftKey(scope)} examples={problem.examples} scope={scope}
    execution={execution.view} canRetry={execution.canRetryNow} onRetry={execution.retry} />;
  const editor = starter && scope ? (
    <DraftPane
      key={draftKey(scope)}
      ref={ref}
      problem={problem}
      scope={scope}
      starter={starter}
      fontSize={fontSize}
      maximized={maximized}
      executionEnabled={execution.ready && !execution.view?.busy && !execution.view?.canRetry}
      executionNote={execution.view?.busy ? "Đang theo dõi bài chạy hoặc bài nộp…" :
        execution.view?.canRetry ? "Xem mục Kết quả để thử lại yêu cầu đang theo dõi." :
        execution.checking ? "Đang kiểm tra dịch vụ chấm…" :
        execution.ready ? undefined : "Chạy thử và nộp bài hiện chưa khả dụng."}
      onExecute={execution.start}
      executionResultFor={execution.resultFor}
      onFontSize={setFontSize}
      onLanguage={(value) => {
        const next = problem.languages.find((item) => item.language === value);
        if (next) setSelection(next.language);
      }}
      onMaximize={() => setMaximized((current) => !current)}
      onRestore={() => setMaximized(false)}
    />
  ) : (
    <section className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
      <p className="text-sm text-[var(--text-muted)]">Bài tập này chưa có mã khởi tạo.</p>
    </section>
  );

  return desktop ? (
    <Group orientation="horizontal" className="h-[max(34rem,calc(100dvh_-_13rem))] gap-2">
      <Panel id="statement" defaultSize="45%" minSize="28%" className="min-w-0">
        <div className="h-full overflow-auto pr-1" data-testid="workspace-statement-pane">{statement}</div>
      </Panel>
      <Separator aria-label="Điều chỉnh độ rộng đề bài và trình soạn thảo" className={`w-1.5 ${separatorClass}`} />
      <Panel id="coding" defaultSize="55%" minSize="34%" className="min-w-0">
        <Group orientation="vertical" className="h-full gap-2">
          <Panel id="editor" defaultSize="68%" minSize="42%" className="min-w-0">
            {editor}
          </Panel>
          <Separator aria-label="Điều chỉnh độ cao trình soạn thảo và testcase" className={`h-1.5 ${separatorClass}`} />
          <Panel id="results" defaultSize="32%" minSize="18%" className="min-w-0">
            {results}
          </Panel>
        </Group>
      </Panel>
    </Group>
  ) : (
    <div className="min-w-0 space-y-4">
      {statement}
      <div className="h-[min(38rem,72dvh)] min-h-96">{editor}</div>
      {results}
    </div>
  );
}

function DraftPane({
  problem, scope, starter, fontSize, maximized, executionEnabled, executionNote,
  onExecute, executionResultFor, onFontSize, onLanguage, onMaximize, onRestore, ref,
}: {
  problem: ProblemDetail;
  scope: DraftScope;
  starter: StarterCode;
  fontSize: number;
  maximized: boolean;
  executionEnabled: boolean;
  executionNote?: string;
  onExecute: (kind: ExecutionKind, source: string) => void;
  executionResultFor: (source: string) => ExecutionResult | undefined;
  onFontSize: (size: number) => void;
  onLanguage: (value: string) => void;
  onMaximize: () => void;
  onRestore: () => void;
  ref?: Ref<WorkspaceHandle>;
}) {
  const { auth } = useAuth();
  const { theme } = useTheme();
  const { pushToast } = useToast();
  const [draft, setDraft] = useState(() => readPracticeDraft(scope, starter.source_code));
  const latestCode = useRef(draft.code);
  const attached = useRef(false);
  const generation = useRef(0);
  const [editorGeneration, setEditorGeneration] = useState(0);
  const [resetOpen, setResetOpen] = useState(false);

  useLayoutEffect(() => {
    attached.current = true;
    return () => { attached.current = false; };
  }, []);

  function canWrite() {
    return attached.current && auth.getSnapshot().user?.id === scope.accountId;
  }

  function changeCode(code: string) {
    // Ignore notifications from a detached editor, a signed-out account or the pre-reset model.
    if (!canWrite() || editorGeneration !== generation.current || latestCode.current === code) return;
    latestCode.current = code;
    setDraft({ code, status: storePracticeDraft(scope, code) });
  }

  function resetCode() {
    if (!canWrite()) return;
    generation.current += 1;
    latestCode.current = starter.source_code;
    setDraft({ code: starter.source_code, status: storePracticeDraft(scope, null) });
    setEditorGeneration(generation.current);
    setResetOpen(false);
  }

  useImperativeHandle(ref, () => ({
    getTutorContext(): TutorWorkspaceContext | null {
      if (!canWrite()) return null;
      const { title, slug, description_md, input_md, output_md, constraints_md,
        examples, difficulty, topics, cpu_limit_ms, memory_limit_kib } = problem;
      const executionResult = executionResultFor(latestCode.current);
      return {
        problemId: scope.problemId,
        problemVersionId: scope.versionId,
        language: scope.language,
        sourceCode: latestCode.current,
        ...(executionResult ? { executionResult } : {}),
        problem: { title, slug, description_md, input_md, output_md, constraints_md,
          examples, difficulty, topics, cpu_limit_ms, memory_limit_kib },
      };
    },
  }));

  useEffect(() => {
    if (!maximized) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const exitOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !resetOpen) onRestore();
    };
    document.addEventListener("keydown", exitOnEscape);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", exitOnEscape);
    };
  }, [maximized, onRestore, resetOpen]);

  async function copyStarter() {
    try {
      await navigator.clipboard.writeText(starter.source_code);
      if (canWrite()) pushToast({ variant: "success", title: "Đã chép mã khởi tạo" });
    } catch {
      if (canWrite()) pushToast({ variant: "error", title: "Không thể sao chép mã khởi tạo" });
    }
  }

  return (
    <section
      aria-label="Không gian soạn mã"
      data-maximized={maximized}
      className={`flex min-w-0 flex-col overflow-hidden border border-[var(--border)] bg-[var(--surface)] ${maximized ? "fixed inset-0 z-[45]" : "h-full rounded-xl"}`}
    >
      <WorkspaceToolbar
        languages={problem.languages}
        language={starter.language}
        fontSize={fontSize}
        maximized={maximized}
        onLanguage={onLanguage}
        onFontSize={onFontSize}
        onMaximize={onMaximize}
        onCopy={() => void copyStarter()}
        onReset={() => setResetOpen(true)}
        executionEnabled={executionEnabled}
        executionNote={executionNote}
        onExecute={(kind) => { if (canWrite()) onExecute(kind, latestCode.current); }}
      />
      <div className="min-h-0 min-w-0 flex-1">
        <EditorErrorBoundary>
          <Suspense fallback={<p role="status" className="p-4 text-sm text-[var(--text-muted)]">Đang tải trình soạn thảo…</p>}>
            <WorkspaceEditor
              key={editorGeneration}
              modelPath={`inmemory://practice/${encodeURIComponent(draftKey(scope))}/${editorGeneration}`}
              code={draft.code}
              language={starter.language}
              theme={theme}
              fontSize={fontSize}
              onChange={changeCode}
            />
          </Suspense>
        </EditorErrorBoundary>
      </div>
      <p role="status" className="border-t border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-muted)]">
        {draftStatusLabels[draft.status]}
      </p>
      <ConfirmDialog
        open={resetOpen}
        onOpenChange={setResetOpen}
        title="Khôi phục mã khởi tạo?"
        description="Thao tác này thay thế bản nháp của ngôn ngữ đang mở bằng mã khởi tạo của bài tập."
        confirmLabel="Khôi phục mã"
        onConfirm={resetCode}
      />
    </section>
  );
}
