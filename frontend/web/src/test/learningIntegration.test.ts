import { afterEach, describe, expect, it, vi } from "vitest";
import { DsaApiClient } from "@/api/client";

describe("State 6.7.1 & 6.7.2: Account Workspace & Server-Side Quiz Grading API Client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("provisions account workspace and attaches X-Workspace-Scope only in account mode", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          workspace_id: "acct-0123456789abcdef0123456789abcdef",
          corpus_id: "account-study",
          user_id: "user-1",
          persistent: true,
          created_at: "2026-12-12T00:00:00Z",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const client = new DsaApiClient({ baseUrl: "http://localhost:8000" });
    const ws = await client.getAccountWorkspace("jwt-token");
    expect(ws.workspace_id).toBe("acct-0123456789abcdef0123456789abcdef");
    expect(ws.persistent).toBe(true);

    // Default guest mode does NOT send X-Workspace-Scope
    const firstHeaders = fetchMock.mock.calls[0][1]?.headers as Headers;
    expect(firstHeaders.get("X-Workspace-Scope")).toBeNull();

    // Account mode attaches X-Workspace-Scope: account
    client.setWorkspaceScope("account");
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          documents: [],
          total: 0,
          workspace_id: ws.workspace_id,
          corpus_id: "account-study",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    await client.listDocuments("jwt-token");
    const secondHeaders = fetchMock.mock.calls[1][1]?.headers as Headers;
    expect(secondHeaders.get("X-Workspace-Scope")).toBe("account");
  });

  it("creates exam quiz attempt with hidden answers and submits answers for server-side grading", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            attempt_id: "att-123",
            workspace_id: "acct-0123456789abcdef0123456789abcdef",
            topic: "Binary Search",
            mode: "exam",
            status: "created",
            generation_status: "llm",
            message: null,
            requested_count: 3,
            generated_count: 2,
            answered_count: 0,
            correct_count: 0,
            score_percent: null,
            created_at: "2026-12-12T00:00:00Z",
            submitted_at: null,
            idempotent_replay: false,
            questions: [
              {
                question_index: 0,
                topic: "Binary Search",
                question: "Độ phức tạp của Binary Search?",
                options: ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                evidence: [],
                correct_index: null,
                explanation: null,
                selected_index: null,
                is_correct: null,
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            attempt_id: "att-123",
            workspace_id: "acct-0123456789abcdef0123456789abcdef",
            topic: "Binary Search",
            mode: "exam",
            status: "submitted",
            generation_status: "answered",
            message: null,
            requested_count: 3,
            generated_count: 2,
            answered_count: 1,
            correct_count: 1,
            score_percent: 50,
            created_at: "2026-12-12T00:00:00Z",
            submitted_at: "2026-12-12T00:01:00Z",
            idempotent_replay: false,
            questions: [
              {
                question_index: 0,
                topic: "Binary Search",
                question: "Độ phức tạp của Binary Search?",
                options: ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                evidence: [],
                correct_index: 1,
                explanation: "Chia đôi mảng mỗi bước.",
                selected_index: 1,
                is_correct: true,
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );

    vi.stubGlobal("fetch", fetchMock);
    const client = new DsaApiClient({ baseUrl: "http://localhost:8000" });

    const created = await client.createQuizAttempt("jwt-token", "Binary Search", 3, "exam");
    expect(created.attempt_id).toBe("att-123");
    expect(created.questions[0].correct_index).toBeNull();
    expect(created.questions[0].explanation).toBeNull();

    const graded = await client.submitQuizAttempt("jwt-token", "att-123", [
      { question_index: 0, selected_index: 1 },
    ]);
    expect(graded.status).toBe("submitted");
    expect(graded.score_percent).toBe(50);
    expect(graded.questions[0].correct_index).toBe(1);
    expect(graded.questions[0].is_correct).toBe(true);

    // Ensure submit payload ONLY sends answers (never client-side score)
    const submitBody = JSON.parse(String(fetchMock.mock.calls[1][1]?.body));
    expect(submitBody).toEqual({ answers: [{ question_index: 0, selected_index: 1 }] });
  });
});
