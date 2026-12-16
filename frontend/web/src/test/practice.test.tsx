import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { createRef } from "react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppProviders } from "@/App";
import { createPracticeApi, PracticeApiError } from "@/api/practice";
import { createAuthApi } from "@/auth/api";
import { AuthProvider } from "@/auth/context";
import { AuthStore } from "@/auth/store";
import { CodingWorkspace } from "@/components/practice/workspace/CodingWorkspace";
import { draftKey } from "@/components/practice/workspace/practiceDraft";
import { server } from "@/mocks/server";
import { resetMockBackend } from "@/mocks/state";
import { ThemeProvider } from "@/session/ThemeContext";
import { ToastProvider } from "@/session/ToastContext";
import type { WorkspaceHandle } from "@/types/practiceWorkspace";
import { authEndpoint, authFailure } from "./auth-handlers";
import { PRACTICE_MOCK_PROBLEMS, practiceFailure } from "./practice-handlers";
import type { WorkspaceEditorProps } from "@/components/practice/workspace/WorkspaceEditor";

const editorCallbacks = vi.hoisted(() => new Map<string, (code: string) => void>());

vi.mock("@/components/practice/workspace/WorkspaceEditor", () => ({
  default: (props: WorkspaceEditorProps) => {
    editorCallbacks.set(props.modelPath, props.onChange);
    return (
      <textarea
        aria-label="Mã nguồn bài tập"
        data-model={props.modelPath}
        data-theme={props.theme}
        data-font-size={props.fontSize}
        value={props.code}
        onChange={(event) => props.onChange(event.target.value)}
      />
    );
  },
}));

const USER_A = {
  id: "11c23af9-00d1-4b95-8b61-a66128754ced",
  email: "alice@example.com",
  role: "user" as const,
  status: "active" as const,
  verified_at: "2026-12-08T03:00:00Z",
  created_at: "2026-12-08T02:55:00Z",
  updated_at: "2026-12-08T03:00:00Z",
};

const USER_B = {
  id: "22c23af9-00d1-4b95-8b61-a66128754cee",
  email: "bob@example.com",
  role: "user" as const,
  status: "active" as const,
  verified_at: "2026-12-08T03:00:00Z",
  created_at: "2026-12-08T02:55:00Z",
  updated_at: "2026-12-08T03:00:00Z",
};

const accessPayload = (user = USER_A, accessToken = "alice.access.jwt", expiresIn = 900) => ({
  access_token: accessToken,
  token_type: "Bearer",
  expires_in: expiresIn,
  user,
});

function renderPractice(initialPath = "/practice", options?: { authStore?: AuthStore; queryClient?: QueryClient }) {
  const queryClient =
    options?.queryClient ??
    new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
  return {
    queryClient,
    ...render(
      <MemoryRouter initialEntries={[initialPath]}>
        <AppProviders queryClient={queryClient} authStore={options?.authStore} />
      </MemoryRouter>,
    ),
  };
}

const main = () => within(screen.getByRole("main"));

beforeEach(() => {
  resetMockBackend({ seedFirstSession: false });
  editorCallbacks.clear();
});

