import { ApiClientError, mapHttpError } from "@/api/errors";
import { API_BASE_URL as DEFAULT_API_BASE_URL } from "./config";
import { sanitizeChatHistory, validateChatQuery, validateQuizCount, validateTopicInput, validateUploadFile } from "@/api/validation";
import type {
  AccountWorkspaceResponse,
  ChatApiResult,
  ConversationDetail,
  ConversationSummary,
  DeleteDocumentResponse,
  DeleteSessionResult,
  DocumentsListResponse,
  HealthResponse,
  PaginatedResponse,
  PersistedChatMessage,
  PersonalDashboardResponse,
  QuizAnswerSubmission,
  QuizApiResult,
  QuizAttemptResponse,
  QuizGenerationMode,
  QuizHistoryItem,
  QuizMode,
  QuizQuestion,
  ReadyResponse,
  RoadmapResponse,
  SavedRoadmap,
  SessionResponse,
  StudyTopicsRequest,
  StudyTopicsResponse,
  TutorInteractionItem,
  UploadResponse,
} from "@/types/api";
import type { RawChatHistoryMessage } from "@/api/validation";

export { USE_MOCK_API } from "./config";

export const DEFAULT_TIMEOUTS_SECONDS = {
  health: 10,
  session: 10,
  documents: 30,
  chat: 90,
  quiz: 240,
  revision: 240,
  upload: 390,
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
  private uploadTimeoutSeconds: number = DEFAULT_TIMEOUTS_SECONDS.upload;
  private onUnauthorized?: () => void;
  private workspaceScope: "guest" | "account" = "guest";

  constructor(options?: { baseUrl?: string; onUnauthorized?: () => void }) {
    this.baseUrl = (options?.baseUrl ?? DEFAULT_API_BASE_URL).replace(/\/+$/, "");
    this.onUnauthorized = options?.onUnauthorized;
  }

  setWorkspaceScope(scope: "guest" | "account"): void {
    this.workspaceScope = scope;
  }

  getWorkspaceScope(): "guest" | "account" {
    return this.workspaceScope;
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
          message: "Đã hủy yêu cầu.",
        });
      }
      init.externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }

    const headers = new Headers(init.headers);
    if (init.token) {
      headers.set("Authorization", `Bearer ${init.token}`);
    }
    if (this.workspaceScope === "account" && !headers.has("X-Workspace-Scope")) {
      headers.set("X-Workspace-Scope", "account");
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
            message: "Không đúng định dạng. Vui lòng thử lại.",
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
          message: "Dữ liệu không được trả về. Vui lòng thử lại.",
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
            message: `Yêu cầu quá thời gian chờ (${init.timeoutSeconds} giây). Vui lòng thử lại.`,
          });
        }
        throw new ApiClientError({
          status: 0,
          code: "aborted",
          message: "Đã dừng chờ phản hồi trên trình duyệt.",
        });
      }
      throw new ApiClientError({
        status: 0,
        code: "network_error",
        message: "Không thể kết nối đến máy chủ. Vui lòng kiểm tra lại kết nối mạng.",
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
    const uploadTimeout = data?.upload_timeout_seconds;
    if (typeof uploadTimeout === "number" && uploadTimeout >= 60 && uploadTimeout <= 900) {
      this.uploadTimeoutSeconds = uploadTimeout;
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
        message: "Không thể khởi tạo phiên học. Vui lòng thử lại.",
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
      if (this.workspaceScope === "account") {
        xhr.setRequestHeader("X-Workspace-Scope", "account");
      }
      xhr.timeout = (this.uploadTimeoutSeconds + HTTP_TIMEOUT_MARGIN_SECONDS) * 1000;

      const onAbort = () => xhr.abort();
      if (signal) {
        if (signal.aborted) {
          reject(
            new ApiClientError({
              status: 0,
              code: "aborted",
              message: "Đã hủy yêu cầu.",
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
                  message: "Phản hồi tải lên không phải JSON hợp lệ. Vui lòng thử lại.",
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
            message: "Mất kết nối mạng khi đang tải tệp lên. Vui lòng thử lại.",
          }),
        );
      };

      xhr.ontimeout = () => {
        cleanup();
        reject(
          new ApiClientError({
            status: 0,
            code: "client_timeout",
            message: "Quá thời gian xử lý tải lên. Vui lòng thử lại.",
          }),
        );
      };

      xhr.onabort = () => {
        cleanup();
        reject(
          new ApiClientError({
            status: 0,
            code: "aborted",
            message: "Đã hủy tải tệp lên.",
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
    conversationId?: string | null,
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
    const body: {
      query: string;
      history?: ReturnType<typeof sanitizeChatHistory>;
      conversation_id?: string;
    } = {
      query: validated.value,
    };
    if (sanitizedHistory.length > 0) {
      body.history = sanitizedHistory;
    }
    if (conversationId && conversationId.trim()) {
      body.conversation_id = conversationId.trim();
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
        message: "Phản hồi Chat thiếu trường bắt buộc (answer hoặc citations). Vui lòng thử lại.",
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
    options?: {
      quizGenerationMode?: QuizGenerationMode;
      recentStems?: string[];
      allowOutOfScope?: boolean;
    },
  ): Promise<QuizApiResult> {
    const topicCheck = validateTopicInput(topic, true);
    if (!topicCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: topicCheck.error || "Chủ đề Quiz không hợp lệ. Vui lòng thử lại.",
      });
    }
    const countCheck = validateQuizCount(numQuestions);
    if (!countCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: countCheck.error || "Số câu hỏi Quiz không hợp lệ. Vui lòng thử lại.",
      });
    }

    const payloadBody: Record<string, unknown> = {
      topic: topicCheck.value,
      num_questions: countCheck.value,
    };
    if (options?.quizGenerationMode) {
      payloadBody.quiz_generation_mode = options.quizGenerationMode;
    }
    if (options?.allowOutOfScope) {
      payloadBody.allow_out_of_scope = true;
    }
    if (options?.recentStems && options.recentStems.length > 0) {
      payloadBody.recent_stems = options.recentStems.slice(0, 15).map((s) => s.slice(0, 240));
    }

    const { data, headers } = await this.requestJson<QuizApiResult>("/api/quiz", {
      method: "POST",
      token,
      body: JSON.stringify(payloadBody),
      timeoutSeconds: this.studyTimeouts.quiz + HTTP_TIMEOUT_MARGIN_SECONDS,
      externalSignal: signal,
    });

    if (!Array.isArray(data.questions)) {
      throw new ApiClientError({
        status: 200,
        code: "malformed_response",
        message: "Quiz chưa đúng định dạng: Thiếu câu hỏi. Vui lòng thử lại.",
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
          message: "Quiz chưa đúng định dạng: Phải có cấu trúc 4 lựa chọn và phải có đáp án đúng. Vui lòng thử lại.",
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
        message: filterCheck.error || "Bộ lọc chủ đề không hợp lệ. Vui lòng thử lại.",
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
        message: "Không thể tải danh sách chủ đề ôn tập. Vui lòng thử lại.",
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
        message: topicCheck.error || "Chủ đề lộ trình không hợp lệ. Vui lòng thử lại.",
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
        message: "Không thể tải lộ trình học tập: Thiếu danh sách mục. Vui lòng thử lại.",
      });
    }
    return data;
  }

  async getAccountWorkspace(accessToken: string, signal?: AbortSignal): Promise<AccountWorkspaceResponse> {
    const { data } = await this.requestJson<AccountWorkspaceResponse>("/api/learning/workspace", {
      method: "GET",
      token: accessToken,
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.session,
      externalSignal: signal,
    });
    return data;
  }

  async createQuizAttempt(
    accessToken: string,
    topic: string,
    numQuestions: number,
    mode: QuizMode = "exam",
    signal?: AbortSignal,
    options?: {
      quizGenerationMode?: QuizGenerationMode;
      allowOutOfScope?: boolean;
    },
  ): Promise<QuizAttemptResponse> {
    const topicCheck = validateTopicInput(topic, true);
    if (!topicCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: topicCheck.error || "Chủ đề quiz không hợp lệ. Vui lòng thử lại.",
      });
    }
    const countCheck = validateQuizCount(numQuestions);
    if (!countCheck.valid) {
      throw new ApiClientError({
        status: 422,
        code: "validation_error",
        message: countCheck.error || "Số lượng câu hỏi không hợp lệ.",
      });
    }
    const payloadBody: Record<string, unknown> = {
      topic: topicCheck.value,
      num_questions: countCheck.value,
      mode,
    };
    if (options?.quizGenerationMode) {
      payloadBody.quiz_generation_mode = options.quizGenerationMode;
    }
    if (options?.allowOutOfScope) {
      payloadBody.allow_out_of_scope = true;
    }
    const { data } = await this.requestJson<QuizAttemptResponse>("/api/quiz/attempts", {
      method: "POST",
      token: accessToken,
      body: JSON.stringify(payloadBody),
      timeoutSeconds: this.studyTimeouts.quiz + HTTP_TIMEOUT_MARGIN_SECONDS,
      externalSignal: signal,
    });
    return data;
  }

  async getQuizAttempt(
    accessToken: string,
    attemptId: string,
    signal?: AbortSignal,
  ): Promise<QuizAttemptResponse> {
    const { data } = await this.requestJson<QuizAttemptResponse>(`/api/quiz/attempts/${encodeURIComponent(attemptId)}`, {
      method: "GET",
      token: accessToken,
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
      externalSignal: signal,
    });
    return data;
  }

  async submitQuizAttempt(
    accessToken: string,
    attemptId: string,
    answers: QuizAnswerSubmission[],
    signal?: AbortSignal,
  ): Promise<QuizAttemptResponse> {
    const { data } = await this.requestJson<QuizAttemptResponse>(
      `/api/quiz/attempts/${encodeURIComponent(attemptId)}/submit`,
      {
        method: "POST",
        token: accessToken,
        body: JSON.stringify({ answers }),
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async listConversations(
    accessToken: string,
    limit = 20,
    offset = 0,
    signal?: AbortSignal,
  ): Promise<PaginatedResponse<ConversationSummary>> {
    const { data } = await this.requestJson<PaginatedResponse<ConversationSummary>>(
      `/api/learning/conversations?limit=${limit}&offset=${offset}`,
      {
        method: "GET",
        token: accessToken,
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async createConversation(
    accessToken: string,
    title: string,
    signal?: AbortSignal,
  ): Promise<ConversationSummary> {
    const { data } = await this.requestJson<ConversationSummary>("/api/learning/conversations", {
      method: "POST",
      token: accessToken,
      body: JSON.stringify({ title }),
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
      externalSignal: signal,
    });
    return data;
  }

  async getConversation(
    accessToken: string,
    conversationId: string,
    signal?: AbortSignal,
  ): Promise<ConversationDetail> {
    const { data } = await this.requestJson<ConversationDetail>(
      `/api/learning/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: "GET",
        token: accessToken,
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async appendChatMessage(
    accessToken: string,
    conversationId: string,
    payload: {
      role: "user" | "assistant";
      content: string;
      citations?: unknown[];
      generation_mode?: string | null;
      generation_error?: string | null;
      provenance?: string | null;
      topic_hint?: string | null;
    },
    signal?: AbortSignal,
  ): Promise<PersistedChatMessage> {
    const { data } = await this.requestJson<PersistedChatMessage>(
      `/api/learning/conversations/${encodeURIComponent(conversationId)}/messages`,
      {
        method: "POST",
        token: accessToken,
        body: JSON.stringify(payload),
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async deleteConversation(
    accessToken: string,
    conversationId: string,
    signal?: AbortSignal,
  ): Promise<{ deleted: boolean }> {
    const { data } = await this.requestJson<{ deleted: boolean }>(
      `/api/learning/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: "DELETE",
        token: accessToken,
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async listQuizHistory(
    accessToken: string,
    limit = 20,
    offset = 0,
    signal?: AbortSignal,
  ): Promise<PaginatedResponse<QuizHistoryItem>> {
    const { data } = await this.requestJson<PaginatedResponse<QuizHistoryItem>>(
      `/api/learning/quiz-history?limit=${limit}&offset=${offset}`,
      {
        method: "GET",
        token: accessToken,
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async listTutorHistory(
    accessToken: string,
    limit = 20,
    offset = 0,
    signal?: AbortSignal,
  ): Promise<PaginatedResponse<TutorInteractionItem>> {
    const { data } = await this.requestJson<PaginatedResponse<TutorInteractionItem>>(
      `/api/learning/tutor-history?limit=${limit}&offset=${offset}`,
      {
        method: "GET",
        token: accessToken,
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async saveRoadmap(
    accessToken: string,
    payload: {
      topic: string;
      title?: string;
      items: Array<{
        id?: string;
        item_key?: string;
        title: string;
        objective: string;
        prerequisites?: string[];
        key_knowledge?: string[];
      }>;
      snapshot?: Record<string, unknown>;
    },
    signal?: AbortSignal,
  ): Promise<SavedRoadmap> {
    const { data } = await this.requestJson<SavedRoadmap>("/api/learning/roadmaps", {
      method: "POST",
      token: accessToken,
      body: JSON.stringify(payload),
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
      externalSignal: signal,
    });
    return data;
  }

  async toggleRoadmapItem(
    accessToken: string,
    roadmapId: string,
    itemKey: string,
    completed: boolean,
    signal?: AbortSignal,
  ): Promise<SavedRoadmap> {
    const { data } = await this.requestJson<SavedRoadmap>(
      `/api/learning/roadmaps/${encodeURIComponent(roadmapId)}/items/${encodeURIComponent(itemKey)}`,
      {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify({ completed }),
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async deleteRoadmap(
    accessToken: string,
    roadmapId: string,
    signal?: AbortSignal,
  ): Promise<{ deleted: boolean }> {
    const { data } = await this.requestJson<{ deleted: boolean }>(
      `/api/learning/roadmaps/${encodeURIComponent(roadmapId)}`,
      {
        method: "DELETE",
        token: accessToken,
        timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
        externalSignal: signal,
      },
    );
    return data;
  }

  async getPersonalDashboard(
    accessToken: string,
    signal?: AbortSignal,
  ): Promise<PersonalDashboardResponse> {
    const { data } = await this.requestJson<PersonalDashboardResponse>("/api/learning/dashboard", {
      method: "GET",
      token: accessToken,
      timeoutSeconds: DEFAULT_TIMEOUTS_SECONDS.documents,
      externalSignal: signal,
    });
    return data;
  }
}

export const apiClient = new DsaApiClient();
