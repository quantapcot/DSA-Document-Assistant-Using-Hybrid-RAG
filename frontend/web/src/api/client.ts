import { ApiClientError, mapHttpError } from "@/api/errors";
import { sanitizeChatHistory, validateChatQuery, validateQuizCount, validateTopicInput, validateUploadFile } from "@/api/validation";
import type {
  ChatApiResult,
  DeleteDocumentResponse,
  DeleteSessionResult,
  DocumentsListResponse,
  HealthResponse,
  QuizApiResult,
  QuizQuestion,
  ReadyResponse,
  RoadmapResponse,
  SessionResponse,
  StudyTopicsRequest,
  StudyTopicsResponse,
  UploadResponse,
} from "@/types/api";
import type { RawChatHistoryMessage } from "@/api/validation";

export const USE_MOCK_API = import.meta.env.VITE_USE_MOCK_API === "true";

const DEFAULT_API_BASE_URL = USE_MOCK_API
  ? ""
  : (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

export const DEFAULT_TIMEOUTS_SECONDS = {
  health: 10,
  session: 10,
  documents: 30,
  chat: 90,
  quiz: 240,
  revision: 240,
  upload: 300,
} as const;

const HTTP_TIMEOUT_MARGIN_SECONDS = 10;

export type UploadStage = "uploading" | "processing";

export interface UploadOptions {
  token: string;
  file: File;
  signal?: AbortSignal;
  onProgress?: (info: { stage: UploadStage; percent: number | null }) => void;
}

function resolveUrl(baseUrl: string, path: string): string {
  return `${baseUrl}${path}`;
}

export class DsaApiClient {
  private readonly baseUrl: string;
  private studyTimeouts: { chat: number; quiz: number; revision: number } = {
    chat: DEFAULT_TIMEOUTS_SECONDS.chat,
    quiz: DEFAULT_TIMEOUTS_SECONDS.quiz,
    revision: DEFAULT_TIMEOUTS_SECONDS.revision,
  };
  private onUnauthorized?: () => void;

  constructor(options?: { baseUrl?: string; onUnauthorized?: () => void }) {
    this.baseUrl = (options?.baseUrl ?? DEFAULT_API_BASE_URL).replace(/\/+$/, "");
    this.onUnauthorized = options?.onUnauthorized;
  }

  setUnauthorizedHandler(handler: (() => void) | undefined): void {
    this.onUnauthorized = handler;
  }

  getTimeouts() {
    return { ...this.studyTimeouts };
  }

  private async requestJson<T>(
    path: string,
    init: RequestInit & {
      timeoutSeconds: number;
      token?: string;
      externalSignal?: AbortSignal;
      allowEmptyStatuses?: number[];
    },
  ): Promise<{ data: T; status: number; headers: Headers }> {
    const controller = new AbortController();
    let timedOut = false;

    const timeoutId = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, init.timeoutSeconds * 1000);

    const onExternalAbort = () => controller.abort();
    if (init.externalSignal) {
      if (init.externalSignal.aborted) {
        window.clearTimeout(timeoutId);
        throw new ApiClientError({
          status: 0,
          code: "aborted",
          message: "Đã hủy trạng thái chờ trên giao diện. Lưu ý: tác vụ phía Backend nếu đang chạy có thể vẫn tiếp tục xử lý.",
        });
      }
      init.externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }

    const headers = new Headers(init.headers);
    if (init.token) {
      headers.set("Authorization", `Bearer ${init.token}`);
    }
    if (init.body && typeof init.body === "string" && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    try {
      const response = await fetch(resolveUrl(this.baseUrl, path), {
        ...init,
        headers,
        signal: controller.signal,
      });

      if (init.allowEmptyStatuses?.includes(response.status)) {
        return { data: undefined as T, status: response.status, headers: response.headers };
      }

      const rawText = await response.text();
      let parsed: unknown = undefined;
      if (rawText.trim().length > 0) {
        try {
          parsed = JSON.parse(rawText);
        } catch {
          if (!response.ok) {
            const err = mapHttpError(response.status, null, rawText);
            if (err.requiresSessionReset) this.onUnauthorized?.();
            throw err;
          }
          throw new ApiClientError({
            status: response.status,
            code: "invalid_json",
            message: "Phản hồi từ Backend không phải JSON hợp lệ.",
          });
        }
      }

      if (!response.ok) {
        const err = mapHttpError(response.status, parsed, rawText);
        if (err.requiresSessionReset) {
          this.onUnauthorized?.();
        }
        throw err;
      }

      if (parsed === undefined) {
        throw new ApiClientError({
          status: response.status,
          code: "malformed_response",
          message: "Backend trả về phản hồi rỗng ngoài mong đợi.",
        });
      }

      return { data: parsed as T, status: response.status, headers: response.headers };
    } catch (error) {
      if (error instanceof ApiClientError) {
        throw error;
      }
      if (error && typeof error === "object" && "name" in error && (error as { name: string }).name === "AbortError") {
        if (timedOut) {
          throw new ApiClientError({
            status: 0,
            code: "client_timeout",
            message: `Yêu cầu vượt quá thời gian chờ phía trình duyệt (${init.timeoutSeconds}s).`,
          });
        }
        throw new ApiClientError({
          status: 0,
          code: "aborted",
          message: "Đã dừng chờ phản hồi trên trình duyệt. Backend có thể vẫn đang xử lý yêu cầu này.",
        });
      }
      throw new ApiClientError({
        status: 0,
        code: "network_error",
        message: "Không thể kết nối tới Backend. Vui lòng kiểm tra server hoặc trạng thái mạng.",
      });
    } finally {
      window.clearTimeout(timeoutId);
      init.externalSignal?.removeEventListener("abort", onExternalAbort);
    }
  }

  async checkHealth(signal?: AbortSignal): Promise<HealthResponse> {
    const { data } = await this.requestJson<HealthResponse>("/health", {
      method: "GET",
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.health,
      externalSignal: signal,
    });
    const timeouts = data?.study_request_timeouts;
    if (timeouts && typeof timeouts === "object") {
      for (const task of ["chat", "quiz", "revision"] as const) {
        const val = timeouts[task];
        if (typeof val === "number" && val > 0 && val <= 900) {
          this.studyTimeouts[task] = val;
        }
      }
    }
    return data;
  }

  async checkReady(signal?: AbortSignal): Promise<ReadyResponse> {
    const { data } = await this.requestJson<ReadyResponse>("/ready", {
      method: "GET",
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.health,
      externalSignal: signal,
    });
    return data;
  }

  async createSession(signal?: AbortSignal): Promise<SessionResponse> {
    const { data } = await this.requestJson<SessionResponse>("/api/sessions", {
      method: "POST",
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.session,
      externalSignal: signal,
    });
    if (!data?.token || !data?.workspace_id || typeof data.expires_at !== "number") {
      throw new ApiClientError({
        status: 201,
        code: "malformed_response",
        message: "Dữ liệu phiên học trả về không đầy đủ.",
      });
    }
    return data;
  }

  async deleteCurrentSession(token: string, signal?: AbortSignal): Promise<DeleteSessionResult> {
    const { status } = await this.requestJson<{ status?: string } | undefined>("/api/sessions/current", {
      method: "DELETE",
      token,
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
      externalSignal: signal,
      allowEmptyStatuses: [202],
    });
    return { deleted: true, pending: status === 202 };
  }

  async listDocuments(token: string, signal?: AbortSignal): Promise<DocumentsListResponse> {
    const { data } = await this.requestJson<DocumentsListResponse>("/api/documents", {
      method: "GET",
      token,
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
      externalSignal: signal,
    });
    return {
      ...data,
      documents: Array.isArray(data.documents) ? data.documents : [],
      total: typeof data.total === "number" ? data.total : 0,
    };
  }

  async deleteDocument(token: string, documentId: string, signal?: AbortSignal): Promise<DeleteDocumentResponse> {
    const { data } = await this.requestJson<DeleteDocumentResponse>(
      `/api/documents/${encodeURIComponent(documentId)}`,
      {
        method: "DELETE",
        token,
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  uploadDocument({ token, file, signal, onProgress }: UploadOptions): Promise<UploadResponse> {
    const check = validateUploadFile(file);
    if (!check.valid) {
      return Promise.reject(
        new ApiClientError({
          status: 400,
          code: "bad_request",
          message: check.error || "Tệp tải lên không hợp lệ.",
        }),
      );
    }

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", resolveUrl(this.baseUrl, "/api/upload"), true);
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.timeout = (DEFAULT_TIMEOUTS_SECONDS.upload + HTTP_TIMEOUT_MARGIN_SECONDS) * 1000;

      const onAbort = () => xhr.abort();
      if (signal) {
        if (signal.aborted) {
          reject(
            new ApiClientError({
              status: 0,
              code: "aborted",
              message: "Đã hủy trạng thái chờ tải lên trên trình duyệt.",
            }),
          );
          return;
        }
        signal.addEventListener("abort", onAbort, { once: true });
      }

      const cleanup = () => {
        signal?.removeEventListener("abort", onAbort);
      };

      onProgress?.({ stage: "uploading", percent: 0 });

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
          onProgress?.({ stage: pct >= 100 ? "processing" : "uploading", percent: pct });
        }
      };

      xhr.upload.onload = () => {
        onProgress?.({ stage: "processing", percent: null });
      };

      xhr.onload = () => {
        cleanup();
        const rawText = xhr.responseText || "";
        let parsed: unknown = undefined;
        if (rawText.trim()) {
          try {
            parsed = JSON.parse(rawText);
          } catch {
            if (xhr.status >= 200 && xhr.status < 300) {
              reject(
                new ApiClientError({
                  status: xhr.status,
                  code: "invalid_json",
                  message: "Phản hồi tải lên không phải JSON hợp lệ.",
                }),
              );
              return;
            }
          }
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(parsed as UploadResponse);
          return;
        }
        const err = mapHttpError(xhr.status, parsed, rawText);
        if (err.requiresSessionReset) {
          this.onUnauthorized?.();
        }
        reject(err);
      };

      xhr.onerror = () => {
        cleanup();
        reject(
          new ApiClientError({
            status: 0,
            code: "network_error",
            message: "Lỗi kết nối mạng khi tải tệp lên Backend.",
          }),
        );
      };

      xhr.ontimeout = () => {
        cleanup();
        reject(
          new ApiClientError({
            status: 0,
            code: "client_timeout",
            message: "Quá thời gian xử lý tải lên (tối đa 310s). Tệp quá lớn hoặc Backend đang bận.",
          }),
        );
      };

      xhr.onabort = () => {
        cleanup();
        reject(
          new ApiClientError({
            status: 0,
            code: "aborted",
            message: "Đã hủy trạng thái chờ tải lên trên trình duyệt.",
          }),
        );
      };

      const formData = new FormData();
      formData.append("file", file, file.name);
      xhr.send(formData);
    });
  }

  async chat(
    token: string,
    query: string,
    history?: RawChatHistoryMessage[],
    signal?: AbortSignal,
  ): Promise<ChatApiResult> {
    const validated = validateChatQuery(query);
    if (!validated.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: validated.error || "Câu hỏi không hợp lệ.",
      });
    }
    const sanitizedHistory = sanitizeChatHistory(history);
    const body: { query: string; history?: ReturnType<typeof sanitizeChatHistory> } = {
      query: validated.value,
    };
    if (sanitizedHistory.length > 0) {
      body.history = sanitizedHistory;
    }

    const { data, headers } = await this.requestJson<ChatApiResult>("/api/chat", {
      method: "POST",
      token,
      body: JSON.stringify(body),
      timeoutSeconds: this.studyTimeouts.chat + HTTP_TIMEOUT_MARGIN_SECONDS,
      externalSignal: signal,
    });

    if (typeof data.answer !== "string" || !Array.isArray(data.citations)) {
      throw new ApiClientError({
        status: 200,
        code: "malformed_response",
        message: "Phản hồi Chat thiếu trường bắt buộc (answer hoặc citations).",
      });
    }

    return {
      ...data,
      process_time_ms: headers.get("X-Process-Time-MS"),
    };
  }

  async createQuiz(
    token: string,
    topic: string,
    numQuestions: number,
    signal?: AbortSignal,
  ): Promise<QuizApiResult> {
    const topicCheck = validateTopicInput(topic, true);
    if (!topicCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: topicCheck.error || "Chủ đề Quiz không hợp lệ.",
      });
    }
    const countCheck = validateQuizCount(numQuestions);
    if (!countCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: countCheck.error || "Số câu hỏi Quiz không hợp lệ.",
      });
    }

    const { data, headers } = await this.requestJson<QuizApiResult>("/api/quiz", {
      method: "POST",
      token,
      body: JSON.stringify({
        topic: topicCheck.value,
        num_questions: countCheck.value,
      }),
      timeoutSeconds: this.studyTimeouts.quiz + HTTP_TIMEOUT_MARGIN_SECONDS,
      externalSignal: signal,
    });

    if (!Array.isArray(data.questions)) {
      throw new ApiClientError({
        status: 200,
        code: "malformed_response",
        message: "Phản hồi Quiz không hợp lệ (thiếu mảng questions).",
      });
    }

    for (const q of data.questions as QuizQuestion[]) {
      if (
        typeof q.question !== "string" ||
        !Array.isArray(q.options) ||
        q.options.length !== 4 ||
        typeof q.correct_index !== "number" ||
        q.correct_index < 0 ||
        q.correct_index > 3
      ) {
        throw new ApiClientError({
          status: 200,
          code: "malformed_response",
          message: "Một câu hỏi trong phản hồi Quiz sai cấu trúc 4 lựa chọn hoặc correct_index.",
        });
      }
    }

    return {
      ...data,
      process_time_ms: headers.get("X-Process-Time-MS"),
    };
  }

  async getStudyTopics(
    token: string,
    options?: StudyTopicsRequest,
    signal?: AbortSignal,
  ): Promise<StudyTopicsResponse> {
    const rawFilter = options?.topic_filter ?? "";
    const filterCheck = validateTopicInput(rawFilter, false);
    if (!filterCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: filterCheck.error || "Bộ lọc chủ đề không hợp lệ.",
      });
    }

    const payload: StudyTopicsRequest = {
      topic_filter: filterCheck.value ? filterCheck.value : null,
      include_mentioned_only: options?.include_mentioned_only ?? true,
    };

    const { data } = await this.requestJson<StudyTopicsResponse>("/api/study-topics", {
      method: "POST",
      token,
      body: JSON.stringify(payload),
      timeoutSeconds: this.studyTimeouts.revision + HTTP_TIMEOUT_MARGIN_SECONDS,
      externalSignal: signal,
    });

    if (!Array.isArray(data.topics)) {
      throw new ApiClientError({
        status: 200,
        code: "malformed_response",
        message: "Phản hồi Study Topics không hợp lệ (thiếu danh sách topics).",
      });
    }
    return data;
  }

  async createRoadmap(token: string, topic: string, signal?: AbortSignal): Promise<RoadmapResponse> {
    const topicCheck = validateTopicInput(topic, true);
    if (!topicCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: topicCheck.error || "Chủ đề lộ trình không hợp lệ.",
      });
    }

    const { data } = await this.requestJson<RoadmapResponse>("/api/roadmap", {
      method: "POST",
      token,
      body: JSON.stringify({ topic: topicCheck.value }),
      timeoutSeconds: this.studyTimeouts.revision + HTTP_TIMEOUT_MARGIN_SECONDS,
      externalSignal: signal,
    });

    if (!Array.isArray(data.items)) {
      throw new ApiClientError({
        status: 200,
        code: "malformed_response",
        message: "Phản hồi Legacy Roadmap không hợp lệ (thiếu danh sách items).",
      });
    }
    return data;
  }
}

export const apiClient = new DsaApiClient();