describe("Practice API Client", () => {
  it("sends query params, Account JWT with credentials omit and cache no-store, and parses responses", async () => {
    let seenUrl = "";
    let seenAuth = "";
    let seenCredentials = "";

    server.use(
      http.post(authEndpoint("login"), () => HttpResponse.json(accessPayload(USER_A, "jwt.part.one"))),
      http.get(/\/api\/practice\/problems$/, ({ request }) => {
        seenUrl = request.url;
        seenAuth = request.headers.get("Authorization") ?? "";
        seenCredentials = request.credentials;
        return HttpResponse.json({
          items: [
            {
              id: PRACTICE_MOCK_PROBLEMS[0].id,
              slug: PRACTICE_MOCK_PROBLEMS[0].slug,
              title: PRACTICE_MOCK_PROBLEMS[0].title,
              difficulty: PRACTICE_MOCK_PROBLEMS[0].difficulty,
              topics: PRACTICE_MOCK_PROBLEMS[0].topics,
            },
          ],
          total: 1,
          page: 2,
          page_size: 10,
        });
      }),
    );

    const store = new AuthStore(createAuthApi());
    await store.login(USER_A.email, "a sufficiently long password");
    const api = createPracticeApi(store);

    const page = await api.listProblems({
      q: "  two  ",
      difficulty: "easy",
      topic: "array",
      page: 2,
      page_size: 10,
    });

    const parsedUrl = new URL(seenUrl);
    expect(parsedUrl.searchParams.get("q")).toBe("two");
    expect(parsedUrl.searchParams.get("difficulty")).toBe("easy");
    expect(parsedUrl.searchParams.get("topic")).toBe("array");
    expect(parsedUrl.searchParams.get("page")).toBe("2");
    expect(parsedUrl.searchParams.get("page_size")).toBe("10");
    expect(seenAuth).toBe("Bearer jwt.part.one");
    expect(seenCredentials).toBe("omit");
    expect(page.total).toBe(1);
    expect(page.items[0].slug).toBe("two-sum");

    const topics = await api.listTopics();
    expect(topics.length).toBe(11);
    expect(topics.find((t) => t.slug === "array")?.problem_count).toBe(4);

    const detail = await api.getProblem("two-sum");
    expect(detail.title).toBe("Two Sum");
    expect(detail.languages.map(({ language }) => language).sort()).toEqual(["cpp17", "python3"]);
  });

  it("refreshes Account JWT on 401 and retries once cleanly", async () => {
    const refresh = vi.fn(() => HttpResponse.json(accessPayload(USER_A, "refreshed.access.jwt")));
    const seenAuths: string[] = [];

    server.use(
      http.post(authEndpoint("login"), () => HttpResponse.json(accessPayload(USER_A, "stale.access.jwt"))),
      http.post(authEndpoint("refresh"), refresh),
      http.get(/\/api\/practice\/topics$/, ({ request }) => {
        const header = request.headers.get("Authorization") ?? "";
        seenAuths.push(header);
        if (header === "Bearer stale.access.jwt") {
          return practiceFailure(401, "invalid_access_token");
        }
        return HttpResponse.json([{ slug: "array", label: "Array", problem_count: 4 }]);
      }),
    );

    const store = new AuthStore(createAuthApi());
    await store.login(USER_A.email, "a sufficiently long password");
    const api = createPracticeApi(store);

    const topics = await api.listTopics();
    expect(topics).toEqual([{ slug: "array", label: "Array", problem_count: 4 }]);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(seenAuths).toEqual(["Bearer stale.access.jwt", "Bearer refreshed.access.jwt"]);
  });

  it.each([
    [403, "forbidden"],
    [404, "problem_not_found"],
    [422, "invalid_input"],
    [503, "practice_unavailable"],
  ] as const)("maps HTTP %s (%s) to typed PracticeApiError", async (status, code) => {
    server.use(
      http.post(authEndpoint("login"), () => HttpResponse.json(accessPayload())),
      http.get(/\/api\/practice\/problems\/missing-slug$/, () => practiceFailure(status, code)),
    );

    const store = new AuthStore(createAuthApi());
    await store.login(USER_A.email, "a sufficiently long password");
    const api = createPracticeApi(store);

    await expect(api.getProblem("missing-slug")).rejects.toMatchObject({
      name: "PracticeApiError",
      status,
      code,
    });
  });

  it("supports AbortSignal cancellation without clearing auth state", async () => {
    server.use(
      http.post(authEndpoint("login"), () => HttpResponse.json(accessPayload())),
    );
    const store = new AuthStore(createAuthApi());
    await store.login(USER_A.email, "a sufficiently long password");
    const api = createPracticeApi(store);

    const controller = new AbortController();
    controller.abort();

    await expect(api.listTopics(controller.signal)).rejects.toBeInstanceOf(PracticeApiError);
    await expect(api.listTopics(controller.signal)).rejects.toMatchObject({ code: "aborted" });
    expect(store.getSnapshot().status).toBe("authenticated");
  });
});

