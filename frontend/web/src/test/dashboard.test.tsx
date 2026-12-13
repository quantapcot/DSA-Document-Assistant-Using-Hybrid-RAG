import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/auth/context";
import { AuthStore } from "@/auth/store";
import { DashboardPage } from "@/pages/DashboardPage";
import type { PersonalDashboardResponse } from "@/types/api";

function makeAuthStore(authenticated: boolean) {
  const user = {
    id: "11111111-1111-1111-1111-111111111111",
    email: "learner@example.com",
    role: "user" as const,
    status: "active" as const,
    verified_at: "2026-12-12T00:00:00Z",
    created_at: "2026-12-12T00:00:00Z",
  };
  const api = {
    refresh: vi.fn().mockImplementation(() =>
      authenticated
        ? Promise.resolve({ accessToken: "eyJ.eyJ.sig", expiresAt: Date.now() + 60_000, user })
        : Promise.reject(new Error("anonymous")),
    ),
    login: vi.fn(),
    logout: vi.fn(),
    logoutAll: vi.fn(),
    register: vi.fn(),
    me: vi.fn().mockResolvedValue(user),
    verify: vi.fn(),
    resend: vi.fn(),
    forgot: vi.fn(),
    reset: vi.fn(),
    changePassword: vi.fn(),
  };
  return new AuthStore(api as never, async (run) => run());
}

const POPULATED_DASHBOARD: PersonalDashboardResponse = {
  is_empty: false,
  overview: {
    tracked_topics_count: 1,
    total_exam_attempts: 1,
    total_questions_graded: 3,
    total_questions_correct: 1,
    overall_quiz_accuracy: 33.33,
    total_study_activities: 2,
    total_roadmap_items_completed: 1,
    weak_topics_count: 1,
    proficient_topics_count: 0,
    saved_roadmaps_count: 1,
    conversations_count: 1,
    tutor_interactions_count: 0,
  },
  metric_definitions: {},
  recent_quiz_attempts: [
    {
      attempt_id: "att-1",
      workspace_id: "acct-11111111111111111111111111111111",
      topic: "Dijkstra",
      mode: "exam",
      status: "submitted",
      requested_count: 3,
      generated_count: 3,
      answered_count: 3,
      correct_count: 1,
      score_percent: 33.33,
      created_at: "2026-12-12T00:00:00Z",
      submitted_at: "2026-12-12T00:02:00Z",
    },
  ],
  weak_topics: [],
  topic_progress: [
    {
      canonical_topic: "dijkstra",
      display_topic: "Dijkstra",
      assessment: {
        quiz_attempts_count: 1,
        questions_graded: 3,
        questions_correct: 1,
        quiz_accuracy: 33.33,
        minimum_evidence_met: true,
        minimum_evidence_threshold: 3,
      },
      engagement: {
        study_activities_count: 2,
        roadmap_items_completed: 0,
      },
      estimated_mastery_level: "needs_review",
      is_weak_topic: true,
      last_activity_at: "2026-12-12T00:02:00Z",
      updated_at: "2026-12-12T00:02:00Z",
    },
  ],
  saved_roadmaps: [
    {
      roadmap_id: "rm-1",
      workspace_id: "acct-11111111111111111111111111111111",
      topic: "Trees",
      title: "Lộ trình Cây",
      version: 1,
      total_items: 2,
      completed_items: 1,
      completion_percent: 50,
      snapshot: {},
      created_at: "2026-12-12T00:00:00Z",
      updated_at: "2026-12-12T00:01:00Z",
      items: [
        {
          item_key: "bst",
          position: 0,
          title: "Binary Search Tree",
          objective: "Hiểu BST",
          prerequisites: [],
          key_knowledge: [],
          completed: true,
          completed_at: "2026-12-12T00:01:00Z",
        },
        {
          item_key: "avl",
          position: 1,
          title: "AVL Tree",
          objective: "Hiểu cân bằng AVL",
          prerequisites: ["bst"],
          key_knowledge: [],
          completed: false,
          completed_at: null,
        },
      ],
    },
  ],
  recent_conversations: [
    {
      conversation_id: "conv-1",
      workspace_id: "acct-11111111111111111111111111111111",
      title: "Hỏi về Dijkstra",
      message_count: 2,
      created_at: "2026-12-12T00:00:00Z",
      updated_at: "2026-12-12T00:01:00Z",
    },
  ],
  recent_tutor_interactions: [],
  recent_activities: [],
  recommendations: [
    {
      rule_code: "weak_quiz_topic",
      priority: "high",
      topic: "Dijkstra",
      canonical_topic: "dijkstra",
      title: "Ôn tập lại chủ đề Dijkstra",
      reason: "Độ chính xác bài kiểm tra hiện tại là 33.3% (1/3 câu đúng).",
      suggested_action: "review_and_retake_quiz",
    },
  ],
  coding_practice_integration: {
    status: "blocked_pending_state_6_5",
    message: "Tiến độ Coding Practice & Judge sẽ được tích hợp sau khi State 6.4/6.5 bàn giao.",
  },
};

