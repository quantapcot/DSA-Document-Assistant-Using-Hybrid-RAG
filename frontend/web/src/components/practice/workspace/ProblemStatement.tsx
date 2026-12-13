import { ExampleCaseList } from "@/components/practice/ExampleCaseList";
import { MarkdownContent } from "@/components/shared/MarkdownContent";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import type { ProblemDetail } from "@/types/practice";

export function ProblemStatement({ problem }: { problem: ProblemDetail }) {
  const sections = [
    { label: "Đề bài", text: problem.description_md },
    { label: "Định dạng đầu vào", text: problem.input_md },
    { label: "Định dạng đầu ra", text: problem.output_md },
    { label: "Ràng buộc", text: problem.constraints_md },
  ];
  return (
    <div className="min-w-0 space-y-4">
      <Card>
        <CardHeader><CardTitle>Mô tả bài toán</CardTitle></CardHeader>
        <CardContent className="space-y-5">
          {sections.map(({ label, text }, index) => (
            <section key={label} aria-label={label} className={index ? "space-y-2 border-t border-[var(--border)] pt-4" : undefined}>
              {index > 0 && <h2 className="text-sm font-semibold text-[var(--text)]">{label}</h2>}
              <MarkdownContent content={text} />
            </section>
          ))}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Ví dụ công khai ({problem.examples.length})</CardTitle>
          <CardDescription>Dữ liệu mẫu qua luồng chuẩn (stdin/stdout) kèm giải thích.</CardDescription>
        </CardHeader>
        <CardContent><ExampleCaseList examples={problem.examples} /></CardContent>
      </Card>
    </div>
  );
}
