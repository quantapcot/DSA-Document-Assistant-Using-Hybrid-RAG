import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  HelpCircle,
  Loader2,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient, type UploadStage } from "@/api/client";
import { ApiClientError, isAbortError } from "@/api/errors";
import { MAX_UPLOAD_FILES, validateUploadFile } from "@/api/validation";
import { EmptyState, ErrorBanner } from "@/components/shared/EmptyAndError";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { cn } from "@/lib/utils";
import { useSession } from "@/session/SessionContext";
import { useToast } from "@/session/ToastContext";
import type { DocumentRecord, UploadResponse } from "@/types/api";

interface QueuedFile {
  id: string;
  file: File;
  validationError?: string;
}

interface UploadBatchItemResult {
  filename: string;
  status: "success" | "failed" | "skipped";
  response?: UploadResponse;
  error?: string;
}

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "—";
  return parsed.toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DocumentsPage() {
  const { session, status, sessionEpoch, isEpochCurrent } = useSession();
  const { pushToast } = useToast();
  const queryClient = useQueryClient();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const uploadAbortRef = useRef<AbortController | null>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [selectedQueue, setSelectedQueue] = useState<QueuedFile[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [activeFileName, setActiveFileName] = useState<string | null>(null);
  const [activeStage, setActiveStage] = useState<UploadStage | null>(null);
  const [uploadTransferPct, setUploadTransferPct] = useState<number | null>(null);
  const [batchIndex, setBatchIndex] = useState<{ current: number; total: number } | null>(null);
  const [batchResults, setBatchResults] = useState<UploadBatchItemResult[] | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [docToDelete, setDocToDelete] = useState<DocumentRecord | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const docsQuery = useQuery({
    queryKey: ["documents", session?.workspace_id],
    queryFn: ({ signal }) => apiClient.listDocuments(session!.token, signal),
    enabled: Boolean(session?.token && status === "active"),
  });

  const loadedDocuments = docsQuery.data?.documents ?? [];
  const existingFilenames = new Set(loadedDocuments.map((d) => d.filename));

  const addFilesToQueue = (files: FileList | File[]) => {
    const incoming = Array.from(files).map((file) => {
      const check = validateUploadFile(file);
      return {
        id: `${file.name}-${file.size}-${file.lastModified}-${Math.random().toString(36).slice(2, 6)}`,
        file,
        validationError: check.valid ? undefined : check.error,
      };
    });
    setSelectedQueue((prev) => [...prev, ...incoming]);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (event.dataTransfer.files && event.dataTransfer.files.length > 0) {
      addFilesToQueue(event.dataTransfer.files);
    }
  };

  const removeQueuedFile = (id: string) => {
    setSelectedQueue((prev) => prev.filter((item) => item.id !== id));
  };

  const invalidateAfterMutation = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["documents"] }),
      queryClient.invalidateQueries({ queryKey: ["study-topics"] }),
      queryClient.invalidateQueries({ queryKey: ["roadmap"] }),
    ]);
  };

  const tooManyFiles = selectedQueue.length > MAX_UPLOAD_FILES;
  const duplicateNamesInExisting = Array.from(
    new Set(selectedQueue.filter((q) => !q.validationError && existingFilenames.has(q.file.name)).map((q) => q.file.name)),
  );
  const hasDuplicateInBatch =
    new Set(selectedQueue.map((q) => q.file.name)).size < selectedQueue.length;

  const handleUploadAll = async () => {
    if (!session || selectedQueue.length === 0 || tooManyFiles || isUploading) return;

    const capturedEpoch = sessionEpoch;
    const capturedWorkspace = session.workspace_id;
    const token = session.token;
    const controller = new AbortController();
    uploadAbortRef.current = controller;

    setIsUploading(true);
    setBatchResults(null);
    const results: UploadBatchItemResult[] = [];

    for (let i = 0; i < selectedQueue.length; i += 1) {
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) {
        break;
      }
      if (controller.signal.aborted) {
        break;
      }

      const item = selectedQueue[i];
      setBatchIndex({ current: i + 1, total: selectedQueue.length });
      setActiveFileName(item.file.name);

      if (item.validationError) {
        results.push({
          filename: item.file.name,
          status: "skipped",
          error: item.validationError,
        });
        continue;
      }

      setActiveStage("uploading");
      setUploadTransferPct(0);

      try {
        const res = await apiClient.uploadDocument({
          token,
          file: item.file,
          signal: controller.signal,
          onProgress: ({ stage, percent }) => {
            if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;
            setActiveStage(stage);
            setUploadTransferPct(percent);
          },
        });
        if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) {
          return;
        }
        results.push({ filename: item.file.name, status: "success", response: res });
      } catch (err) {
        if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) {
          return;
        }
        if (isAbortError(err)) {
          results.push({
            filename: item.file.name,
            status: "failed",
            error: "Đã hủy tải tệp lên.",
          });
          break;
        }
        const message =
          err instanceof ApiClientError ? err.message : "Tải lên thất bại do lỗi không xác định.";
        results.push({ filename: item.file.name, status: "failed", error: message });
      }
    }

    if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) {
      return;
    }

    setIsUploading(false);
    setActiveFileName(null);
    setActiveStage(null);
    setUploadTransferPct(null);
    setBatchIndex(null);
    uploadAbortRef.current = null;
    setBatchResults(results);
    setSelectedQueue([]);

    const okCount = results.filter((r) => r.status === "success").length;
    const failCount = results.filter((r) => r.status === "failed").length;

    if (okCount > 0) {
      await invalidateAfterMutation();
      pushToast({
        variant: failCount > 0 ? "warning" : "success",
        title: `Đã tải lên ${okCount}/${results.length} tài liệu`,
        description:
          failCount > 0
            ? `${failCount} tệp thất bại. Danh sách tài liệu và Chủ đề học tập đã được cập nhật.`
            : "Kho tài liệu và danh sách Chủ đề học tập đã được làm mới.",
      });
    } else if (failCount > 0) {
      pushToast({
        variant: "error",
        title: "Tải lên tài liệu thất bại",
        description: results.find((r) => r.status === "failed")?.error,
      });
    }
  };

  const handleConfirmDelete = async () => {
    if (!session || !docToDelete) return;
    const capturedEpoch = sessionEpoch;
    const capturedWorkspace = session.workspace_id;
    const target = docToDelete;

    setIsDeleting(true);
    try {
      const res = await apiClient.deleteDocument(session.token, target.document_id);
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;
      await invalidateAfterMutation();
      const hasPendingCleanup = Boolean(res.pending_file_cleanup && res.pending_file_cleanup.length > 0);
      pushToast({
        variant: hasPendingCleanup ? "warning" : "success",
        title: hasPendingCleanup ? "Đã xóa chỉ mục (đang chờ dọn tệp)" : "Đã xóa tài liệu",
        description: hasPendingCleanup
          ? `Đã xóa "${res.filename}" khỏi chỉ mục tìm kiếm; tệp tạm sẽ được dọn tự động.`
          : `Đã xóa "${res.filename}" khỏi phiên học.`,
      });
      setDocToDelete(null);
    } catch (err) {
      if (!isEpochCurrent(capturedEpoch, capturedWorkspace)) return;
      const msg = err instanceof ApiClientError ? err.message : "Không thể xóa tài liệu.";
      pushToast({
        variant: "error",
        title: "Xóa tài liệu thất bại",
        description: msg,
      });
    } finally {
      if (isEpochCurrent(capturedEpoch, capturedWorkspace)) {
        setIsDeleting(false);
      }
    }
  };

  const filteredDocuments = loadedDocuments.filter((doc) =>
    doc.filename.toLowerCase().includes(searchQuery.trim().toLowerCase()),
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Tài liệu học tập</h1>
      </div>

      {/* Upload Dropzone */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-3 pb-3">
          <CardTitle>Tải lên tài liệu</CardTitle>
          <details className="relative text-xs text-[var(--text-muted)]">
            <summary className="inline-flex cursor-pointer list-none items-center gap-1 rounded-md px-2 py-1 hover:bg-[var(--surface-muted)] hover:text-[var(--text)]">
              <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Hỗ trợ OCR</span>
            </summary>
            <div className="mt-1.5 max-w-md rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-xs leading-relaxed text-[var(--text-muted)] shadow-sm">
              Hệ thống tự động áp dụng OCR tiếng Việt/Anh cho PDF scan, ảnh nhúng chứa chữ và ảnh PNG/JPG tải lên.
              OCR ưu tiên trích xuất văn bản gốc và trang scan trước, đồng thời lọc ảnh trang trí/lặp lại (không thay thế phân tích đầy đủ sơ đồ hay công thức toán phức tạp).
            </div>
          </details>
        </CardHeader>
        <CardContent className="space-y-4">
          <div
            role="button"
            tabIndex={0}
            aria-label="Khu vực chọn hoặc kéo thả tệp PDF, DOCX và ảnh PNG/JPG"
            onClick={() => fileInputRef.current?.click()}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={cn(
              "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-7 text-center transition-colors",
              isDragging
                ? "border-[var(--primary)] bg-[var(--accent-soft)]"
                : "border-[var(--border-strong)] bg-[var(--surface-muted)]/40 hover:border-[var(--primary)]",
            )}
          >
            <UploadCloud className="h-7 w-7 text-[var(--primary)]" aria-hidden="true" />
            <p className="mt-2 text-sm font-medium">
              Kéo thả tệp vào đây hoặc <span className="text-[var(--primary)] underline">chọn từ máy</span>
            </p>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              PDF, DOCX, PNG, JPG · tối đa 15 MB/tệp · 10 tệp/lượt
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.png,.jpg,.jpeg,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,image/png,image/jpeg"
              multiple
              className="sr-only"
              data-testid="document-file-input"
              onChange={(e) => {
                if (e.target.files && e.target.files.length > 0) {
                  addFilesToQueue(e.target.files);
                  e.target.value = "";
                }
              }}
            />
          </div>

          {selectedQueue.length > 0 && (
            <div className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/40 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium">Đã chọn {selectedQueue.length} tệp</p>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={isUploading}
                  onClick={() => setSelectedQueue([])}
                >
                  Xóa danh sách chọn
                </Button>
              </div>

              {tooManyFiles && (
                <div
                  role="alert"
                  className="flex items-center gap-2 rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2 text-xs text-[var(--warning-text)]"
                >
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Chỉ được chọn tối đa {MAX_UPLOAD_FILES} tệp mỗi lượt. Hãy bỏ bớt tệp.</span>
                </div>
              )}

              {duplicateNamesInExisting.length > 0 && (
                <div
                  role="status"
                  className="flex items-center gap-2 rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2 text-xs text-[var(--warning-text)]"
                >
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>
                    Tài liệu trùng tên sẽ thay thế bản hiện có trong phiên: {duplicateNamesInExisting.join(", ")}
                  </span>
                </div>
              )}

              {hasDuplicateInBatch && (
                <div
                  role="status"
                  className="flex items-center gap-2 rounded-lg border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3 py-2 text-xs text-[var(--warning-text)]"
                >
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Có tệp trùng tên trong danh sách chọn, hệ thống sẽ giữ bản tải lên sau cùng.</span>
                </div>
              )}

              <ul className="divide-y divide-[var(--border)] rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                {selectedQueue.map((item) => (
                  <li key={item.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium">{item.file.name}</p>
                      <p className="text-xs text-[var(--text-muted)]">{formatBytes(item.file.size)}</p>
                      {item.validationError && (
                        <p className="mt-0.5 text-xs text-[var(--danger-text)]">{item.validationError}</p>
                      )}
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      disabled={isUploading}
                      aria-label={`Bỏ tệp ${item.file.name}`}
                      onClick={() => removeQueuedFile(item.id)}
                    >
                      <X className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </li>
                ))}
              </ul>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  loading={isUploading}
                  disabled={!session || tooManyFiles || isUploading}
                  onClick={() => void handleUploadAll()}
                >
                  <UploadCloud className="h-4 w-4" aria-hidden="true" />
                  <span>Tải lên</span>
                </Button>
                {isUploading && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => uploadAbortRef.current?.abort()}
                  >
                    Hủy tải lên
                  </Button>
                )}
              </div>
            </div>
          )}

          {/* Upload transfer progress vs server-side indexing indicator */}
          {isUploading && activeFileName && (
            <div
              role="status"
              className="space-y-2 rounded-xl border border-blue-200 bg-[var(--accent-soft)] p-4 text-sm text-[var(--accent-text)] dark:border-blue-800"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">
                  {batchIndex ? `(${batchIndex.current}/${batchIndex.total}) ` : ""}
                  {activeFileName}
                </span>
                {activeStage === "uploading" && uploadTransferPct !== null ? (
                  <span className="font-mono text-xs">{uploadTransferPct}% đã gửi</span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-xs font-medium">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Đang xử lý tài liệu...
                  </span>
                )}
              </div>
              {activeStage === "uploading" && uploadTransferPct !== null ? (
                <div className="h-2 w-full overflow-hidden rounded-full bg-white/60 dark:bg-black/30">
                  <div
                    className="h-full bg-[var(--primary)] transition-all"
                    style={{ width: `${uploadTransferPct}%` }}
                  />
                </div>
              ) : (
                <p className="text-xs opacity-90">
                  Đã tải tệp lên server xong. Hệ thống đang đọc và phân tích nội dung. Tệp lớn có thể mất vài phút.
                </p>
              )}
            </div>
          )}

          {/* Batch upload summary — compact list */}
          {batchResults && batchResults.length > 0 && (
            <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/30 p-3.5">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                  Kết quả tải lên ({batchResults.length})
                </h2>
                <button
                  type="button"
                  onClick={() => setBatchResults(null)}
                  aria-label="Ẩn kết quả tải lên"
                  className="text-xs text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer"
                >
                  Đóng
                </button>
              </div>
              <ul className="divide-y divide-[var(--border)] rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                {batchResults.map((res, idx) => (
                  <li key={`${res.filename}-${idx}`} className="space-y-1.5 px-3 py-2 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={cn(
                          "inline-flex items-center gap-1.5 font-medium",
                          res.status === "success" && "text-[var(--success-text)]",
                          res.status === "failed" && "text-[var(--danger-text)]",
                          res.status === "skipped" && "text-[var(--warning-text)]",
                        )}
                      >
                        {res.status === "success" ? (
                          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        ) : (
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        )}
                        <span className="text-[var(--text)]">{res.filename}</span>
                      </span>
                      <span className="text-[var(--text-muted)]">
                        {res.status === "success" && res.response
                          ? [
                              res.response.replaced ? "Đã cập nhật" : "Thành công",
                              res.response.ocr_audit?.ocr_partial
                                ? "OCR một phần"
                                : res.response.ocr_audit?.ocr_used
                                  ? res.response.ocr_audit.ocr_low_confidence_pages &&
                                    res.response.ocr_audit.ocr_low_confidence_pages > 0
                                    ? "OCR (độ tin cậy thấp)"
                                    : "Đã OCR"
                                  : null,
                              (res.response.source_quality_warning_count ?? 0) > 0
                                ? `${res.response.source_quality_warning_count} cảnh báo nguồn`
                                : null,
                            ]
                              .filter(Boolean)
                              .join(" · ")
                          : res.status === "skipped"
                            ? `Bỏ qua · ${res.error}`
                            : `Thất bại · ${res.error}`}
                      </span>
                    </div>
                    {res.status === "success" &&
                      res.response?.ocr_audit?.warnings &&
                      res.response.ocr_audit.warnings.length > 0 && (
                        <details className="rounded-md border border-[var(--warning-border)] bg-[var(--warning-bg)] px-2.5 py-1.5 text-[11px] text-[var(--warning-text)]">
                          <summary className="cursor-pointer font-medium">
                            Chi tiết cảnh báo OCR ({res.response.ocr_audit.warnings.length})
                          </summary>
                          <ul data-testid={`upload-ocr-warnings-${idx}`} className="mt-1 space-y-1">
                            {res.response.ocr_audit.warnings.map((warning, wIdx) => (
                              <li key={wIdx} className="flex items-start gap-1.5">
                                <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
                                <span>{warning}</span>
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Loaded Documents List */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Tài liệu đã tải lên ({loadedDocuments.length})</CardTitle>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void docsQuery.refetch()}
            loading={docsQuery.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Làm mới danh sách</span>
          </Button>
        </CardHeader>

        <CardContent className="space-y-4">
          {docsQuery.isError && (
            <ErrorBanner
              title="Không thể tải danh sách tài liệu"
              message={docsQuery.error instanceof Error ? docsQuery.error.message : "Lỗi kết nối máy chủ."}
              onRetry={() => void docsQuery.refetch()}
            />
          )}

          {docsQuery.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : loadedDocuments.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-5 w-5" aria-hidden="true" />}
              title="Chưa có tài liệu nào trong phiên"
              description="Kéo thả hoặc chọn tệp PDF, DOCX hoặc ảnh PNG/JPG ở khung phía trên để bắt đầu."
            />
          ) : (
            <>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
                <Input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Tìm kiếm tài liệu theo tên tệp…"
                  aria-label="Tìm kiếm tài liệu theo tên tệp"
                  className="pl-9"
                />
              </div>

              {filteredDocuments.length === 0 ? (
                <p className="py-6 text-center text-sm text-[var(--text-muted)]">
                  Không tìm thấy tài liệu nào khớp với “{searchQuery}”.
                </p>
              ) : (
                <div className="space-y-3">
                  {filteredDocuments.map((doc) => (
                    <div
                      key={doc.document_id}
                      data-testid={`document-row-${doc.document_id}`}
                      className="flex flex-col gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <FileText className="h-4 w-4 shrink-0 text-[var(--primary)]" aria-hidden="true" />
                          <span
                            className="truncate font-semibold text-sm"
                            title={doc.document_sha256 ? `SHA-256: ${doc.document_sha256.slice(0, 12)}` : doc.filename}
                          >
                            {doc.filename}
                          </span>
                          <Badge variant="outline">{doc.file_type.toUpperCase()}</Badge>
                          {doc.ocr_partial && (
                            <Badge variant="warning">
                              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                              <span>OCR một phần</span>
                            </Badge>
                          )}
                          {doc.ocr_used && !doc.ocr_partial && (
                            <Badge variant={doc.ocr_low_confidence ? "warning" : "info"}>
                              {doc.ocr_low_confidence ? "OCR · Độ tin cậy thấp" : "OCR"}
                            </Badge>
                          )}
                          {(doc.source_quality_warning_count ?? 0) > 0 && (
                            <Badge variant="warning">
                              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                              <span>{doc.source_quality_warning_count} cảnh báo nguồn</span>
                            </Badge>
                          )}
                        </div>
                        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-[var(--text-muted)]">
                          <span>{doc.page_count} trang</span>
                          <span>·</span>
                          <span>{doc.size_kb !== null ? `${doc.size_kb} KB` : "—"}</span>
                          <span>·</span>
                          <span>{formatDate(doc.uploaded_at)}</span>
                        </div>
                        {doc.ocr_warnings && doc.ocr_warnings.length > 0 && (
                          <details className="mt-1.5 rounded-md border border-[var(--warning-border)] bg-[var(--warning-bg)] px-2.5 py-1.5 text-[11px] text-[var(--warning-text)]">
                            <summary className="cursor-pointer font-medium">
                              Xem cảnh báo OCR ({doc.ocr_warnings.length})
                            </summary>
                            <ul
                              data-testid={`document-ocr-warnings-${doc.document_id}`}
                              className="mt-1 space-y-1"
                            >
                              {doc.ocr_warnings.map((warning, wIdx) => (
                                <li key={wIdx} className="flex items-start gap-1.5">
                                  <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
                                  <span>{warning}</span>
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}
                      </div>

                      {docsQuery.data?.corpus_id !== "system_dsa_v1" &&
                        docsQuery.data?.workspace_id !== "system_dsa_knowledge" && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setDocToDelete(doc)}
                            aria-label={`Xóa tài liệu ${doc.filename}`}
                            className="shrink-0 text-red-600 hover:border-red-300 hover:bg-red-50 hover:text-red-700 dark:text-red-400 dark:hover:bg-red-950/50"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Xóa</span>
                          </Button>
                        )}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      <ConfirmDialog
        open={Boolean(docToDelete)}
        onOpenChange={(open) => {
          if (!open && !isDeleting) setDocToDelete(null);
        }}
        title="Xóa tài liệu khỏi phiên?"
        description={
          docToDelete
            ? `Tài liệu "${docToDelete.filename}" sẽ bị xóa khỏi phiên học hiện tại và danh sách chủ đề ôn tập sẽ được cập nhật lại.`
            : ""
        }
        confirmLabel="Xác nhận xóa tài liệu"
        variant="danger"
        loading={isDeleting}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}