describe("Practice Authentication States, Cache Isolation & Study Session Independence", () => {
  it("renders loading state while auth bootstrap is in flight", async () => {
    let finishRefresh!: () => void;
    const pendingRefresh = new Promise<void>((resolve) => {
      finishRefresh = resolve;
    });
    server.use(
      http.post(authEndpoint("refresh"), async () => {
        await pendingRefresh;
        return authFailure(401, "invalid_refresh_token");
      }),
    );

    renderPractice("/practice");
    expect(main().getByRole("status", { name: /Đang kiểm tra phiên đăng nhập/i })).toBeInTheDocument();

    finishRefresh();
    expect(await main().findByText("Đăng nhập để sử dụng Luyện Code")).toBeVisible();
  });

  it("renders anonymous state with Login and Register links", async () => {
    renderPractice("/practice");
    expect(await main().findByText("Đăng nhập để sử dụng Luyện Code")).toBeVisible();
    expect(main().getByRole("link", { name: "Đăng nhập" })).toHaveAttribute("href", "/login");
    expect(main().getByRole("link", { name: "Đăng ký tài khoản" })).toHaveAttribute("href", "/register");
  });

  it("renders unavailable auth state and retries via auth.refresh()", async () => {
    const user = userEvent.setup();
    let attempt = 0;
    server.use(
      http.post(authEndpoint("refresh"), () => {
        attempt += 1;
        if (attempt === 1) return authFailure(503, "auth_unavailable");
        return HttpResponse.json(accessPayload());
      }),
    );

    renderPractice("/practice");
    expect(await main().findByText("Không thể xác thực tài khoản")).toBeVisible();

    await user.click(main().getByRole("button", { name: /Thử kết nối lại/i }));
    expect(await main().findByText("Two Sum")).toBeVisible();
    expect(attempt).toBe(2);
  });

  it("remains accessible when Study Session creation fails (503) or Study Session is deleted", async () => {
    const user = userEvent.setup();
    server.use(
      http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())),
      http.post(/\/api\/sessions$/, () => HttpResponse.json({ detail: "down" }, { status: 503 })),
    );

    renderPractice("/practice");
    expect(await main().findByText("Two Sum")).toBeVisible();
    expect(main().queryByText("Không thể khởi tạo phiên học với Backend")).not.toBeInTheDocument();

    // Open detail even without Study Session
    await user.click(main().getByRole("link", { name: "Two Sum" }));
    expect(await main().findByRole("heading", { name: "Two Sum" })).toBeVisible();
  });

  it("stays usable after deleting an active Study Session", async () => {
    const user = userEvent.setup();
    server.use(
      http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())),
    );

    renderPractice("/practice");
    expect(await main().findByText("Two Sum")).toBeVisible();

    // Wait for anonymous study session to become active, then delete it from sidebar
    const deleteSessionBtn = await screen.findByRole("button", { name: "Xóa phiên hiện tại" });
    await user.click(deleteSessionBtn);
    await user.click(screen.getByRole("button", { name: "Xác nhận xóa phiên" }));

    await waitFor(() => {
      expect(screen.getByText("Đã kết thúc")).toBeVisible();
    });
    // Practice page must NOT be replaced by "Phiên học đã kết thúc"
    expect(main().queryByText("Phiên học đã kết thúc")).not.toBeInTheDocument();
    expect(main().getByText("Two Sum")).toBeVisible();
  });

  it("evicts Practice React Query cache on logout and isolates queries across account switches", async () => {
    const store = new AuthStore(createAuthApi());
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });

    server.use(
      http.post(authEndpoint("login"), async ({ request }) => {
        const body = (await request.json()) as { email: string };
        return HttpResponse.json(
          body.email === USER_A.email
            ? accessPayload(USER_A, "alice.access.jwt")
            : accessPayload(USER_B, "bob.access.jwt"),
        );
      }),
      http.post(authEndpoint("logout"), () => new HttpResponse(null, { status: 204 })),
      http.get(/\/api\/practice\/problems$/, ({ request }) => {
        const token = request.headers.get("Authorization");
        const title = token === "Bearer alice.access.jwt" ? "Alice Only Problem" : "Bob Only Problem";
        const slug = token === "Bearer alice.access.jwt" ? "alice-problem" : "bob-problem";
        return HttpResponse.json({
          items: [{ id: "id-1", slug, title, difficulty: "easy", topics: [] }],
          total: 1,
          page: 1,
          page_size: 20,
        });
      }),
    );

    await store.login(USER_A.email, "a sufficiently long password");
    renderPractice("/practice", { authStore: store, queryClient });

    expect(await main().findByText("Alice Only Problem")).toBeVisible();
    expect(queryClient.getQueryCache().findAll({ queryKey: ["practice"] }).length).toBeGreaterThan(0);

    // Logout evicts cached Practice queries
    await act(async () => {
      await store.logout();
    });
    await waitFor(() => {
      expect(main().getByText("Đăng nhập để sử dụng Luyện Code")).toBeVisible();
    });
    expect(queryClient.getQueryCache().findAll({ queryKey: ["practice"] })).toHaveLength(0);

    // Login as User B fetches fresh User B data without leaking User A's problem
    await act(async () => {
      await store.login(USER_B.email, "a sufficiently long password");
    });
    expect(await main().findByText("Bob Only Problem")).toBeVisible();
    expect(main().queryByText("Alice Only Problem")).not.toBeInTheDocument();
  });
});

