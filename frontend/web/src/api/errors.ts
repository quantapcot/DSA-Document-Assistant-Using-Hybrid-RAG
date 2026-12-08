import type { GenerationErrorCode } from "@/types/api";

export type ApiErrorCode =
  | "bad_request"
  | "invalid_session"
  | "forbidden"
  | "not_found"
  | "payload_too_large"
  | "validation_error"
  | "rate_limit"
  | "server_error"
  | "service_unavailable"
  | "timeout"
  | "client_timeout"
  | "network_error"
  | "invalid_json"
  | "malformed_response"
  | "aborted";

const GENERATION_ERROR_MESSAGES: Record<string, string> = {
  timeout: "Hệ thống mất quá nhiều thời gian để xử lý. Vui lòng thử lại.",
  quota_exceeded: "Hệ thống tạm hết hạn mức xử lý. Vui lòng thử lại sau.",
  rate_limit: "Hệ thống đang quá tải yêu cầu. Vui lòng thử lại sau ít phút.",
  authentication: "Không thể xác thực kết nối với dịch vụ AI. Vui lòng kiểm tra lại cấu hình hệ thống.",
  not_configured: "Hệ thống chưa được cấu hình API KEY.",
  invalid_json: "Phản hồi không phải là JSON hợp lệ. Vui lòng thử lại.",
  truncated_json: "Phản hồi bị gián đoạn trước khi hoàn tất. Vui lòng thử lại.",
  truncated_text: "Câu trả lời chưa đầy đủ, đang hiển thị phần trích đoạn từ tài liệu.",
  invalid_output: "Nội dung tạo ra chưa phù hợp để hiển thị. Vui lòng thử lại.",
  provider: "Dịch vụ tạm thời không phản hồi. Vui lòng thử lại sau.",
};

export function getGenerationErrorMessage(code: GenerationErrorCode | null | undefined): string | null {
  if (!code) return null;
  return GENERATION_ERROR_MESSAGES[code] ?? `Không thể tạo nội dung lúc này. Vui lòng thử lại. (${code}).`;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;
  readonly detail?: string;
  readonly requiresSessionReset: boolean;

  constructor(options: {
    message: string;
    status: number;
    code: ApiErrorCode;
    detail?: string;
    requiresSessionReset?: boolean;
  }) {
    super(options.message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code;
    this.detail = options.detail;
    this.requiresSessionReset = options.requiresSessionReset ?? false;
  }
}

export function extractBackendDetail(payload: unknown): { code?: string; message?: string } {
  if (!payload || typeof payload !== "object") return {};
  const record = payload as Record<string, unknown>;
  const detail = record.detail;
  if (typeof detail === "string") {
    return { message: detail };
  }
  if (detail && typeof detail === "object") {
    const d = detail as Record<string, unknown>;
    return {
      code: typeof d.code === "string" ? d.code : undefined,
      message: typeof d.message === "string" ? d.message : JSON.stringify(d),
    };
  }
  if (Array.isArray(detail)) {
    const first = detail[0] as Record<string, unknown> | undefined;
    if (first && typeof first.msg === "string") {
      return { message: first.msg };
    }
  }
  return {};
}

export function mapHttpError(status: number, payload: unknown, fallbackText?: string): ApiClientError {
  const extracted = extractBackendDetail(payload);
  const rawDetail = extracted.message || (fallbackText ? fallbackText.slice(0, 200) : undefined);

  switch (status) {
    case 400:
      return new ApiClientError({
        status,
        code: "bad_request",
        detail: rawDetail,
        message: rawDetail || "Yêu cầu không hợp lệ. Vui lòng kiểm tra dữ liệu đầu vào.",
      });
    case 401:
      return new ApiClientError({
        status,
        code: "invalid_session",
        detail: rawDetail,
        requiresSessionReset: true,
        message: rawDetail || "Phiên học không hợp lệ hoặc đã hết hạn. Hệ thống đang tạo phiên mới.",
      });
    case 403:
      return new ApiClientError({
        status,
        code: "forbidden",
        detail: rawDetail,
        message: rawDetail || "Bạn không có quyền truy cập vào dữ liệu này.",
      });
    case 404:
      return new ApiClientError({
        status,
        code: "not_found",
        detail: rawDetail,
        message: rawDetail || "Không tìm thấy tài nguyên được yêu cầu.",
      });
    case 413:
      return new ApiClientError({
        status,
        code: "payload_too_large",
        detail: rawDetail,
        message: rawDetail || "Tệp vượt quá giới hạn dung lượng 15 MB.",
      });
    case 422:
      return new ApiClientError({
        status,
        code: "validation_error",
        detail: rawDetail,
        message: rawDetail || "Dữ liệu gửi lên không đúng định dạng. Vui lòng kiểm tra lại.",
      });
    case 429:
      return new ApiClientError({
        status,
        code: "rate_limit",
        detail: rawDetail,
        message: rawDetail || "Có quá nhiều yêu cầu cùng lúc. Vui lòng thử lại sau ít phút.",
      });
    case 503:
      return new ApiClientError({
        status,
        code: "service_unavailable",
        detail: rawDetail,
        message: rawDetail || "Hệ thống đang khởi động hoặc tạm thời gián đoạn. Vui lòng thử lại sau giây lát.",
      });
    case 504:
      return new ApiClientError({
        status,
        code: "timeout",
        detail: rawDetail,
        message: rawDetail || "Hệ thống xử lý quá lâu. Vui lòng thử lại.",
      });
    default:
      if (status >= 500) {
        return new ApiClientError({
          status,
          code: "server_error",
          detail: rawDetail,
          message: rawDetail || `Hệ thống đang gặp sự cố. Vui lòng thử lại sau.`,
        });
      }
      return new ApiClientError({
        status,
        code: "bad_request",
        detail: rawDetail,
        message: rawDetail || `Yêu cầu thất bại với mã HTTP ${status}.`,
      });
  }
}

export function isAbortError(error: unknown): boolean {
  if (error instanceof ApiClientError) {
    return error.code === "aborted";
  }
  return Boolean(error && typeof error === "object" && "name" in error && (error as { name: string }).name === "AbortError");
}
