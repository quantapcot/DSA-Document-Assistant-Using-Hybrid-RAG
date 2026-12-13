import { API_BASE_URL } from "@/api/config";
import type { AuthStore } from "@/auth/store";
import { asRecord } from "@/auth/types";
import {
  TUTOR_MODES,
  type TutorAssistRequest,
  type TutorAssistResponse,
  type TutorMode,
  type TutorModeDescriptor,
  type TutorModesResponse,
} from "@/types/tutor";

export type TutorErrorCode =
  | "invalid_access_token"
  | "forbidden"
  | "problem_not_found"
  | "invalid_input"
  | "missing_required_input"
  | "mode_disabled"
  | "payload_too_large"
  | "rate_limited"
  | "tutor_unavailable"
  | "timeout"
  | "aborted"
  | "network_error"
  | "invalid_response";

const TUTOR_ERROR_COPY: Record<TutorErrorCode, string> = {
  invalid_access_token: "Phiên đăng nhập đã hết hạn hoặc không hợp lệ. Vui lòng đăng nhập lại để sử dụng AI Code Tutor.",
  forbidden: "Tài khoản của bạn không có quyền sử dụng AI Code Tutor.",
  problem_not_found: "Không tìm thấy bài tập hoặc phiên bản đề bài tương ứng.",
  invalid_input: "Yêu cầu gửi tới AI Code Tutor không hợp lệ. Vui lòng kiểm tra lại chế độ hoặc dữ liệu nhập.",
  missing_required_input: "Thiếu dữ liệu bắt buộc cho chế độ AI Code Tutor đã chọn.",
  mode_disabled: "Chế độ AI Code Tutor này hiện chưa được kích hoạt trên máy chủ.",
  payload_too_large: "Mã nguồn hoặc nội dung yêu cầu vượt quá giới hạn dung lượng cho phép.",
  rate_limited: "Bạn đang gửi yêu cầu quá nhanh hoặc hạn mức AI tạm thời đã hết. Vui lòng thử lại sau.",
  tutor_unavailable: "Dịch vụ AI Code Tutor hiện tạm thời không khả dụng. Vui lòng thử lại sau.",
  timeout: "Yêu cầu tới AI Code Tutor quá thời gian chờ. Vui lòng thử lại.",
  aborted: "Đã hủy chờ phản hồi trên giao diện.",
  network_error: "Không thể kết nối tới máy chủ AI Code Tutor. Vui lòng kiểm tra kết nối mạng.",
  invalid_response: "Máy chủ trả về dữ liệu AI Code Tutor không đúng định dạng.",
};

const TUTOR_MODES_TIMEOUT_MS = 15_000;
const TUTOR_ASSIST_TIMEOUT_MS = 45_000;

export class TutorApiError extends Error {
  readonly status: number;
  readonly code: TutorErrorCode;
  readonly retryAfterSeconds: number | null;

