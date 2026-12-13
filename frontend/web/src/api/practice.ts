import { API_BASE_URL } from "@/api/config";
import type { AuthStore } from "@/auth/store";
import { asRecord } from "@/auth/types";
import { parseAccepted, parseCapabilities, parseExecution, parseHistory } from "./practiceExecutionParsing";
import type { ExecutionInput, ExecutionKind } from "@/types/practiceWorkspace";
import {
  DIFFICULTIES,
  SUPPORTED_LANGUAGES,
  type Difficulty,
  type ProblemDetail,
  type ProblemListItem,
  type ProblemListParams,
  type ProblemPage,
  type ProblemTopic,
  type PublicExample,
  type StarterCode,
  type SupportedLanguage,
  type TopicSummary,
} from "@/types/practice";

export type PracticeErrorCode =
  | "invalid_access_token"
  | "forbidden"
  | "problem_not_found"
  | "invalid_input"
  | "practice_unavailable"
  | "auth_unavailable"
  | "network_error"
  | "timeout"
  | "aborted"
  | "invalid_response"
  | "execution_unavailable"
  | "execution_not_found"
  | "version_unavailable"
  | "idempotency_conflict"
  | "account_busy"
  | "queue_full"
  | "rate_limited"
  | "request_too_large";

const PRACTICE_ERROR_COPY: Record<PracticeErrorCode, string> = {
  execution_unavailable: "Dịch vụ chấm bài hiện chưa khả dụng.",
  execution_not_found: "Kết quả này không còn khả dụng.",
  version_unavailable: "Phiên bản bài tập đã thay đổi. Hãy tải lại trang.",
  idempotency_conflict: "Yêu cầu này xung đột với lần gửi trước.",
  account_busy: "Tài khoản đang có một bài chạy hoặc chấm.",
  queue_full: "Hàng đợi đã đầy. Hãy thử lại sau.",
  rate_limited: "Bạn đã gửi quá nhiều yêu cầu. Hãy thử lại sau.",
  request_too_large: "Yêu cầu vượt quá dung lượng cho phép.",
  invalid_access_token: "Phiên đăng nhập đã hết hạn hoặc không hợp lệ. Vui lòng đăng nhập lại.",
  forbidden: "Tài khoản của bạn không có quyền truy cập mục Luyện Code.",
  problem_not_found: "Không tìm thấy bài tập yêu cầu hoặc bài tập không còn khả dụng.",
  invalid_input: "Tham số tìm kiếm hoặc bộ lọc không hợp lệ. Vui lòng kiểm tra lại.",
  practice_unavailable: "Kho bài tập Luyện Code hiện tạm thời không khả dụng. Vui lòng thử lại sau.",
  auth_unavailable: "Dịch vụ xác thực tài khoản hiện không khả dụng. Vui lòng thử lại sau.",
  network_error: "Không thể kết nối đến máy chủ. Vui lòng kiểm tra lại kết nối mạng.",
  timeout: "Yêu cầu tải dữ liệu Luyện Code quá thời gian chờ. Vui lòng thử lại.",
  aborted: "Đã hủy yêu cầu.",
  invalid_response: "Máy chủ trả về dữ liệu bài tập không đúng định dạng. Vui lòng thử lại.",
};

const STATUS_FALLBACK_CODE: Record<number, PracticeErrorCode> = {
  401: "invalid_access_token",
  403: "forbidden",
  404: "problem_not_found",
  422: "invalid_input",
  503: "practice_unavailable",
};

const PRACTICE_TIMEOUT_MS = 15_000;

export class PracticeApiError extends Error {
  readonly status: number;
  readonly code: PracticeErrorCode;

  constructor(status: number, code: PracticeErrorCode, message?: string) {
    super(message ?? PRACTICE_ERROR_COPY[code] ?? "Không thể tải dữ liệu Luyện Code. Vui lòng thử lại.");
    this.name = "PracticeApiError";
    this.status = status;
    this.code = code;
  }
}

export function isPracticeUnauthorized(error: unknown): boolean {
  return error instanceof PracticeApiError && error.status === 401;
}

function isDifficulty(value: unknown): value is Difficulty {
  return typeof value === "string" && (DIFFICULTIES as readonly string[]).includes(value);
}

function isSupportedLanguage(value: unknown): value is SupportedLanguage {
  return typeof value === "string" && (SUPPORTED_LANGUAGES as readonly string[]).includes(value);
}

function parseTopic(value: unknown): ProblemTopic | null {
  const { slug, label } = asRecord(value);
  if (typeof slug !== "string" || !slug || typeof label !== "string" || !label) return null;
  return { slug, label };
}

function parseTopicSummary(value: unknown): TopicSummary | null {
  const topic = parseTopic(value);
  const { problem_count } = asRecord(value);
  if (!topic || typeof problem_count !== "number" || !Number.isInteger(problem_count) || problem_count < 1) {
    return null;
  }
  return { ...topic, problem_count };
}

