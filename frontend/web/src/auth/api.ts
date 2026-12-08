import { USE_MOCK_API } from "@/api/client";
import {
  asRecord, isEmailToken, parseAccessSession, parseAccount, validEmail, validPassword,
  type AccessSession, type Account,
} from "./types";

const COPY: Record<string, string> = {
  invalid_credentials: "Email hoặc mật khẩu chưa đúng, hoặc tài khoản chưa sẵn sàng. Bạn có thể yêu cầu gửi lại thư xác minh.",
  invalid_access_token: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
  invalid_refresh_token: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
  invalid_email_token: "Liên kết không hợp lệ, đã hết hạn hoặc mật khẩu xác minh chưa đúng. Hãy kiểm tra thông tin hoặc yêu cầu liên kết mới.",
  invalid_current_password: "Mật khẩu hiện tại chưa đúng.",
  csrf_failed: "Yêu cầu xác thực bị chặn. Hãy tải lại trang từ địa chỉ ứng dụng được phép.",
  forbidden: "Tài khoản của bạn không có quyền thực hiện thao tác này.",
  invalid_input: "Vui lòng kiểm tra lại thông tin trong biểu mẫu.",
  rate_limited: "Bạn đã thử quá nhiều lần. Vui lòng đợi trước khi thử lại.",
  auth_unavailable: "Dịch vụ tài khoản hiện không khả dụng. Vui lòng thử lại sau.",
  session_changed: "Tài khoản trong trình duyệt đã thay đổi. Vui lòng mở lại trang tài khoản.",
  lock_unavailable: "Trình duyệt cần hỗ trợ khóa giữa các tab. Hãy mở ứng dụng qua HTTPS hoặc localhost.",
  invalid_response: "Dịch vụ tài khoản trả về dữ liệu không hợp lệ. Vui lòng thử lại sau.",
};

const FALLBACK_CODE: Record<number, string> = {
  401: "invalid_access_token", 403: "forbidden", 422: "invalid_input", 429: "rate_limited", 503: "auth_unavailable",
};

export class AuthError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly retryAfter = 0,
  ) {
    super(COPY[code] ?? COPY[FALLBACK_CODE[status]] ?? "Không thể hoàn tất thao tác tài khoản. Vui lòng thử lại.");
    this.name = "AuthError";
  }
}

function retryDelay(value: string | null): number {
  if (!value) return 0;
  const seconds = /^\d+$/.test(value) ? Number(value) : Math.ceil((Date.parse(value) - Date.now()) / 1000);
  return Number.isFinite(seconds) ? Math.max(0, Math.min(2_147_000, seconds)) : 0;
}

const COOKIE_OPERATIONS = new Set(["login", "refresh", "logout", "logout-all", "change-password"]);
const baseUrl = USE_MOCK_API ? "" : (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

export function createAuthApi(base = baseUrl) {
  async function request(operation: string, expected: number, body?: object, accessToken?: string): Promise<unknown> {
    const headers = new Headers();
    const withCookie = COOKIE_OPERATIONS.has(operation);
    if (withCookie) headers.set("X-CSRF-Protection", "1");
    if (body) headers.set("Content-Type", "application/json");
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    let response: Response;
    try {
      response = await fetch(`${base}/api/auth/${operation}`, {
        method: operation === "me" ? "GET" : "POST",
        credentials: withCookie ? "include" : "omit",
        headers,
        body: body ? JSON.stringify(body) : undefined,
        signal: AbortSignal.timeout(15000),
        cache: "no-store",
      });
    } catch {
      throw new AuthError(0, "auth_unavailable");
    }
    if (expected === 204 && response.status === 204) return;
    const data: unknown = await response.json().catch(() => undefined);
    if (!response.ok) {
      const rawCode = asRecord(asRecord(data).detail).code;
      const code = typeof rawCode === "string" && Object.hasOwn(COPY, rawCode)
        ? rawCode : FALLBACK_CODE[response.status] ?? "auth_unavailable";
      throw new AuthError(response.status, code, retryDelay(response.headers.get("Retry-After")));
    }
    if (response.status !== expected) throw new AuthError(0, "invalid_response");
    return data;
  }

  function validate(...test: boolean[]) {
    if (!test.every(Boolean)) throw new AuthError(422, "invalid_input");
  }

  async function accepted(operation: string, email: string, password?: string): Promise<void> {
    validate(validEmail(email), password === undefined || validPassword(password, true));
    const data = await request(operation, 202, { email: email.trim(), ...(password === undefined ? {} : { password }) });
    if (typeof asRecord(data).message !== "string") throw new AuthError(0, "invalid_response");
  }

  async function token(operation: "login" | "refresh", body?: object): Promise<AccessSession> {
    const result = parseAccessSession(await request(operation, 200, body));
    if (!result) throw new AuthError(0, "invalid_response");
    return result;
  }

  return {
    register: (email: string, password: string) => accepted("register", email, password),
    resend: (email: string) => accepted("resend-verification", email),
    forgot: (email: string) => accepted("forgot-password", email),
    async verify(challenge: string, password: string) {
      validate(isEmailToken(challenge), validPassword(password));
      await request("verify-email", 204, { token: challenge, password });
    },
    async reset(challenge: string, password: string) {
      validate(isEmailToken(challenge), validPassword(password, true));
      await request("reset-password", 204, { token: challenge, new_password: password });
    },
    async login(email: string, password: string) {
      validate(validEmail(email), validPassword(password));
      return token("login", { email: email.trim(), password });
    },
    refresh: () => token("refresh"),
    async logout() { await request("logout", 204); },
    async logoutAll(accessToken: string) { await request("logout-all", 204, undefined, accessToken); },
    async me(accessToken: string): Promise<Account> {
      const user = parseAccount(await request("me", 200, undefined, accessToken));
      if (!user) throw new AuthError(0, "invalid_response");
      return user;
    },
    async changePassword(accessToken: string, current: string, password: string) {
      validate(validPassword(current), validPassword(password, true));
      await request("change-password", 204, { current_password: current, new_password: password }, accessToken);
    },
  };
}

export type AuthApi = ReturnType<typeof createAuthApi>;
export const authApi = createAuthApi();
