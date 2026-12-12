import { Copy, Maximize2, Minimize2, RotateCcw } from "lucide-react";
import { LANGUAGE_META } from "@/components/practice/practiceDisplay";
import { Button } from "@/components/ui/Button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import type { StarterCode, SupportedLanguage } from "@/types/practice";

export function WorkspaceToolbar({
  languages, language, fontSize, maximized, onLanguage, onFontSize, onReset, onMaximize, onCopy,
}: {
  languages: StarterCode[];
  language: SupportedLanguage;
  fontSize: number;
  maximized: boolean;
  onLanguage: (language: string) => void;
  onFontSize: (size: number) => void;
  onReset: () => void;
  onMaximize: () => void;
  onCopy: () => void;
}) {
  return (
    <div className="space-y-2 border-b border-[var(--border)] p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Tabs value={language} onValueChange={onLanguage}>
          <TabsList aria-label="Chọn ngôn ngữ lập trình">
            {languages.map((item) => (
              <TabsTrigger key={item.language} value={item.language} className="px-2 text-xs">
                {LANGUAGE_META[item.language].label}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <label className="flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
          Cỡ chữ
          <select
            className="rounded border border-[var(--border)] bg-[var(--surface)] px-1.5 py-1 text-[var(--text)]"
            value={fontSize}
            onChange={(event) => onFontSize(Number(event.target.value))}
          >
            {[12, 14, 16, 18, 20, 22, 24].map((size) => <option key={size} value={size}>{size} px</option>)}
          </select>
        </label>
        <Button type="button" size="sm" variant="ghost" onClick={onCopy} aria-label="Sao chép mã khởi tạo">
          <Copy className="size-3.5" aria-hidden="true" />
          Sao chép starter
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onReset}>
          <RotateCcw className="size-3.5" aria-hidden="true" />
          Khôi phục mã
        </Button>
        <Button type="button" size="sm" variant="outline" onClick={onMaximize} aria-pressed={maximized}>
          {maximized ? <Minimize2 className="size-3.5" aria-hidden="true" /> : <Maximize2 className="size-3.5" aria-hidden="true" />}
          {maximized ? "Thu lại trình soạn thảo" : "Phóng to trình soạn thảo"}
        </Button>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant="secondary" disabled aria-describedby="practice-execution-note">Run</Button>
        <Button type="button" size="sm" disabled aria-describedby="practice-execution-note">Submit</Button>
        <p id="practice-execution-note" role="note" className="text-xs text-[var(--text-muted)]">
          Chạy thử và nộp bài hiện chưa khả dụng.
        </p>
      </div>
    </div>
  );
}