function parseProblemListItem(value: unknown): ProblemListItem | null {
  const { id, slug, title, difficulty, topics } = asRecord(value);
  if (
    typeof id !== "string" ||
    !id ||
    typeof slug !== "string" ||
    !slug ||
    typeof title !== "string" ||
    !title ||
    !isDifficulty(difficulty) ||
    !Array.isArray(topics)
  ) {
    return null;
  }
  const parsedTopics: ProblemTopic[] = [];
  for (const item of topics) {
    const parsed = parseTopic(item);
    if (!parsed) return null;
    parsedTopics.push(parsed);
  }
  return { id, slug, title, difficulty, topics: parsedTopics };
}

function parseProblemPage(value: unknown): ProblemPage | null {
  const { items, total, page, page_size } = asRecord(value);
  if (
    !Array.isArray(items) ||
    typeof total !== "number" ||
    !Number.isInteger(total) ||
    total < 0 ||
    typeof page !== "number" ||
    !Number.isInteger(page) ||
    page < 1 ||
    typeof page_size !== "number" ||
    !Number.isInteger(page_size) ||
    page_size < 1
  ) {
    return null;
  }
  const parsedItems: ProblemListItem[] = [];
  for (const item of items) {
    const parsed = parseProblemListItem(item);
    if (!parsed) return null;
    parsedItems.push(parsed);
  }
  return { items: parsedItems, total, page, page_size };
}

function parseStarterCode(value: unknown): StarterCode | null {
  const { language, source_code } = asRecord(value);
  if (!isSupportedLanguage(language) || typeof source_code !== "string" || !source_code.trim()) {
    return null;
  }
  return { language, source_code };
}

function parsePublicExample(value: unknown): PublicExample | null {
  const { position, stdin, expected_stdout, explanation_md } = asRecord(value);
  if (
    typeof position !== "number" ||
    !Number.isInteger(position) ||
    position < 1 ||
    typeof stdin !== "string" ||
    typeof expected_stdout !== "string" ||
    (explanation_md !== null && explanation_md !== undefined && typeof explanation_md !== "string")
  ) {
    return null;
  }
  return {
    position,
    stdin,
    expected_stdout,
    explanation_md: typeof explanation_md === "string" ? explanation_md : null,
  };
}

function parseProblemDetail(value: unknown): ProblemDetail | null {
  const base = parseProblemListItem(value);
  if (!base) return null;
  const {
    version_id,
    version,
    description_md,
    input_md,
    output_md,
    constraints_md,
    cpu_limit_ms,
    memory_limit_kib,
    languages,
    examples,
  } = asRecord(value);
  if (
    typeof version_id !== "string" ||
    !version_id ||
    typeof version !== "number" ||
    !Number.isInteger(version) ||
    version < 1 ||
    typeof description_md !== "string" ||
    typeof input_md !== "string" ||
    typeof output_md !== "string" ||
    typeof constraints_md !== "string" ||
    typeof cpu_limit_ms !== "number" ||
    !Number.isInteger(cpu_limit_ms) ||
    cpu_limit_ms < 1 ||
    typeof memory_limit_kib !== "number" ||
    !Number.isInteger(memory_limit_kib) ||
    memory_limit_kib < 1 ||
    !Array.isArray(languages) ||
    !Array.isArray(examples)
  ) {
    return null;
  }

  const parsedLanguages: StarterCode[] = [];
  for (const item of languages) {
    // Older catalog deployments may still return these inactive profiles.
    const { language } = asRecord(item);
    if (language === "cpp20" || language === "cpp23") continue;
    const parsed = parseStarterCode(item);
    if (!parsed) return null;
    parsedLanguages.push(parsed);
  }

  const parsedExamples: PublicExample[] = [];
  for (const item of examples) {
    const parsed = parsePublicExample(item);
    if (!parsed) return null;
    parsedExamples.push(parsed);
  }

  return {
    ...base,
    version_id,
    version,
    description_md,
    input_md,
    output_md,
    constraints_md,
    cpu_limit_ms,
    memory_limit_kib,
    languages: parsedLanguages,
    examples: parsedExamples,
  };
}

function mapErrorCode(status: number, payload: unknown): PracticeErrorCode {
  const rawCode = asRecord(asRecord(payload).detail).code;
  if (typeof rawCode === "string" && Object.hasOwn(PRACTICE_ERROR_COPY, rawCode)) {
    return rawCode as PracticeErrorCode;
  }
  return STATUS_FALLBACK_CODE[status] ?? "practice_unavailable";
}