  constructor(
    status: number,
    code: TutorErrorCode,
    message?: string,
    retryAfterSeconds: number | null = null,
  ) {
    super(message || TUTOR_ERROR_COPY[code] || "Không thể kết nối AI Code Tutor.");
    this.name = "TutorApiError";
    this.status = status;
    this.code = code;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

export function isTutorUnauthorized(error: unknown): boolean {
  return error instanceof TutorApiError && error.status === 401;
}

function parseRetryAfter(headerValue: string | null): number | null {
  if (!headerValue) return null;
  const parsed = Number.parseInt(headerValue.trim(), 10);
  if (Number.isFinite(parsed) && parsed > 0) return parsed;
  return null;
}

function extractErrorDetails(status: number, data: unknown): { code: TutorErrorCode; message?: string } {
  const root = asRecord(data);
  const detail = asRecord(root.detail);
  const rawCode = typeof detail.code === "string" ? detail.code : undefined;
  const rawMessage = typeof detail.message === "string" && detail.message.trim() ? detail.message.trim() : undefined;

  if (status === 401) return { code: "invalid_access_token", message: rawMessage };
  if (status === 403) return { code: "forbidden", message: rawMessage };
  if (status === 404) return { code: "problem_not_found", message: rawMessage };
  if (status === 413) return { code: "payload_too_large", message: rawMessage };
  if (status === 429) return { code: "rate_limited", message: rawMessage };
  if (status === 504) return { code: "timeout", message: rawMessage };
  if (status === 503) return { code: "tutor_unavailable", message: rawMessage };
  if (status === 400) return { code: "missing_required_input", message: rawMessage };
  if (status === 422) {
    if (rawCode && rawCode.includes("disabled")) {
      return { code: "mode_disabled", message: rawMessage };
    }
    return { code: "invalid_input", message: rawMessage };
  }
  return { code: "tutor_unavailable", message: rawMessage };
}

function isTutorMode(value: unknown): value is TutorMode {
  return typeof value === "string" && (TUTOR_MODES as readonly string[]).includes(value);
}

function parseModeDescriptor(value: unknown): TutorModeDescriptor | null {
  const rec = asRecord(value);
  if (
    !isTutorMode(rec.mode) ||
    typeof rec.enabled !== "boolean" ||
    typeof rec.label_vi !== "string" ||
    typeof rec.description_vi !== "string" ||
    typeof rec.requires_source_code !== "boolean" ||
    typeof rec.requires_user_question !== "boolean" ||
    typeof rec.supports_hint_level !== "boolean" ||
    typeof rec.uses_judge_context !== "boolean" ||
    typeof rec.uses_rag_knowledge !== "boolean" ||
    typeof rec.completion_budget !== "number"
  ) {
    return null;
  }
  return {
    mode: rec.mode,
    enabled: rec.enabled,
    label_vi: rec.label_vi,
    description_vi: rec.description_vi,
    requires_source_code: rec.requires_source_code,
    requires_user_question: rec.requires_user_question,
    supports_hint_level: rec.supports_hint_level,
    uses_judge_context: rec.uses_judge_context,
    uses_rag_knowledge: rec.uses_rag_knowledge,
    completion_budget: rec.completion_budget,
  };
}

function parseModesResponse(data: unknown): TutorModesResponse | null {
  const rec = asRecord(data);
  const limits = asRecord(rec.limits);
  if (
    !Array.isArray(rec.modes) ||
    typeof limits.max_source_code_bytes !== "number" ||
    typeof limits.max_user_question_chars !== "number" ||
    typeof limits.max_http_body_bytes !== "number" ||
    typeof limits.max_admission_tokens !== "number" ||
    typeof limits.max_completion_tokens !== "number" ||
    (rec.rag_integration_status !== "active" && rec.rag_integration_status !== "not_available") ||
    (rec.judge_integration_status !== "provisional_unavailable" && rec.judge_integration_status !== "active")
  ) {
    return null;
  }
  const modes: TutorModeDescriptor[] = [];
  for (const item of rec.modes) {
    const parsed = parseModeDescriptor(item);
    if (!parsed) return null;
    modes.push(parsed);
  }
  return {
    modes,
    limits: {
      max_source_code_bytes: limits.max_source_code_bytes,
      max_user_question_chars: limits.max_user_question_chars,
      max_http_body_bytes: limits.max_http_body_bytes,
      max_admission_tokens: limits.max_admission_tokens,
      max_completion_tokens: limits.max_completion_tokens,
    },
    rag_integration_status: rec.rag_integration_status,
    judge_integration_status: rec.judge_integration_status,
  };
}

function parseAssistResponse(data: unknown): TutorAssistResponse | null {
  const rec = asRecord(data);
  if (
    typeof rec.request_id !== "string" ||
    typeof rec.problem_id !== "string" ||
    typeof rec.problem_version_id !== "string" ||
    typeof rec.language !== "string" ||
    !isTutorMode(rec.mode) ||
    typeof rec.hint_level !== "number" ||
    (rec.generation_mode !== "llm" && rec.generation_mode !== "abstained") ||
    (rec.judge_context_status !== "not_provided" && rec.judge_context_status !== "attached_verified") ||
    typeof rec.summary !== "string" ||
    !Array.isArray(rec.sections) ||
    !Array.isArray(rec.diagnostics) ||
    !Array.isArray(rec.next_steps) ||
    !Array.isArray(rec.citations) ||
    typeof rec.disclaimer !== "string"
  ) {
    return null;
  }
  return rec as unknown as TutorAssistResponse;
}

export function createTutorApi(auth: AuthStore, base = API_BASE_URL) {
  const normalizedBase = base.replace(/\/+$/, "");

  async function requestJson(
    path: string,
    options: { method: "GET" | "POST"; body?: unknown; timeoutMs: number; signal?: AbortSignal },
  ): Promise<unknown> {
    return auth.requestWithAccess(async (accessToken) => {
      const controller = new AbortController();
      let timedOut = false;

      const timeoutId = window.setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, options.timeoutMs);

      const onExternalAbort = () => controller.abort();
      if (options.signal) {
        if (options.signal.aborted) {
          window.clearTimeout(timeoutId);
          throw new TutorApiError(0, "aborted");
        }
        options.signal.addEventListener("abort", onExternalAbort, { once: true });
      }

      try {
        const headers: Record<string, string> = {
          Accept: "application/json",
          Authorization: `Bearer ${accessToken}`,
        };
        if (options.body !== undefined) {
          headers["Content-Type"] = "application/json";
        }

        const response = await fetch(`${normalizedBase}/api/practice/tutor${path}`, {
          method: options.method,
          credentials: "omit",
          cache: "no-store",
          headers,
          body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
          signal: controller.signal,
        });

        const data: unknown = await response.json().catch(() => undefined);
        if (!response.ok) {
          const { code, message } = extractErrorDetails(response.status, data);
          const retryAfter = response.status === 429 ? parseRetryAfter(response.headers.get("Retry-After")) : null;
          throw new TutorApiError(response.status, code, message, retryAfter);
        }
        if (response.status !== 200 || data === undefined) {
          throw new TutorApiError(0, "invalid_response");
        }
        return data;
      } catch (error) {
        if (error instanceof TutorApiError) throw error;
        if (
          error &&
          typeof error === "object" &&
          "name" in error &&
          (error as { name: string }).name === "AbortError"
        ) {
          throw new TutorApiError(0, timedOut ? "timeout" : "aborted");
        }
        throw new TutorApiError(0, "network_error");
      } finally {
        window.clearTimeout(timeoutId);
        options.signal?.removeEventListener("abort", onExternalAbort);
      }
    }, isTutorUnauthorized);
  }

  return {
    async listModes(signal?: AbortSignal): Promise<TutorModesResponse> {
      const data = await requestJson("/modes", {
        method: "GET",
        timeoutMs: TUTOR_MODES_TIMEOUT_MS,
        signal,
      });
      const parsed = parseModesResponse(data);
      if (!parsed) throw new TutorApiError(0, "invalid_response");
      return parsed;
    },

    async assist(payload: TutorAssistRequest, signal?: AbortSignal): Promise<TutorAssistResponse> {
      // Strictly construct wire payload matching TutorAssistRequest (extra="forbid", no client Judge verdicts).
      const wirePayload: TutorAssistRequest = {
        problem_id: payload.problem_id,
        problem_version_id: payload.problem_version_id,
        language: payload.language,
        source_code: payload.source_code,
        mode: payload.mode,
        hint_level: payload.hint_level,
        user_question: payload.user_question,
        submission_id: payload.submission_id ?? null,
        include_rag_knowledge: payload.include_rag_knowledge,
      };
      const data = await requestJson("/assist", {
        method: "POST",
        body: wirePayload,
        timeoutMs: TUTOR_ASSIST_TIMEOUT_MS,
        signal,
      });
      const parsed = parseAssistResponse(data);
      if (!parsed) throw new TutorApiError(0, "invalid_response");
      return parsed;
    },
  };
}

export type TutorApi = ReturnType<typeof createTutorApi>;
