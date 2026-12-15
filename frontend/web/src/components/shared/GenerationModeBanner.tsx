import { AlertTriangle, Ban, FileSearch, Info, Sparkles } from "lucide-react";
import { getGenerationErrorMessage } from "@/api/errors";
import { Badge } from "@/components/ui/Badge";
import type { GenerationErrorCode, GenerationMode } from "@/types/api";

export function GenerationModeBanner({
  mode,
  errorCode,
  isSafe = true,
}: {
  mode: GenerationMode | null | undefined;
  errorCode?: GenerationErrorCode | null;
  isSafe?: boolean;
}) {
  const errorMsg = getGenerationErrorMessage(errorCode);

  if (!isSafe) {
    return (
      <div
        role="status"
        className="mb-2 flex items-start gap-2 rounded-lg border border-[var(--danger-border)] bg-[var(--danger-bg)] px-3 py-2 text-xs text-[var(--danger-text)]"
      >
        <Ban className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <span className="font-semibold">Cảnh báo an toàn nội dung:</span> Câu hỏi hoặc phản hồi kích hoạt kiểm tra an toàn.
        </div>
      </div>
    );
  }

  if (mode === "llm") {
    return (
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <Badge variant="info">
          <Sparkles className="h-3 w-3" aria-hidden="true" />
          <span>Tổng hợp LLM có trích dẫn</span>
        </Badge>
        {errorMsg && <span className="text-xs text-[var(--warning-text)]">{errorMsg}</span>}
      </div>
    );
  }

  if (mode === "extractive") {
    return (
      <div
        role="status"
        className="mb-2 flex items-start gap-2 rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2 text-xs text-[var(--warning-text)]"
      >
        <FileSearch className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <span className="font-semibold">Chế độ trích xuất trực tiếp (Extractive Fallback):</span>{" "}
          Hiển thị nguyên văn đoạn tài liệu có nguồn, không phải câu trả lời tổng hợp đầy đủ từ LLM.
          {errorMsg && <span className="mt-0.5 block opacity-90">Lý do: {errorMsg}</span>}
        </div>
      </div>
    );
  }

  if (mode === "abstained") {
    return (
      <div
        role="status"
        className="mb-2 flex items-start gap-2 rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2 text-xs text-[var(--warning-text)]"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <span className="font-semibold">Hệ thống từ chối trả lời (Abstained):</span>{" "}
          Tài liệu hiện tại không chứa đủ bằng chứng đáng tin cậy cho yêu cầu này.
        </div>
      </div>
    );
  }

  if (mode === "unavailable") {
    return (
      <div
        role="status"
        className="mb-2 flex items-start gap-2 rounded-lg border border-[var(--danger-border)] bg-[var(--danger-bg)] px-3 py-2 text-xs text-[var(--danger-text)]"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <span className="font-semibold">Không thể sinh nội dung (Unavailable):</span>{" "}
          {errorMsg || "Nhà cung cấp LLM không khả dụng hoặc kết quả không đạt kiểm chứng."}
        </div>
      </div>
    );
  }

  if (mode === "conversational") {
    return (
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <Badge variant="outline">
          <Info className="h-3 w-3" aria-hidden="true" />
          <span>Trao đổi hội thoại</span>
        </Badge>
      </div>
    );
  }

  if (mode === "clarification") {
    return (
      <div
        role="status"
        className="mb-2 flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2 text-xs text-[var(--text-muted)]"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <span className="font-semibold text-[var(--text)]">Cần làm rõ câu hỏi:</span>{" "}
          Vui lòng nêu rõ thuật toán hoặc cấu trúc dữ liệu để hệ thống tra cứu chính xác trong tài liệu.
        </div>
      </div>
    );
  }

  // Missing or unexpected generation_mode
  return (
    <div
      role="status"
      className="mb-2 flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2 text-xs text-[var(--text-muted)]"
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div>
        <span>
          Chế độ phản hồi: <code className="font-mono">{mode ?? "không xác định"}</code>
        </span>
        {errorMsg && <span className="ml-2">· {errorMsg}</span>}
      </div>
    </div>
  );
}