describe("Problem Bank Page (/practice)", () => {
  beforeEach(() => {
    server.use(http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())));
  });

  it("renders problem bank list, dynamic topics with counts, and supports combined search + difficulty + topic filters", async () => {
    const user = userEvent.setup();
    renderPractice("/practice");

    expect(await main().findByText("Two Sum")).toBeVisible();
    expect(main().getByText("Merge Intervals")).toBeVisible();
    expect(main().getByTestId("practice-results-summary")).toHaveTextContent("1–8 trong tổng số 8 bài tập");

    // Dynamic topics with counts from GET /api/practice/topics inside collapsible popover
    await user.click(main().getByTestId("practice-topic-dropdown-trigger"));
    let topicGroup = main().getByRole("group", { name: "Lọc theo chủ đề" });
    expect(within(topicGroup).getByRole("button", { name: /Array\s*4/i })).toBeVisible();
    expect(within(topicGroup).getByRole("button", { name: /Dynamic Programming\s*2/i })).toBeVisible();

    // Filter by difficulty: Trung bình (medium -> 4 problems)
    await user.click(main().getByRole("button", { name: "Trung bình" }));
    await waitFor(() => {
      expect(main().getByTestId("practice-results-summary")).toHaveTextContent("1–4 trong tổng số 4 bài tập");
    });
    expect(main().queryByText("Two Sum")).not.toBeInTheDocument();
    expect(main().getByText("Maximum Subarray")).toBeVisible();

    // Combine with topic filter: Array (medium + array -> Maximum Subarray, Merge Intervals)
    await user.click(main().getByTestId("practice-topic-dropdown-trigger"));
    topicGroup = main().getByRole("group", { name: "Lọc theo chủ đề" });
    await user.click(within(topicGroup).getByRole("button", { name: /Array\s*4/i }));
    await waitFor(() => {
      expect(main().getByTestId("practice-results-summary")).toHaveTextContent("1–2 trong tổng số 2 bài tập");
    });
    expect(main().getByText("Maximum Subarray")).toBeVisible();
    expect(main().getByText("Merge Intervals")).toBeVisible();
    expect(main().queryByText("Coin Change")).not.toBeInTheDocument();

    // Combine with search: "merge"
    const searchInput = main().getByLabelText("Tìm kiếm bài tập lập trình");
    await user.type(searchInput, "merge");
    await user.click(main().getByRole("button", { name: "Tìm kiếm" }));
    await waitFor(() => {
      expect(main().getByTestId("practice-results-summary")).toHaveTextContent("1–1 trong tổng số 1 bài tập");
    });
    expect(main().getByText("Merge Intervals")).toBeVisible();
    expect(main().queryByText("Maximum Subarray")).not.toBeInTheDocument();

    // Clear search button restores 2 items
    await user.click(main().getByRole("button", { name: "Xóa từ khóa tìm kiếm" }));
    await waitFor(() => {
      expect(main().getByTestId("practice-results-summary")).toHaveTextContent("1–2 trong tổng số 2 bài tập");
    });

    // Empty results with Hard filter
    await user.click(main().getByRole("button", { name: "Khó" }));
    expect(await main().findByText("Không có bài tập phù hợp")).toBeVisible();

    // Reset all filters restores all 8 problems
    await user.click(main().getByRole("button", { name: "Xóa tất cả bộ lọc" }));
    await waitFor(() => {
      expect(main().getByTestId("practice-results-summary")).toHaveTextContent("1–8 trong tổng số 8 bài tập");
    });
  });

  it("supports pagination and resets page to 1 when filters change", async () => {
    const user = userEvent.setup();
    const seenPages: Array<{ page: string | null; difficulty: string | null }> = [];

    server.use(
      http.get(/\/api\/practice\/problems$/, ({ request }) => {
        const url = new URL(request.url);
        const page = Number(url.searchParams.get("page") ?? "1");
        const difficulty = url.searchParams.get("difficulty");
        seenPages.push({ page: url.searchParams.get("page"), difficulty });

        if (difficulty === "easy") {
          return HttpResponse.json({
            items: [{ id: "e1", slug: "two-sum", title: "Two Sum", difficulty: "easy", topics: [] }],
            total: 1,
            page,
            page_size: 20,
          });
        }

        return HttpResponse.json({
          items: [
            {
              id: `p-${page}`,
              slug: `problem-page-${page}`,
              title: `Problem Page ${page}`,
              difficulty: "medium",
              topics: [],
            },
          ],
          total: 25,
          page,
          page_size: 20,
        });
      }),
    );

    renderPractice("/practice");
    expect(await main().findByText("Problem Page 1")).toBeVisible();
    expect(main().getByRole("button", { name: "Trang trước" })).toBeDisabled();
    expect(main().getByRole("button", { name: "Trang sau" })).toBeEnabled();

    await user.click(main().getByRole("button", { name: "Trang sau" }));
    expect(await main().findByText("Problem Page 2")).toBeVisible();
    expect(main().getByRole("button", { name: "Trang sau" })).toBeDisabled();
    expect(main().getByRole("button", { name: "Trang trước" })).toBeEnabled();

    // Changing difficulty filter resets page back to 1
    await user.click(main().getByRole("button", { name: "Dễ" }));
    expect(await main().findByText("Two Sum")).toBeVisible();
    expect(seenPages[seenPages.length - 1]).toEqual({ page: "1", difficulty: "easy" });
  });

  it("shows API error banner and retries successfully", async () => {
    const user = userEvent.setup();
    let fail = true;
    server.use(
      http.get(/\/api\/practice\/problems$/, () => {
        if (fail) return practiceFailure(503, "practice_unavailable");
        return HttpResponse.json({
          items: [
            {
              id: PRACTICE_MOCK_PROBLEMS[0].id,
              slug: "two-sum",
              title: "Two Sum",
              difficulty: "easy",
              topics: PRACTICE_MOCK_PROBLEMS[0].topics,
            },
          ],
          total: 1,
          page: 1,
          page_size: 20,
        });
      }),
    );

    renderPractice("/practice");
    expect(await main().findByText("Không thể tải danh sách bài tập")).toBeVisible();
    expect(main().getByText(/tạm thời không khả dụng/i)).toBeVisible();

    fail = false;
    await user.click(main().getByRole("button", { name: "Thử lại" }));
    expect(await main().findByText("Two Sum")).toBeVisible();
  });
});

