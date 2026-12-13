import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { createPracticeApi } from "@/api/practice";
import { useAuth } from "@/auth/context";
import { LANGUAGE_META } from "@/components/practice/practiceDisplay";
import { Button } from "@/components/ui/Button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import type { PublicExample } from "@/types/practice";
import type { ExecutionStatus, Verdict } from "@/types/practiceWorkspace";
import type { DraftScope } from "./practiceDraft";
import { submissionHistoryKey, type useWorkspaceExecution } from "./useWorkspaceExecution";

type ExecutionView = ReturnType<typeof useWorkspaceExecution>["view"];
const statuses: Record<ExecutionStatus, string> = {
  queued: "Đang chờ", running: "Đang chấm", completed: "Đã chấm xong", failed: "Không thể hoàn tất",
};
const verdicts: Record<Verdict, string> = {
  accepted: "Đạt", wrong_answer: "Sai kết quả", compilation_error: "Lỗi biên dịch",
  runtime_error: "Lỗi khi chạy", time_limit_exceeded: "Quá thời gian",
  memory_limit_exceeded: "Vượt bộ nhớ", output_limit_exceeded: "Vượt dung lượng đầu ra",
  resource_limit_exceeded: "Vượt giới hạn tài nguyên", internal_error: "Lỗi hệ thống",
};

export function WorkspaceResults({ examples, scope, execution, canRetry, onRetry }: {
  examples: PublicExample[];
  scope?: DraftScope;
  execution: ExecutionView;
  canRetry: boolean;
  onRetry: () => void;
}) {
  const [position, setPosition] = useState<number | null>(null);
  const [tab, setTab] = useState("examples");
  const showResults = Boolean(execution?.busy || execution?.error);
  useEffect(() => {
    if (showResults) setTab("results");
  }, [showResults]);
  const example = examples.find((item) => item.position === position) ?? examples[0];

  return (
    <section className="h-full min-w-0 overflow-auto rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3">
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label="Testcase và kết quả">
          <TabsTrigger value="examples">Testcase mẫu</TabsTrigger>
          <TabsTrigger value="results">Kết quả</TabsTrigger>
          {scope && <TabsTrigger value="history">Lịch sử nộp</TabsTrigger>}
        </TabsList>
        <TabsContent value="examples" className="mt-3 space-y-2">
          {example ? (
            <>
              <label className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-muted)]">
                Ví dụ công khai
                <select
                  className="rounded border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-[var(--text)]"
                  value={example.position}
                  onChange={(event) => setPosition(Number(event.target.value))}
                >
                  {examples.map((item) => <option key={item.position} value={item.position}>Ví dụ {item.position}</option>)}
                </select>
              </label>
              <div className="grid min-w-0 gap-2 sm:grid-cols-2">
                <SampleValue label="Đầu vào mẫu" value={example.stdin} />
                <SampleValue label="Đầu ra kỳ vọng" value={example.expected_stdout} />
              </div>
            </>
          ) : <p className="text-sm text-[var(--text-muted)]">Chưa có testcase mẫu.</p>}
        </TabsContent>
        <TabsContent value="results" className="mt-3 space-y-2 text-sm">
          {!execution && <p className="text-[var(--text-muted)]">Chưa có kết quả thực thi.</p>}
          {execution && <>
            <p role="status" className="font-medium">
              {execution.kind === "run" ? "Run" : "Submit"} · {execution.status ? statuses[execution.status] :
                execution.busy ? "Đang gửi yêu cầu" : "Yêu cầu gián đoạn"}
              {execution.result?.verdict && ` · ${verdicts[execution.result.verdict]}`}
            </p>
            {execution.error && <p role="alert">{execution.error}</p>}
            {execution.canRetry && <Button type="button" size="sm" variant="outline" disabled={!canRetry}
              onClick={onRetry}>Thử lại yêu cầu</Button>}
            {execution.result && <Metrics runtimeMs={execution.result.runtimeMs} memoryKiB={execution.result.memoryKiB} />}
            {execution.result?.publicTestcases.map((item) => (
              <div key={item.position} className="space-y-1 rounded border border-[var(--border)] p-2">
                <p>Ví dụ {item.position} · {verdicts[item.verdict]}</p>
                <Metrics runtimeMs={item.runtimeMs} memoryKiB={item.memoryKiB} />
                {item.stdout !== null && <SampleValue label="Đầu ra thực tế" value={item.stdout} />}
              </div>
            ))}
          </>}
        </TabsContent>
        {scope && <TabsContent value="history" className="mt-3">
          {tab === "history" && <SubmissionHistoryPanel scope={scope} />}
        </TabsContent>}
      </Tabs>
    </section>
  );
}

