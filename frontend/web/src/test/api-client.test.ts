import { http, HttpResponse, type JsonBodyType } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DsaApiClient } from "@/api/client";
import { server } from "@/mocks/server";
import { createMockSession, resetMockBackend } from "@/mocks/state";

describe("DsaApiClient", () => {
  beforeEach(() => {
    resetMockBackend({ seedFirstSession: false });
  });

  it("reads study_request_timeouts from /health", async () => {
    server.use(
      http.get(/\/health$/, () =>
        HttpResponse.json({
          status: "healthy",
          service: "test",
          environment: "test",
          version: "1.0.0",
          study_request_timeouts: { chat: 75, quiz: 180, revision: 200 },
        }),
      ),
    );
    const client = new DsaApiClient({ baseUrl: "http://localhost" });
    await client.checkHealth();
    expect(client.getTimeouts()).toEqual({ chat: 75, quiz: 180, revision: 200 });
  });

  it("sends Bearer token without injecting arbitrary workspace_id/corpus_id and uses topic_filter", async () => {
    const session = createMockSession(true);
    let seenAuth = "";
    let seenBody: Record<string, unknown> = {};

    server.use(
      http.post(/\/api\/study-topics$/, async ({ request }) => {
        seenAuth = request.headers.get("Authorization") || "";
        seenBody = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({
          workspace_id: session.workspace_id,
          corpus_id: session.corpus_id,
          topic_filter: "Tree",
          topics: [],
          total: 0,
          supported_count: 0,
          mentioned_only_count: 0,
          uncertain_count: 0,
          warnings: [],
          extraction_version: "state3-v1",
          llm_calls: 0,
          cache_hit: false,
        });
      }),
    );

    const client = new DsaApiClient({ baseUrl: "http://localhost" });
    await client.getStudyTopics(session.token, { topic_filter: "Tree", include_mentioned_only: false });

    expect(seenAuth).toBe(`Bearer ${session.token}`);
    expect(seenBody).toEqual({ topic_filter: "Tree", include_mentioned_only: false });
    expect("topic" in seenBody).toBe(false);
    expect("workspace_id" in seenBody).toBe(false);
  });

  it("distinguishes HTTP 200 deleted from HTTP 202 pending cleanup", async () => {
    const s1 = createMockSession(false);
    const s2 = createMockSession(false);
    const client = new DsaApiClient({ baseUrl: "http://localhost" });

    const res200 = await client.deleteCurrentSession(s1.token);
    expect(res200).toEqual({ deleted: true, pending: false });

    server.use(http.delete(/\/api\/sessions\/current$/, () => new HttpResponse(null, { status: 202 })));
    const res202 = await client.deleteCurrentSession(s2.token);
    expect(res202).toEqual({ deleted: true, pending: true });
  });

  it("maps HTTP 401, 404, 422, 429, 503, 504 and triggers unauthorized handler", async () => {
    const onUnauthorized = vi.fn();
    const client = new DsaApiClient({ baseUrl: "http://localhost", onUnauthorized });

    const scenarios: Array<[number, JsonBodyType, string]> = [
      [401, { detail: { code: "invalid_session", message: "Expired" } }, "invalid_session"],
      [404, { detail: "Not found" }, "not_found"],
      [422, { detail: "Invalid topic" }, "validation_error"],
      [429, { detail: "Too many requests" }, "rate_limit"],
      [503, { detail: "qdrant_unavailable" }, "service_unavailable"],
      [504, { detail: { code: "timeout", message: "Timed out" } }, "timeout"],
    ];

    for (const [status, payload, code] of scenarios) {
      server.use(http.post(/\/api\/chat$/, () => HttpResponse.json(payload, { status })));
      await expect(client.chat("tok", "AVL là gì?")).rejects.toMatchObject({
        name: "ApiClientError",
        status,
        code,
      });
    }
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it("handles invalid JSON and network failure cleanly", async () => {
    const client = new DsaApiClient({ baseUrl: "http://localhost" });

    server.use(http.get(/\/api\/documents$/, () => new HttpResponse("<html>bad</html>", { status: 200 })));
    await expect(client.listDocuments("tok")).rejects.toMatchObject({
      name: "ApiClientError",
      code: "invalid_json",
    });

    server.use(http.get(/\/api\/documents$/, () => HttpResponse.error()));
    await expect(client.listDocuments("tok")).rejects.toMatchObject({ code: "network_error" });
  });
});
