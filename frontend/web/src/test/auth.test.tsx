import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppProviders } from "@/App";
import { AuthError, authApi, createAuthApi } from "@/auth/api";
import { AuthStore } from "@/auth/store";
import { validPassword } from "@/auth/types";
import { server } from "@/mocks/server";
import { resetMockBackend } from "@/mocks/state";
import { authEndpoint, authFailure } from "./auth-handlers";

const email = "student@example.com";
const password = "a sufficiently long password";
const challenge = "A".repeat(43);
const account = {
  id: "11c23af9-00d1-4b95-8b61-a66128754ced",
  email, role: "user" as const, status: "active" as const,
  verified_at: "2026-12-08T03:00:00Z", created_at: "2026-12-08T02:55:00Z", updated_at: "2026-12-08T03:00:00Z",
};
const token = (expires_in = 900) => ({ access_token: "example.access.jwt", token_type: "Bearer", expires_in, user: account });
const accepted = () => HttpResponse.json({ message: "accepted" }, { status: 202 });
const empty = () => new HttpResponse(null, { status: 204 });

function setup(path: string) {
  const user = userEvent.setup();
  window.history.replaceState(null, "", path);
  render(<MemoryRouter initialEntries={[path]}><AppProviders /></MemoryRouter>);
  return user;
}

const main = () => within(screen.getByRole("main"));

beforeEach(() => resetMockBackend({ seedFirstSession: false }));

describe("Auth forms and Study Session", () => {
  it("validates new password boundaries and accepts registration without announcing account existence", async () => {
    for (const length of [14, 15, 128, 129]) expect(validPassword("💡".repeat(length), true)).toBe(length === 15 || length === 128);
    const register = vi.fn();
    server.use(http.post(authEndpoint("register"), async ({ request }) => {
      register(await request.json());
      return accepted();
    }));
    const user = setup("/register");
    await user.type(main().getByLabelText("Email"), email);
    await user.type(main().getByLabelText("Mật khẩu mới"), "a".repeat(14));
    await user.click(main().getByRole("button", { name: "Đăng ký" }));
    expect(await main().findByRole("alert")).toHaveTextContent("15 đến 128 ký tự");
    expect(register).not.toHaveBeenCalled();
    await user.type(main().getByLabelText("Mật khẩu mới"), "a");
    await user.click(main().getByRole("button", { name: "Đăng ký" }));
    expect(await main().findByText(/Nếu yêu cầu hợp lệ/)).toBeVisible();
    expect(register).toHaveBeenCalledWith({ email, password: "a".repeat(15) });
  });

  it("logs in, fetches profile, changes password and keeps the Study Session", async () => {
    const me = vi.fn();
    const change = vi.fn();
    server.use(
      http.post(authEndpoint("login"), async ({ request }) => {
        expect(request.credentials).toBe("include");
        expect(request.headers.get("X-CSRF-Protection")).toBe("1");
        expect(await request.json()).toEqual({ email, password });
        return HttpResponse.json(token());
      }),
      http.get(authEndpoint("me"), ({ request }) => {
        me(request.headers.get("Authorization"), request.credentials);
        return HttpResponse.json(account);
      }),
      http.post(authEndpoint("change-password"), async ({ request }) => {
        change(await request.json(), request.headers.get("X-CSRF-Protection"));
        return empty();
      }),
    );
    const user = setup("/login");
    await waitFor(() => expect(sessionStorage.getItem("dsa_active_study_session")).toBeTruthy());
    const study = sessionStorage.getItem("dsa_active_study_session");
    await user.type(main().getByLabelText("Email"), email);
    await user.type(main().getByLabelText("Mật khẩu", { exact: true }), password);
    await user.click(main().getByRole("button", { name: "Đăng nhập" }));
    expect(await main().findByText("Đang hoạt động")).toBeVisible();
    await waitFor(() => expect(me).toHaveBeenCalledWith("Bearer example.access.jwt", "omit"));
    expect(screen.getByRole("button", { name: "Menu tài khoản" })).toHaveTextContent(email);
    expect(JSON.stringify(Object.values(localStorage))).not.toContain("example.access.jwt");
    expect(JSON.stringify(Object.values(sessionStorage))).not.toContain("example.access.jwt");
    await user.type(main().getByLabelText("Mật khẩu hiện tại"), password);
    await user.type(main().getByLabelText("Mật khẩu mới"), "another sufficient password");
    await user.click(main().getByRole("button", { name: "Lưu mật khẩu mới" }));
    expect(await main().findByText(/Đã đổi mật khẩu và thu hồi/)).toBeVisible();
    expect(change).toHaveBeenCalledWith({ current_password: password, new_password: "another sufficient password" }, "1");
    expect(sessionStorage.getItem("dsa_active_study_session")).toBe(study);
  });

  it.each(["verify-email", "reset-password"])("scrubs the %s URL fragment and handles 204", async (path) => {
    const submit = vi.fn();
    server.use(http.post(authEndpoint(path), async ({ request }) => {
      submit(await request.json());
      return empty();
    }), http.post(authEndpoint("logout"), () => empty()));
    const user = setup(`/${path}#token=${challenge}`);
    const verify = path === "verify-email";
    await user.type(await main().findByLabelText(verify ? "Mật khẩu tài khoản" : "Mật khẩu mới"), password);
    expect(location.hash).toBe("");
    await user.click(main().getByRole("button", { name: verify ? "Xác minh email" : "Đặt lại mật khẩu" }));
    expect(await main().findByText(verify ? /Đã xác minh email/ : /Đã đặt lại mật khẩu/)).toBeVisible();
    expect(submit).toHaveBeenCalledWith({ token: challenge, [verify ? "password" : "new_password"]: password });
  });

  it("handles forgot-password and preserves the Retry-After cooldown for resend", async () => {
    server.use(
      http.post(authEndpoint("forgot-password"), () => accepted()),
      http.post(authEndpoint("resend-verification"), () => authFailure(429, "rate_limited", { "Retry-After": "30" })),
    );
    const user = setup("/forgot-password");
    await user.type(main().getByLabelText("Email"), email);
    await user.click(main().getByRole("button", { name: "Gửi liên kết đặt lại mật khẩu" }));
    expect(await main().findByText(/Nếu yêu cầu hợp lệ/)).toBeVisible();
    await user.click(main().getByRole("link", { name: "Quay lại đăng nhập" }));
    await user.type(main().getByLabelText("Email"), email);
    const resend = main().getByRole("button", { name: "Gửi lại thư xác minh" });
    await user.click(resend);
    expect(await main().findByRole("timer")).toHaveTextContent("30 giây");
    expect(resend).toBeDisabled();
  });

  it("opens account pages when creating a Study Session fails", async () => {
    server.use(http.post(/\/api\/sessions$/, () => HttpResponse.json({}, { status: 503 })));
    setup("/login");
    expect(await main().findByLabelText("Email")).toBeVisible();
    expect(main().queryByText("Không thể khởi tạo phiên học với Backend")).not.toBeInTheDocument();
  });
});

