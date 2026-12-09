import { http, HttpResponse } from "msw";

export const authEndpoint = (path: string) => new RegExp(`/api/auth/${path}$`);
export const authFailure = (status: number, code: string, headers?: HeadersInit) =>
  HttpResponse.json({ detail: { code, message: "Backend error" } }, { status, headers });

// Test-only auth fixtures; the Vite MSW browser setup retains its study-only handlers.
export const authHandlers = [
  http.post(authEndpoint("refresh"), () => authFailure(401, "invalid_refresh_token")),
];