function Metrics({ runtimeMs, memoryKiB }: { runtimeMs: number | null; memoryKiB: number | null }) {
  if (runtimeMs === null && memoryKiB === null) return null;
  return <p className="text-xs text-[var(--text-muted)]">
    {[runtimeMs === null ? null : `${runtimeMs} ms`, memoryKiB === null ? null : `${memoryKiB} KiB`]
      .filter((value) => value !== null).join(" · ")}
  </p>;
}

function SubmissionHistoryPanel({ scope }: { scope: DraftScope }) {
  const { auth } = useAuth();
  const api = useMemo(() => createPracticeApi(auth), [auth]);
  const [pages, setPages] = useState<readonly (string | null)[]>([null]);
  const cursor = pages[pages.length - 1];
  const history = useQuery({
    queryKey: [...submissionHistoryKey(scope), cursor],
    queryFn: ({ signal }) => api.getSubmissionHistory(scope.problemId, cursor, signal),
    retry: false,
    refetchInterval: (query) => query.state.data?.items.some(({ status }) =>
      status === "queued" || status === "running") ? 5000 : false,
  });
  const next = history.data?.nextCursor;
  return <div className="space-y-2 text-sm">
    {history.isPending && <p role="status">Đang tải lịch sử nộp…</p>}
    {history.isError && <div className="space-y-1">
      <p role="alert">Không thể tải lịch sử nộp.</p>
      <Button type="button" size="sm" variant="outline" onClick={() => void history.refetch()}>Tải lại</Button>
    </div>}
    {history.data?.items.length === 0 && <p>Chưa có bài nộp cho bài tập này.</p>}
    {history.data && <ul className="space-y-2">
      {history.data.items.map((item) => <li key={item.id} className="rounded border border-[var(--border)] p-2">
        <div className="flex flex-wrap gap-x-2">
          <span>{LANGUAGE_META[item.language].label}</span>
          <span>{item.verdict ? verdicts[item.verdict] : statuses[item.status]}</span>
          <time dateTime={item.acceptedAt} className="text-[var(--text-muted)]">
            {new Date(item.acceptedAt).toLocaleString("vi-VN")}
          </time>
        </div>
        <Metrics runtimeMs={item.runtimeMs} memoryKiB={item.memoryKiB} />
      </li>)}
    </ul>}
    {(pages.length > 1 || next) && <div className="flex gap-2">
      <Button type="button" size="sm" variant="outline" disabled={pages.length === 1}
        onClick={() => setPages((previous) => previous.length > 1 ? previous.slice(0, -1) : previous)}>
        Trang trước
      </Button>
      <Button type="button" size="sm" variant="outline" disabled={!next}
        onClick={() => { if (next) setPages((previous) => previous.includes(next) ? previous : [...previous, next]); }}>
        Trang sau
      </Button>
    </div>}
  </div>;
}

function SampleValue({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 space-y-1">
      <p className="text-xs text-[var(--text-muted)]">{label}</p>
      <pre className="max-h-28 overflow-auto rounded bg-[var(--surface-muted)] p-2 text-xs">{value || "(Rỗng)"}</pre>
    </div>
  );
}