describe("Auth lifecycle and API errors", () => {
  it.each([[401, "invalid_credentials"], [403, "csrf_failed"], [422, "invalid_input"], [429, "rate_limited"], [503, "auth_unavailable"]])(
    "maps HTTP %s to a redacted typed error",
    async (status, code) => {
      server.use(http.post(authEndpoint("login"), () => authFailure(status, code, { "Retry-After": "10" })));
      const request = authApi.login(email, password);
      await expect(request).rejects.toMatchObject({ status, code, retryAfter: 10 });
      await expect(request).rejects.not.toThrow("Backend error");
    },
  );

  it("uses one refresh per tab and serializes rotations across tabs", async () => {
    let active = 0;
    let maxActive = 0;
    const refresh = vi.fn(async () => {
      active += 1;
      maxActive = Math.max(active, maxActive);
      await new Promise((resolve) => setTimeout(resolve, 5));
      active -= 1;
      return HttpResponse.json(token());
    });
    server.use(http.post(authEndpoint("refresh"), refresh));
    const firstTab = new AuthStore();
    const otherTab = new AuthStore();
    const request = firstTab.refresh();
    expect(firstTab.refresh()).toBe(request);
    await Promise.all([request, otherTab.refresh()]);
    expect(maxActive).toBe(1);
    expect(refresh).toHaveBeenCalledTimes(2);
  });

  it.each([0, 900])("refreshes a stale token and never retries more than once", async (lifetime) => {
    const refresh = vi.fn(() => HttpResponse.json(token()));
    const profile = vi.fn(() => authFailure(401, "invalid_access_token"));
    server.use(http.post(authEndpoint("login"), () => HttpResponse.json(token(lifetime))),
      http.post(authEndpoint("refresh"), refresh), http.get(authEndpoint("me"), profile));
    const store = new AuthStore();
    await store.login(email, password);
    await expect(store.loadProfile()).rejects.toBeInstanceOf(AuthError);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(profile).toHaveBeenCalledTimes(lifetime ? 2 : 1);
    expect(store.getSnapshot().status).toBe("anonymous");
  });

  it("revokes through both logout routes and ignores a stale refresh after logout intent", async () => {
    let finish!: () => void;
    const slow = new Promise<void>((resolve) => { finish = resolve; });
    const refresh = vi.fn(async () => { await slow; return HttpResponse.json(token()); });
    const revoke = vi.fn(() => empty());
    const revokeAll = vi.fn(({ request }: { request: Request }) => {
      expect(request.headers.get("Authorization")).toBe("Bearer example.access.jwt");
      expect(request.headers.get("X-CSRF-Protection")).toBe("1");
      return empty();
    });
    server.use(http.post(authEndpoint("refresh"), refresh), http.post(authEndpoint("logout"), revoke),
      http.post(authEndpoint("logout-all"), revokeAll), http.post(authEndpoint("login"), () => HttpResponse.json(token())));
    const store = new AuthStore(createAuthApi());
    const pending = store.refresh().catch(() => undefined);
    await waitFor(() => expect(refresh).toHaveBeenCalled());
    const quitting = store.logout();
    finish();
    await Promise.all([pending, quitting]);
    expect(store.getSnapshot().status).toBe("anonymous");
    expect(revoke).toHaveBeenCalledOnce();
    await store.login(email, password);
    await store.logout(true);
    expect(revokeAll).toHaveBeenCalledOnce();
    expect(store.getSnapshot().status).toBe("anonymous");
  });

  it("executes requestWithAccess using in-memory JWT, refreshes on expiry or 401 once, and protects against session change", async () => {
    const refresh = vi.fn(() => HttpResponse.json({
      ...token(900),
      access_token: "fresh.access.jwt",
    }));
    server.use(
      http.post(authEndpoint("login"), () => HttpResponse.json(token(900))),
      http.post(authEndpoint("refresh"), refresh),
      http.post(authEndpoint("logout"), () => empty()),
    );
    const store = new AuthStore(createAuthApi());
    await store.login(email, password);

    // Snapshot never exposes accessToken
    expect("accessToken" in store.getSnapshot()).toBe(false);
    expect(JSON.stringify(store.getSnapshot())).not.toContain("example.access.jwt");

    // Retries once when custom unauthorized predicate matches 401
    const seenTokens: string[] = [];
    const result = await store.requestWithAccess(
      async (jwt) => {
        seenTokens.push(jwt);
        if (seenTokens.length === 1) throw { status: 401 };
        return "ok";
      },
      (err) => typeof err === "object" && err !== null && "status" in err && (err as { status: number }).status === 401,
    );
    expect(result).toBe("ok");
    expect(seenTokens).toEqual(["example.access.jwt", "fresh.access.jwt"]);
    expect(refresh).toHaveBeenCalledTimes(1);

    // Non-401 error does NOT clear auth state
    await expect(
      store.requestWithAccess(async () => { throw new Error("server_down"); }),
    ).rejects.toThrow("server_down");
    expect(store.getSnapshot().status).toBe("authenticated");

    // Unrecoverable 401 clears auth state without infinite retry
    await expect(
      store.requestWithAccess(
        async () => { throw { status: 401 }; },
        (err) => typeof err === "object" && err !== null && "status" in err && (err as { status: number }).status === 401,
      ),
    ).rejects.toEqual({ status: 401 });
    expect(refresh).toHaveBeenCalledTimes(2);
    expect(store.getSnapshot().status).toBe("anonymous");

    // Rejects stale in-flight response if user logs out before completion
    await store.login(email, password);
    let resolveWork!: (val: string) => void;
    const workPromise = new Promise<string>((resolve) => { resolveWork = resolve; });
    const inflight = store.requestWithAccess(() => workPromise);
    await store.logout();
    resolveWork("stale-data");
    await expect(inflight).rejects.toMatchObject({ status: 401, code: "session_changed" });
    expect(store.getSnapshot().status).toBe("anonymous");
  });
});