describe("Problem Detail Page (/practice/:slug)", () => {
  beforeEach(() => {
    server.use(http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())));
  });

  const executionId = "891b06dc-cd6f-44bb-ba26-ce5bf661791e";
  const executionProblem = PRACTICE_MOCK_PROBLEMS.find((item) => item.slug === "two-sum")!;
  const executionResult = {
    id: executionId, status: "completed", verdict: "accepted", language: "cpp17",
    acceptedAt: "2026-12-13T12:00:00Z", runtimeMs: 5, memoryKiB: 2048,
    problemId: executionProblem.id, problemVersionId: executionProblem.version_id, kind: "run",
    publicTestcases: [
      { position: executionProblem.examples[0].position, verdict: "accepted",
        stdout: "<img src=x onerror=alert(1)>", runtimeMs: 5, memoryKiB: 2048 },
      { position: 999, verdict: "accepted", stdout: "hidden-output", runtimeMs: 989, memoryKiB: 9999 },
    ],
    providerToken: "internal-token",
  };

  function readyExecutions() {
    server.use(http.get(/\/api\/practice\/execution-capabilities$/, () =>
      HttpResponse.json({ ready: true, languages: ["cpp17", "python3"] })));
  }

  it("takes a snapshot only on Run, blocks repeats and projects public output as text", async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    let polled = 0;
    readyExecutions();
    server.use(
      http.post(/\/api\/practice\/run$/, async ({ request }) => {
        expect(request.headers.get("authorization")).toBe("Bearer alice.access.jwt");
        expect(request.headers.get("idempotency-key")).toMatch(/^[\da-f-]{36}$/);
        sent.push(await request.json());
        return HttpResponse.json({ id: executionId, status: "queued" }, { status: 202 });
      }),
      http.get(/\/api\/practice\/executions\//, () =>
        HttpResponse.json(++polled === 1 ? { ...executionResult, status: "running", verdict: null, publicTestcases: [] } :
          executionResult)),
    );
    renderPractice("/practice/two-sum");
    const editor = await main().findByRole("textbox", { name: "Mã nguồn bài tập" });
    const run = main().getByRole("button", { name: /^Run$/ });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.change(editor, { target: { value: "// at click" } });
    expect(sent).toEqual([]);
    await user.click(run);
    expect(run).toBeDisabled();
    fireEvent.change(editor, { target: { value: "// edited after click" } });
    expect(await main().findByText(/Run · Đang chấm/)).toBeVisible();
    expect(await main().findByText("<img src=x onerror=alert(1)>")).toBeVisible();
    expect(main().queryByText("hidden-output")).not.toBeInTheDocument();
    expect(main().queryByText("internal-token")).not.toBeInTheDocument();
    expect(sent).toEqual([{ problemId: executionProblem.id, problemVersionId: executionProblem.version_id,
      language: "cpp17", sourceCode: "// at click" }]);
  });

  it("reuses the original key and snapshot when a Submit response is lost", async () => {
    const user = userEvent.setup();
    const requests: { key: string | null; body: unknown }[] = [];
    readyExecutions();
    server.use(
      http.post(/\/api\/practice\/submit$/, async ({ request }) => {
        requests.push({ key: request.headers.get("idempotency-key"), body: await request.json() });
        return requests.length === 1 ? HttpResponse.error() :
          HttpResponse.json({ id: executionId, status: "queued" }, { status: 202 });
      }),
      http.get(/\/api\/practice\/executions\//, () => HttpResponse.json({ ...executionResult, kind: "submit" })),
    );
    renderPractice("/practice/two-sum");
    const editor = await main().findByRole("textbox", { name: "Mã nguồn bài tập" });
    const submit = main().getByRole("button", { name: "Submit" });
    await waitFor(() => expect(submit).toBeEnabled());
    fireEvent.change(editor, { target: { value: "// original submit" } });
    await user.click(submit);
    const retry = await main().findByRole("button", { name: "Thử lại yêu cầu" });
    fireEvent.change(editor, { target: { value: "// newer draft" } });
    expect(submit).toBeDisabled();
    await user.click(retry);
    expect(await main().findByText(/Submit · Đã chấm xong/)).toBeVisible();
    expect(requests).toHaveLength(2);
    expect(requests[0]).toEqual(requests[1]);
  });

  it("discards an earlier language's pending result and pages through current account history", async () => {
    const user = userEvent.setup();
    let polling = false;
    let unblock: () => void = () => undefined;
    const barrier = new Promise<void>((resolve) => { unblock = resolve; });
    readyExecutions();
    server.use(
      http.post(/\/api\/practice\/run$/, () => HttpResponse.json({ id: executionId, status: "queued" }, { status: 202 })),
      http.get(/\/api\/practice\/executions\//, async () => {
        polling = true;
        await barrier;
        return HttpResponse.json(executionResult);
      }),
      http.get(/\/api\/practice\/submissions$/, ({ request }) => {
        const params = new URL(request.url).searchParams;
        expect(params.get("problemId")).toBe(executionProblem.id);
        const cursor = params.get("cursor");
        return HttpResponse.json({
          items: [{ ...executionResult, language: cursor ? "python3" : "cpp17" }],
          nextCursor: cursor ? null : "a".repeat(32),
        });
      }),
    );
    renderPractice("/practice/two-sum");
    const run = await main().findByRole("button", { name: /^Run$/ });
    await waitFor(() => expect(run).toBeEnabled());
    await user.click(run);
    await waitFor(() => expect(polling).toBe(true));
    await user.click(main().getByRole("tab", { name: "Python 3" }));
    await user.click(main().getByRole("tab", { name: "C++17" }));
    await act(async () => unblock());
    await user.click(main().getByRole("tab", { name: "Kết quả" }));
    expect(main().getByText("Chưa có kết quả thực thi.")).toBeVisible();
    await user.click(main().getByRole("tab", { name: "Lịch sử nộp" }));
    const panel = main().getByRole("tabpanel", { name: "Lịch sử nộp" });
    expect(await within(panel).findByText("C++17")).toBeVisible();
    await user.click(within(panel).getByRole("button", { name: "Trang sau" }));
    expect(await within(panel).findByText("Python 3")).toBeVisible();
    await user.click(within(panel).getByRole("button", { name: "Trang trước" }));
    expect(await within(panel).findByText("C++17")).toBeVisible();
  });

  it("renders metadata, Markdown statement, ordered examples, defaults to C++17, switches languages, and copies starter code", async () => {
    const user = userEvent.setup();
    const problem = PRACTICE_MOCK_PROBLEMS.find((item) => item.slug === "two-sum")!;
    const starters = new Map(problem.languages.map(({ language, source_code }) => [language, source_code]));
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });

    renderPractice("/practice/two-sum");

    expect(await main().findByRole("heading", { name: "Two Sum" })).toBeVisible();
    expect(main().getByText("Dễ")).toBeVisible();
    expect(main().getByText("v1")).toBeVisible();
    expect(main().getByTestId("problem-cpu-limit")).toHaveTextContent("2000 ms");
    expect(main().getByTestId("problem-memory-limit")).toHaveTextContent("256 MB");
    expect(main().getByText("Array")).toBeVisible();
    expect(main().getByText("Hash Table")).toBeVisible();

    // Statement sections rendered via MarkdownContent (including KaTeX)
    expect(main().getByText(/Một thiết bị ghi lại các mức thay đổi năng lượng/i)).toBeVisible();
    expect(main().getByRole("heading", { name: "Định dạng đầu vào" })).toBeVisible();
    expect(main().getByRole("heading", { name: "Định dạng đầu ra" })).toBeVisible();
    expect(main().getByRole("heading", { name: "Ràng buộc" })).toBeVisible();

    // Public examples in order
    expect(main().getByTestId("example-case-1")).toHaveTextContent("4 5");
    expect(main().getByTestId("example-case-1")).toHaveTextContent("2 3");
    expect(main().getByTestId("example-case-2")).toHaveTextContent("0 1");

    // Default language is C++17
    const cpp17Tab = main().getByRole("tab", { name: "C++17" });
    expect(cpp17Tab).toHaveAttribute("aria-selected", "true");
    expect(await main().findByRole("textbox", { name: "Mã nguồn bài tập" })).toHaveValue(starters.get("cpp17"));

    // Execution unavailable notice
    expect(main().getByRole("button", { name: "Run" })).toBeDisabled();
    expect(main().getByRole("button", { name: "Submit" })).toBeDisabled();

    // Switch to Python 3 and copy starter code
    await user.click(main().getByRole("tab", { name: "Python 3" }));
    expect(await main().findByRole("textbox", { name: "Mã nguồn bài tập" })).toHaveValue(starters.get("python3"));

    await user.click(main().getByRole("button", { name: "Sao chép mã khởi tạo" }));
    expect(writeText).toHaveBeenCalledWith(
      "def solve(values, target):\n    # TODO: Python Two Sum\n    return (-1, -1)\n",
    );
    expect(await screen.findByText("Đã chép mã khởi tạo")).toBeVisible();

    expect(main().queryByRole("tab", { name: "C++20" })).not.toBeInTheDocument();
    expect(main().queryByRole("tab", { name: "C++23" })).not.toBeInTheDocument();
  });

  it("restores drafts across language changes and reload, resets only after confirmation, and ignores stale editor events", async () => {
    const user = userEvent.setup();
    const { unmount } = renderPractice("/practice/two-sum");
    const textbox = () => main().findByRole("textbox", { name: "Mã nguồn bài tập" });
    const problem = PRACTICE_MOCK_PROBLEMS.find((item) => item.slug === "two-sum")!;
    const scope = { accountId: USER_A.id, problemId: problem.id, versionId: problem.version_id, language: "cpp17" } as const;
    const editor = await textbox();
    const cppCallback = editorCallbacks.get(editor.dataset.model!)!;
    fireEvent.change(editor, { target: { value: "// my C++ draft" } });
    expect(localStorage.getItem(draftKey(scope))).toBe("// my C++ draft");

    await user.click(main().getByRole("tab", { name: "Python 3" }));
    const python = await textbox();
    fireEvent.change(python, { target: { value: "" } });
    act(() => cppCallback("// detached callback"));
    expect(python).toHaveValue("");
    expect(localStorage.getItem(draftKey(scope))).toBe("// my C++ draft");

    await user.click(main().getByRole("tab", { name: "C++17" }));
    const activeCpp = await textbox();
    const beforeReset = editorCallbacks.get(activeCpp.dataset.model!)!;
    expect(activeCpp).toHaveValue("// my C++ draft");
    await user.click(main().getByRole("button", { name: "Khôi phục mã" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Hủy" }));
    expect(await textbox()).toHaveValue("// my C++ draft");

    await user.click(main().getByRole("button", { name: "Khôi phục mã" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Khôi phục mã" }));
    act(() => beforeReset("// late callback from the reset model"));
    expect(await textbox()).toHaveValue(problem.languages.find((item) => item.language === "cpp17")!.source_code);
    expect(localStorage.getItem(draftKey(scope))).toBeNull();

    unmount();
    renderPractice("/practice/two-sum");
    await user.click(await main().findByRole("tab", { name: "Python 3" }));
    expect(await textbox()).toHaveValue("");
    const oldProblemCallback = editorCallbacks.get((await textbox()).dataset.model!)!;
    await user.click(main().getByRole("link", { name: "Quay lại danh sách bài tập" }));
    await user.click(await main().findByRole("link", { name: "Binary Search" }));
    await main().findByRole("heading", { name: "Binary Search" });
    const otherProblem = PRACTICE_MOCK_PROBLEMS.find((item) => item.slug === "binary-search")!;
    act(() => oldProblemCallback("late event from another problem"));
    expect(await textbox()).toHaveValue(otherProblem.languages[0].source_code);
    expect(localStorage.getItem(draftKey({ ...scope, language: "python3" }))).toBe("");
  });

  it("isolates the visible code and stale callbacks across problem versions and account changes", async () => {
    server.use(
      http.post(authEndpoint("login"), async ({ request }) => {
        const { email } = await request.json() as { email: string };
        return HttpResponse.json(accessPayload(email === USER_A.email ? USER_A : USER_B));
      }),
      http.post(authEndpoint("logout"), () => new HttpResponse(null, { status: 204 })),
    );
    const authStore = new AuthStore(createAuthApi());
    const { queryClient } = renderPractice("/practice/two-sum", { authStore });
    const textbox = () => main().findByRole("textbox", { name: "Mã nguồn bài tập" });
    const editor = await textbox();
    fireEvent.change(editor, { target: { value: "user A, version 1" } });
    const previousCallback = editorCallbacks.get(editor.dataset.model!)!;
    const problem = PRACTICE_MOCK_PROBLEMS.find((item) => item.slug === "two-sum")!;
    const version = { ...problem, version: 2, version_id: "30000000-0000-4000-8000-000000000001" };
    act(() => queryClient.setQueryData(["practice", "problem", USER_A.id, "two-sum"], version));
    await main().findByText("v2");
    const newer = await textbox();
    const newerCallback = editorCallbacks.get(newer.dataset.model!)!;
    expect(newer).toHaveValue(version.languages[0].source_code);
    act(() => previousCallback("old version event"));
    fireEvent.change(newer, { target: { value: "user A, version 2" } });
    await act(async () => authStore.logout());
    expect(main().queryByRole("textbox", { name: "Mã nguồn bài tập" })).not.toBeInTheDocument();
    await act(async () => authStore.login(USER_B.email, "a sufficiently long test password"));
    expect(await textbox()).toHaveValue(problem.languages[0].source_code);
    act(() => newerCallback("late event from user A"));
    expect(await textbox()).toHaveValue(problem.languages[0].source_code);
    expect(localStorage.getItem(draftKey({
      accountId: USER_A.id, problemId: problem.id, versionId: version.version_id, language: "cpp17",
    }))).toBe("user A, version 2");
  });

  it("exposes the current source and public problem context only when the Tutor snapshot is requested", async () => {
    readyExecutions();
    server.use(
      http.post(authEndpoint("login"), () => HttpResponse.json(accessPayload())),
      http.post(authEndpoint("logout"), () => new HttpResponse(null, { status: 204 })),
      http.post(/\/api\/practice\/run$/, () => HttpResponse.json({ id: executionId, status: "queued" }, { status: 202 })),
      http.get(/\/api\/practice\/executions\//, () => HttpResponse.json(executionResult)),
    );
    const authStore = new AuthStore(createAuthApi());
    await authStore.login(USER_A.email, "a sufficiently long test password");
    const ref = createRef<WorkspaceHandle>();
    const problem = PRACTICE_MOCK_PROBLEMS.find((item) => item.slug === "two-sum")!;
    render(
      <QueryClientProvider client={new QueryClient()}>
        <AuthProvider store={authStore}>
          <ThemeProvider>
            <ToastProvider>
              <CodingWorkspace ref={ref} accountId={USER_A.id} problem={problem} />
            </ToastProvider>
          </ThemeProvider>
        </AuthProvider>
      </QueryClientProvider>,
    );
    fireEvent.change(await screen.findByRole("textbox", { name: "Mã nguồn bài tập" }), { target: { value: "// active code" } });
    const context = ref.current!.getTutorContext();
    expect(context).toMatchObject({
      problemId: problem.id, problemVersionId: problem.version_id, language: "cpp17", sourceCode: "// active code",
      problem: { title: problem.title, examples: problem.examples },
    });
    expect(context?.problem).not.toHaveProperty("languages");
    expect(context).not.toHaveProperty("executionResult");
    const run = screen.getByRole("button", { name: /^Run$/ });
    await waitFor(() => expect(run).toBeEnabled());
    await userEvent.click(run);
    await screen.findByText(/Run · Đã chấm xong/);
    const result = ref.current!.getTutorContext()?.executionResult;
    expect(result?.publicTestcases).toHaveLength(1);
    expect(result).not.toHaveProperty("providerToken");
    fireEvent.change(screen.getByRole("textbox", { name: "Mã nguồn bài tập" }),
      { target: { value: "// changed after execution" } });
    expect(ref.current!.getTutorContext()).not.toHaveProperty("executionResult");
    const readSnapshot = ref.current!.getTutorContext;
    await act(async () => authStore.logout());
    expect(readSnapshot()).toBeNull();
  });

  it("handles empty stdin examples gracefully", async () => {
    renderPractice("/practice/valid-parentheses");
    expect(await main().findByRole("heading", { name: "Valid Parentheses" })).toBeVisible();
    const example2 = main().getByTestId("example-case-2");
    expect(example2).toHaveTextContent("Dòng trống");
    expect(example2).toHaveTextContent("Chuỗi rỗng hợp lệ.");
  });

  it("preserves bank search/filter state when navigating from list to detail and back", async () => {
    const user = userEvent.setup();
    renderPractice("/practice?difficulty=medium&topic=array");

    expect(await main().findByText("Merge Intervals")).toBeVisible();
    expect(main().queryByText("Two Sum")).not.toBeInTheDocument();

    await user.click(main().getByRole("link", { name: "Merge Intervals" }));
    expect(await main().findByRole("heading", { name: "Merge Intervals" })).toBeVisible();

    await user.click(main().getByRole("link", { name: /Quay lại danh sách bài tập/i }));
    await waitFor(() => {
      expect(main().getByTestId("practice-results-summary")).toHaveTextContent("1–2 trong tổng số 2 bài tập");
    });
    expect(main().getByRole("button", { name: "Trung bình" })).toHaveAttribute("aria-pressed", "true");
    expect(main().queryByText("Two Sum")).not.toBeInTheDocument();
  });

  it("handles 404 problem_not_found and 503 practice_unavailable states cleanly", async () => {
    const user = userEvent.setup();
    renderPractice("/practice/non-existent-problem");
    expect(await main().findByText("Không tìm thấy bài tập")).toBeVisible();
    expect(main().getByRole("link", { name: /Quay lại kho bài tập/i })).toHaveAttribute("href", "/practice");

    let fail = true;
    server.use(
      http.get(/\/api\/practice\/problems\/two-sum$/, () => {
        if (fail) return practiceFailure(503, "practice_unavailable");
        return HttpResponse.json(PRACTICE_MOCK_PROBLEMS[0]);
      }),
    );

    const { unmount } = renderPractice("/practice/two-sum");
    expect(await screen.findByText("Không thể tải chi tiết bài tập")).toBeVisible();
    fail = false;
    await user.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByRole("heading", { name: "Two Sum" })).toBeVisible();
    unmount();
  });
});