describe("State 6.7.5: Personal Dashboard Page", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders real persisted metrics, rule-based recommendations, and toggles roadmap completion", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(POPULATED_DASHBOARD), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            ...POPULATED_DASHBOARD.saved_roadmaps[0],
            completed_items: 2,
            completion_percent: 100,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValue(
        new Response(JSON.stringify(POPULATED_DASHBOARD), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const store = makeAuthStore(true);
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider store={store}>
          <MemoryRouter>
            <DashboardPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Ôn tập lại chủ đề Dijkstra")).toBeInTheDocument();
    expect(screen.getAllByText("33.3%").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Lộ trình Cây")).toBeInTheDocument();
    expect(screen.getByText("Hỏi về Dijkstra")).toBeInTheDocument();

    const checkboxes = screen.getAllByRole("checkbox");
    await userEvent.click(checkboxes[1]);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/api/learning/roadmaps/rm-1/items/avl"),
        expect.objectContaining({ method: "PATCH" }),
      );
    });
  });

  it("shows login prompt when user is anonymous", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const store = makeAuthStore(false);
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider store={store}>
          <MemoryRouter>
            <DashboardPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Đăng nhập để xem tiến độ & lịch sử học tập")).toBeInTheDocument();
  });

  it("renders State 6.7.6 Coding Practice Progress card when execution integration is active", async () => {
    const withCoding = {
      ...POPULATED_DASHBOARD,
      coding_practice_progress: {
        status: "active",
        reason: null,
        message: "Đã tích hợp tiến độ Coding Practice & Judge.",
        total_problems_available: 8,
        problems_attempted: 2,
        problems_accepted: 1,
        total_submissions: 3,
        accepted_submissions: 1,
        acceptance_rate: 33.3,
        verdict_breakdown: { accepted: 1, wrong_answer: 2 },
        by_difficulty: {
          easy: { attempted: 1, accepted: 1 },
          medium: { attempted: 1, accepted: 0 },
          hard: { attempted: 0, accepted: 0 },
        },
        problem_statuses: [],
        recent_submissions: [
          {
            submission_id: "sub-1",
            problem_id: "prob-1",
            problem_slug: "two-sum",
            problem_title: "Two Sum",
            difficulty: "easy",
            language: "cpp17",
            status: "completed",
            verdict: "accepted",
            runtime_ms: 14,
            memory_kib: 4096,
            accepted_at: "2026-12-13T16:00:00Z",
          },
        ],
      },
      coding_practice_integration: {
        status: "active",
        message: "Đã tích hợp tiến độ Coding Practice & Judge.",
      },
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify(withCoding), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const store = makeAuthStore(true);
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider store={store}>
          <MemoryRouter>
            <DashboardPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );

    const codingCard = await screen.findByTestId("dashboard-coding-progress");
    expect(codingCard).toHaveTextContent("1/8 bài đạt Accepted");
    expect(codingCard).toHaveTextContent("Two Sum");
    expect(codingCard).toHaveTextContent("accepted");
  });
});