function buildProblemsQuery(params?: ProblemListParams): string {
  if (!params) return "";
  const search = new URLSearchParams();
  if (typeof params.q === "string" && params.q.trim().length > 0) {
    search.set("q", params.q.trim());
  }
  if (params.difficulty) {
    search.set("difficulty", params.difficulty);
  }
  if (typeof params.topic === "string" && params.topic.trim().length > 0) {
    search.set("topic", params.topic.trim());
  }
  if (params.page !== undefined) {
    search.set("page", String(params.page));
  }
  if (params.page_size !== undefined) {
    search.set("page_size", String(params.page_size));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function createPracticeApi(auth: AuthStore, base = API_BASE_URL) {
  const normalizedBase = base.replace(/\/+$/, "");

  async function requestJson(path: string, externalSignal?: AbortSignal,
    submission?: { input: ExecutionInput; key: string }): Promise<unknown> {
    return auth.requestWithAccess(async (accessToken) => {
      const controller = new AbortController();
      let timedOut = false;

      const timeoutId = window.setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, PRACTICE_TIMEOUT_MS);

      const onExternalAbort = () => controller.abort();
      if (externalSignal) {
        if (externalSignal.aborted) {
          window.clearTimeout(timeoutId);
          throw new PracticeApiError(0, "aborted");
        }
        externalSignal.addEventListener("abort", onExternalAbort, { once: true });
      }

      try {
        const response = await fetch(`${normalizedBase}/api/practice${path}`, {
          method: submission ? "POST" : "GET",
          body: submission ? JSON.stringify(submission.input) : undefined,
          credentials: "omit",
          cache: "no-store",
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${accessToken}`,
            ...(submission ? { "Content-Type": "application/json", "Idempotency-Key": submission.key } : {}),
          },
          signal: controller.signal,
        });

        const data: unknown = await response.json().catch(() => undefined);
        if (!response.ok) {
          throw new PracticeApiError(response.status, mapErrorCode(response.status, data));
        }
        if (response.status !== (submission ? 202 : 200) || data === undefined) {
          throw new PracticeApiError(0, "invalid_response");
        }
        return data;
      } catch (error) {
        if (error instanceof PracticeApiError) throw error;
        if (
          error &&
          typeof error === "object" &&
          "name" in error &&
          (error as { name: string }).name === "AbortError"
        ) {
          throw new PracticeApiError(0, timedOut ? "timeout" : "aborted");
        }
        throw new PracticeApiError(0, "network_error");
      } finally {
        window.clearTimeout(timeoutId);
        externalSignal?.removeEventListener("abort", onExternalAbort);
      }
    }, isPracticeUnauthorized);
  }

  function validate<T>(value: unknown, parse: (value: unknown) => T | null): T {
    const parsed = parse(value);
    if (!parsed) throw new PracticeApiError(0, "invalid_response");
    return parsed;
  }

  return {
    async getExecutionCapabilities(signal?: AbortSignal) {
      return validate(await requestJson("/execution-capabilities", signal), parseCapabilities);
    },
    async createExecution(kind: ExecutionKind, input: ExecutionInput, key: string, signal?: AbortSignal) {
      return validate(await requestJson(`/${kind}`, signal, { input, key }), parseAccepted);
    },
    async getExecution(id: string, signal?: AbortSignal) {
      return validate(await requestJson(`/executions/${encodeURIComponent(id)}`, signal), parseExecution);
    },
    async getSubmissionHistory(problemId: string, cursor: string | null, signal?: AbortSignal) {
      const params = new URLSearchParams({ problemId });
      if (cursor) params.set("cursor", cursor);
      return validate(await requestJson(`/submissions?${params}`, signal), parseHistory);
    },
    async listProblems(params?: ProblemListParams, signal?: AbortSignal): Promise<ProblemPage> {
      const data = await requestJson(`/problems${buildProblemsQuery(params)}`, signal);
      const parsed = parseProblemPage(data);
      if (!parsed) throw new PracticeApiError(0, "invalid_response");
      return parsed;
    },

    async getProblem(slug: string, signal?: AbortSignal): Promise<ProblemDetail> {
      const trimmed = slug.trim();
      if (!trimmed) throw new PracticeApiError(404, "problem_not_found");
      const data = await requestJson(`/problems/${encodeURIComponent(trimmed)}`, signal);
      const parsed = parseProblemDetail(data);
      if (!parsed) throw new PracticeApiError(0, "invalid_response");
      return parsed;
    },

    async listTopics(signal?: AbortSignal): Promise<TopicSummary[]> {
      const data = await requestJson("/topics", signal);
      if (!Array.isArray(data)) throw new PracticeApiError(0, "invalid_response");
      const parsed: TopicSummary[] = [];
      for (const item of data) {
        const topic = parseTopicSummary(item);
        if (!topic) throw new PracticeApiError(0, "invalid_response");
        parsed.push(topic);
      }
      return parsed;
    },
  };
}

export type PracticeApi = ReturnType<typeof createPracticeApi>;
