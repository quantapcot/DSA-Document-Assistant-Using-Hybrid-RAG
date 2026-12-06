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
  timeout: "LLM vượt thời gian xử lý cho phép.",
  quota_exceeded: "LLM đã hết hạn mức sử dụng. Vui lòng thử lại khi hạn mức được làm mới.",
  rate_limit: "LLM đang giới hạn tần suất (rate limit). Hãy thử lại sau ít phút.",
  authentication: "LLM từ chối xác thực. Vui lòng kiểm tra cấu hình phía Backend.",
  not_configured: "Chưa cấu hình kết nối LLM (GROQ_API_KEY).",
  invalid_json: "LLM trả về dữ liệu JSON không hợp lệ.",
  truncated_json: "Phản hồi LLM bị cắt trước khi hoàn tất.",
  truncated_text: "Văn bản LLM bị cắt trước khi hoàn tất; đang hiển thị trích đoạn có nguồn.",
  invalid_output: "Đầu ra LLM không vượt qua kiểm tra nội dung.",
  provider: "Không nhận được kết quả hợp lệ từ nhà cung cấp LLM.",
};

export function getGenerationErrorMessage(code: GenerationErrorCode | null | undefined): string | null {
  if (!code) return null;
  return GENERATION_ERROR_MESSAGES[code] ?? `Lỗi sinh nội dung (${code}).`;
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
        message: rawDetail || "Yêu cầu không có quyền truy cập phạm vi dữ liệu này.",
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
        message: rawDetail || "Dữ liệu gửi lên không đúng định dạng hoặc vi phạm ràng buộc hợp đồng API.",
      });
    case 429:
      return new ApiClientError({
        status,
        code: "rate_limit",
        detail: rawDetail,
        message: rawDetail || "Hệ thống đang giới hạn tần suất (429). Vui lòng thử lại sau ít phút.",
      });
    case 503:
      return new ApiClientError({
        status,
        code: "service_unavailable",
        detail: rawDetail,
        message: rawDetail || "Backend hoặc hệ thống truy xuất Qdrant chưa sẵn sàng (503).",
      });
    case 504:
      return new ApiClientError({
        status,
        code: "timeout",
        detail: rawDetail,
        message: rawDetail || "Backend xử lý vượt quá thời gian cho phép (504).",
      });
    default:
      if (status >= 500) {
        return new ApiClientError({
          status,
          code: "server_error",
          detail: rawDetail,
          message: rawDetail || `Lỗi máy chủ (${status}). Vui lòng thử lại sau.`,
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
