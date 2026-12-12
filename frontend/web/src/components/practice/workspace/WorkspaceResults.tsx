import { useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import type { PublicExample } from "@/types/practice";

export function WorkspaceResults({ examples }: { examples: PublicExample[] }) {
  const [position, setPosition] = useState<number | null>(null);
  const example = examples.find((item) => item.position === position) ?? examples[0];

  return (
    <section className="h-full min-w-0 overflow-auto rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3">
      <Tabs defaultValue="examples">
        <TabsList aria-label="Testcase và kết quả">
          <TabsTrigger value="examples">Testcase mẫu</TabsTrigger>
          <TabsTrigger value="results">Kết quả</TabsTrigger>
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
        <TabsContent value="results" className="text-sm text-[var(--text-muted)]">
          Chưa có kết quả thực thi.
        </TabsContent>
      </Tabs>
    </section>
  );
}

function SampleValue({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 space-y-1">
      <p className="text-xs text-[var(--text-muted)]">{label}</p>
      <pre className="max-h-28 overflow-auto rounded bg-[var(--surface-muted)] p-2 text-xs">{value || "(Rỗng)"}</pre>
    </div>
  );
}
