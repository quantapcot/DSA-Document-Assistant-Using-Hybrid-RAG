import { QueryClient } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppProviders } from "@/App";
import { server } from "@/mocks/server";
import { resetMockBackend } from "@/mocks/state";
import type { WorkspaceEditorProps } from "@/components/practice/workspace/WorkspaceEditor";
import type { TutorAssistResponse, TutorModesResponse } from "@/types/tutor";
import { authEndpoint } from "./auth-handlers";
import { PRACTICE_MOCK_PROBLEMS } from "./practice-handlers";

vi.mock("@/components/practice/workspace/WorkspaceEditor", () => ({
  default: (props: WorkspaceEditorProps) => (
    <textarea
      aria-label="Mã nguồn bài tập"
      data-model={props.modelPath}
      value={props.code}
      onChange={(event) => props.onChange(event.target.value)}
    />
  ),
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

const accessPayload = (user = USER_A, accessToken = "alice.access.jwt") => ({
  access_token: accessToken,
  token_type: "Bearer",
  expires_in: 900,
  user,
});

function buildModesResponse(ragActive = true): TutorModesResponse {
  return {
    modes: [
      {
        mode: "explain_code",
        enabled: true,
        label_vi: "Giải thích mã nguồn",
        description_vi: "Giải thích từng bước luồng chạy mã nguồn.",
        requires_source_code: true,
        requires_user_question: false,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: false,
        completion_budget: 700,
      },
      {
        mode: "context_qa",
        enabled: true,
        label_vi: "Hỏi đáp ngữ cảnh bài tập",
        description_vi: "Trả lời câu hỏi dựa trên đề bài và mã nguồn hiện tại.",
        requires_source_code: false,
        requires_user_question: true,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: false,
        completion_budget: 650,
      },
      {
        mode: "debug_assistance",
        enabled: true,
        label_vi: "Hỗ trợ gỡ lỗi tĩnh",
        description_vi: "Phân tích nghi vấn lỗi logic và trường hợp biên.",
        requires_source_code: true,
        requires_user_question: false,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: false,
        completion_budget: 700,
      },
      {
        mode: "code_review",
        enabled: true,
        label_vi: "Đánh giá mã nguồn",
        description_vi: "Đánh giá cấu trúc và đề xuất cải thiện.",
        requires_source_code: true,
        requires_user_question: false,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: false,
        completion_budget: 700,
      },
      {
        mode: "progressive_hints",
        enabled: true,
        label_vi: "Gợi ý từng bước",
        description_vi: "Gợi ý 3 cấp độ không đưa lời giải hoàn chỉnh.",
        requires_source_code: false,
        requires_user_question: false,
        supports_hint_level: true,
        uses_judge_context: false,
        uses_rag_knowledge: ragActive,
        completion_budget: 650,
      },
      {
        mode: "algorithm_explanation",
        enabled: true,
        label_vi: "Giải thích thuật toán",
        description_vi: "Giải thích nguyên lý và bất biến thuật toán.",
        requires_source_code: false,
        requires_user_question: false,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: ragActive,
        completion_budget: 750,
      },
      {
        mode: "complexity_analysis",
        enabled: true,
        label_vi: "Phân tích độ phức tạp",
        description_vi: "Phân tích độ phức tạp thời gian và bộ nhớ phụ.",
        requires_source_code: true,
        requires_user_question: false,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: false,
        completion_budget: 600,
      },
      {
        mode: "optimization_suggestions",
        enabled: true,
        label_vi: "Đề xuất tối ưu",
        description_vi: "Chỉ ra nút thắt hiệu năng và phương án tối ưu.",
        requires_source_code: true,
        requires_user_question: false,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: ragActive,
        completion_budget: 700,
      },
      {
        mode: "dsa_knowledge",
        enabled: ragActive,
        label_vi: "Kiến thức DSA (Hybrid RAG)",
        description_vi: "Truy xuất lý thuyết DSA có trích dẫn từ kho tri thức hệ thống.",
        requires_source_code: false,
        requires_user_question: true,
        supports_hint_level: false,
        uses_judge_context: false,
        uses_rag_knowledge: ragActive,
        completion_budget: 700,
      },
    ],
    limits: {
      max_source_code_bytes: 32768,
      max_user_question_chars: 1000,
      max_http_body_bytes: 65536,
      max_admission_tokens: 3800,
      max_completion_tokens: 900,
    },
    rag_integration_status: ragActive ? "active" : "not_available",
    judge_integration_status: "provisional_unavailable",
  };
}

function renderProblemPage(slug = PRACTICE_MOCK_PROBLEMS[0].slug) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <MemoryRouter initialEntries={[`/practice/${slug}`]}>
      <AppProviders queryClient={queryClient} />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  resetMockBackend({ seedFirstSession: false });
  localStorage.clear();
});

describe("State 6.6.5 / 6.6.6 — Frontend AI Code Tutor Integration", () => {
  it("connects WorkspaceHandle.getTutorContext(), enforces submission_id=null, renders provenance/citations, and preserves editor draft", async () => {
    const user = userEvent.setup();
    const problem = PRACTICE_MOCK_PROBLEMS[0];
    let capturedAuthHeader = "";
    const capturedBodies: Array<Record<string, unknown>> = [];

    server.use(
      http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())),
      http.get(/\/api\/practice\/problems\/[^/]+$/, () => HttpResponse.json(problem)),
      http.get(/\/api\/practice\/tutor\/modes$/, ({ request }) => {
        capturedAuthHeader = request.headers.get("Authorization") ?? "";
        return HttpResponse.json(buildModesResponse(true));
      }),
      http.post(/\/api\/practice\/tutor\/assist$/, async ({ request }) => {
        capturedBodies.push((await request.json()) as Record<string, unknown>);
        const response: TutorAssistResponse = {
          request_id: "tutor_test_001",
          problem_id: problem.id,
          problem_version_id: problem.version_id,
          language: "cpp17",
          mode: "explain_code",
          hint_level: 1,
          generation_mode: "llm",
          generation_error: null,
          judge_context_status: "not_provided",
          summary: "Đoạn mã dùng vòng lặp tuyến tính để tìm hai phần tử thỏa điều kiện.",
          sections: [
            {
              title: "Phân tích luồng thực thi",
              content_md: "Vòng lặp duyệt qua từng phần tử và kiểm tra tổng trong **O(n)**.",
              source_basis: "ai_inferred",
            },
            {
              title: "Kiến thức Bảng băm liên quan",
              content_md: "Hash map cho phép tra cứu trung bình O(1) [1].",
              source_basis: "rag_grounded",
            },
          ],
          diagnostics: [
            {
              category: "edge_case",
              severity: "medium",
              source: "ai_inferred",
              line_range: [3, 5],
              message: "Cần kiểm tra trường hợp mảng rỗng.",
              suggestion: "Thêm kiểm tra kích thước mảng trước vòng lặp.",
            },
          ],
          complexity: {
            time_complexity: "O(n)",
            space_complexity: "O(n)",
            meets_problem_limits: true,
            confidence: "high",
            reasoning: "Một lượt duyệt kết hợp bảng băm phù hợp với n <= 10^5.",
          },
          next_steps: ["Kiểm tra lại trường hợp trùng phần tử."],
          citations: [
            {
              label: 1,
              filename: "kb03_hashing.md",
              page: null,
              section: "Hash Table Complexity",
              snippet: "Expected O(1) lookup with well-distributed hash function.",
            },
          ],
          disclaimer: "Đây là phân tích tĩnh từ AI Code Tutor; chưa có kết quả chấm bài từ Judge.",
        };
        return HttpResponse.json(response);
      }),
    );

    renderProblemPage(problem.slug);

    // Wait for editor to load and edit source code
    const editor = (await screen.findByLabelText("Mã nguồn bài tập")) as HTMLTextAreaElement;
    const customCode = "// custom draft\nint main() { return 0; }";
    fireEvent.change(editor, { target: { value: customCode } });
    expect(editor.value).toBe(customCode);

    // Open Tutor Panel
    await user.click(screen.getByTestId("tutor-toggle-button"));

    // Verify Judge-unavailable notice & all 9 modes rendered
    expect(await screen.findByTestId("tutor-judge-unavailable-notice")).toHaveTextContent(
      /Chưa tích hợp hệ thống chấm bài Judge/i,
    );
    expect(await screen.findByTestId("tutor-mode-explain_code")).toBeInTheDocument();
    expect(screen.getByTestId("tutor-mode-dsa_knowledge")).toBeEnabled();
    expect(capturedAuthHeader).toBe("Bearer alice.access.jwt");

    // Submit Tutor request
    await user.type(screen.getByTestId("tutor-question-input"), "Giải thích vòng lặp này");
    await user.click(screen.getByTestId("tutor-submit-button"));

    // Verify response rendered
    expect(await screen.findByTestId("tutor-response-card")).toBeInTheDocument();
    expect(screen.getByTestId("tutor-summary")).toHaveTextContent(/vòng lặp tuyến tính/i);
    expect(screen.getByTestId("tutor-complexity-card")).toHaveTextContent("O(n)");
    expect(screen.getByText("kb03_hashing.md")).toBeInTheDocument();
    expect(screen.getByTestId("tutor-disclaimer")).toHaveTextContent(/chưa có kết quả chấm bài từ Judge/i);

    // Verify exact wire payload contract: live source code, submission_id=null, NO executionResult
    expect(capturedBodies).toHaveLength(1);
    const capturedBody = capturedBodies[0];
    expect(capturedBody.problem_id).toBe(problem.id);
    expect(capturedBody.problem_version_id).toBe(problem.version_id);
    expect(capturedBody.source_code).toBe(customCode);
    expect(capturedBody.mode).toBe("explain_code");
    expect(capturedBody.submission_id).toBeNull();
    expect(capturedBody).not.toHaveProperty("executionResult");
    expect(capturedBody).not.toHaveProperty("verdict");

    // Verify editor code & local draft remain completely untouched
    expect((screen.getByLabelText("Mã nguồn bài tập") as HTMLTextAreaElement).value).toBe(customCode);
  });

  it("supports progressive_hints with hint_level 1..3 anti-spoiler badge and validates required user_question for dsa_knowledge", async () => {
    const user = userEvent.setup();
    const problem = PRACTICE_MOCK_PROBLEMS[0];
    const recordedBodies: Array<Record<string, unknown>> = [];

    server.use(
      http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())),
      http.get(/\/api\/practice\/problems\/[^/]+$/, () => HttpResponse.json(problem)),
      http.get(/\/api\/practice\/tutor\/modes$/, () => HttpResponse.json(buildModesResponse(true))),
      http.post(/\/api\/practice\/tutor\/assist$/, async ({ request }) => {
        recordedBodies.push((await request.json()) as Record<string, unknown>);
        return HttpResponse.json({
          request_id: "tutor_hint_002",
          problem_id: problem.id,
          problem_version_id: problem.version_id,
          language: "cpp17",
          mode: "progressive_hints",
          hint_level: 2,
          generation_mode: "llm",
          generation_error: null,
          judge_context_status: "not_provided",
          summary: "Gợi ý cấp 2: dùng bảng băm lưu phần bù.",
          sections: [
            {
              title: "Cấu trúc dữ liệu & Bất biến",
              content_md: "Lưu các giá trị đã duyệt vào hash map để kiểm tra `target - x`.",
              source_basis: "ai_inferred",
            },
          ],
          diagnostics: [],
          complexity: null,
          next_steps: ["Thử viết lại vòng lặp một lượt."],
          citations: [],
          disclaimer: "Gợi ý từng bước không cung cấp lời giải hoàn chỉnh.",
        });
      }),
    );

    renderProblemPage(problem.slug);
    await screen.findByLabelText("Mã nguồn bài tập");
    await user.click(screen.getByTestId("tutor-toggle-button"));

    // Select dsa_knowledge without question -> client validation blocks submit
    await user.click(await screen.findByTestId("tutor-mode-dsa_knowledge"));
    await user.click(screen.getByTestId("tutor-submit-button"));
    expect(await screen.findByTestId("tutor-validation-error")).toHaveTextContent(/yêu cầu nhập câu hỏi/i);
    expect(recordedBodies).toHaveLength(0);

    // Select progressive_hints level 2 and submit
    await user.click(screen.getByTestId("tutor-mode-progressive_hints"));
    expect(screen.getByTestId("tutor-hint-level-section")).toBeInTheDocument();
    await user.click(screen.getByTestId("tutor-hint-level-2"));
    await user.click(screen.getByTestId("tutor-submit-button"));

    expect(await screen.findByTestId("tutor-antispiler-badge")).toHaveTextContent(/Cấp 2/i);
    expect(recordedBodies).toHaveLength(1);
    expect(recordedBodies[0].mode).toBe("progressive_hints");
    expect(recordedBodies[0].hint_level).toBe(2);
    expect(recordedBodies[0].submission_id).toBeNull();
  });

  it("disables dsa_knowledge when RAG is inactive and displays HTTP 429 Retry-After cleanly", async () => {
    const user = userEvent.setup();
    const problem = PRACTICE_MOCK_PROBLEMS[0];

    server.use(
      http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())),
      http.get(/\/api\/practice\/problems\/[^/]+$/, () => HttpResponse.json(problem)),
      http.get(/\/api\/practice\/tutor\/modes$/, () => HttpResponse.json(buildModesResponse(false))),
      http.post(/\/api\/practice\/tutor\/assist$/, () =>
        HttpResponse.json(
          { detail: { code: "rate_limited", message: "Vượt giới hạn yêu cầu AI Code Tutor." } },
          { status: 429, headers: { "Retry-After": "42" } },
        ),
      ),
    );

    renderProblemPage(problem.slug);
    await screen.findByLabelText("Mã nguồn bài tập");
    await user.click(screen.getByTestId("tutor-toggle-button"));

    expect(await screen.findByTestId("tutor-mode-dsa_knowledge")).toBeDisabled();
    await user.click(screen.getByTestId("tutor-submit-button"));

    const errBox = await screen.findByTestId("tutor-api-error");
    expect(errBox).toHaveTextContent(/42 giây/i);
  });

  it("allows cancelling in-flight Tutor requests without mutating editor code", async () => {
    const user = userEvent.setup();
    const problem = PRACTICE_MOCK_PROBLEMS[0];

    server.use(
      http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())),
      http.get(/\/api\/practice\/problems\/[^/]+$/, () => HttpResponse.json(problem)),
      http.get(/\/api\/practice\/tutor\/modes$/, () => HttpResponse.json(buildModesResponse(true))),
      http.post(/\/api\/practice\/tutor\/assist$/, async ({ request }) => {
        await new Promise((_resolve, reject) => {
          request.signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        });
        return HttpResponse.json({});
      }),
    );

    renderProblemPage(problem.slug);
    const editor = (await screen.findByLabelText("Mã nguồn bài tập")) as HTMLTextAreaElement;
    const originalCode = editor.value;

    await user.click(screen.getByTestId("tutor-toggle-button"));
    await screen.findByTestId("tutor-mode-explain_code");
    await user.click(screen.getByTestId("tutor-submit-button"));

    const cancelBtn = await screen.findByTestId("tutor-cancel-button");
    await user.click(cancelBtn);

    expect(await screen.findByTestId("tutor-validation-error")).toHaveTextContent(/Đã hủy chờ phản hồi/i);
    expect((screen.getByLabelText("Mã nguồn bài tập") as HTMLTextAreaElement).value).toBe(originalCode);
  });

  it("binds verified submission_id from WorkspaceHandle executionResult when Judge integration is active (State 6.6.2B/6.6.6)", async () => {
    const user = userEvent.setup();
    const problem = PRACTICE_MOCK_PROBLEMS[0];
    const execId = "99999999-9999-4999-8999-999999999999";
    const capturedBodies: Array<Record<string, unknown>> = [];

    server.use(
      http.post(authEndpoint("refresh"), () => HttpResponse.json(accessPayload())),
      http.get(/\/api\/practice\/problems\/[^/]+$/, () => HttpResponse.json(problem)),
      http.get(/\/api\/practice\/execution-capabilities$/, () =>
        HttpResponse.json({ ready: true, languages: ["cpp17", "python3"] }),
      ),
      http.get(/\/api\/practice\/submissions/, () =>
        HttpResponse.json({ items: [], nextCursor: null }),
      ),
      http.post(/\/api\/practice\/run$/, () =>
        HttpResponse.json({ id: execId, status: "queued" }, { status: 202 }),
      ),
      http.get(new RegExp(`/api/practice/executions/${execId}$`), () =>
        HttpResponse.json({
          id: execId,
          status: "completed",
          language: problem.languages[0].language,
          acceptedAt: "2026-12-13T16:00:00Z",
          verdict: "wrong_answer",
          runtimeMs: 12,
          memoryKiB: 4096,
          problemId: problem.id,
          problemVersionId: problem.version_id,
          kind: "run",
          publicTestcases: [{ position: 1, verdict: "wrong_answer", stdout: "1 0\n", runtimeMs: 12, memoryKiB: 4096 }],
        }),
      ),
      http.get(/\/api\/practice\/tutor\/modes$/, () =>
        HttpResponse.json({
          ...buildModesResponse(true),
          judge_integration_status: "active",
        }),
      ),
      http.post(/\/api\/practice\/tutor\/assist$/, async ({ request }) => {
        capturedBodies.push((await request.json()) as Record<string, unknown>);
        return HttpResponse.json({
          request_id: "tutor_judge_001",
          problem_id: problem.id,
          problem_version_id: problem.version_id,
          language: problem.languages[0].language,
          mode: "debug_assistance",
          hint_level: 1,
          generation_mode: "llm",
          generation_error: null,
          judge_context_status: "attached_verified",
          submission_id: execId,
          judge_verdict: "wrong_answer",
          summary: "Kết quả Judge cho thấy output ví dụ #1 sai thứ tự chỉ số.",
          sections: [
            {
              title: "Phân tích từ kết quả công khai",
              content_md: "Kiểm tra lại thứ tự in chỉ số.",
              source_basis: "ai_inferred",
            },
          ],
          diagnostics: [
            {
              category: "logic",
              severity: "high",
              source: "judge_confirmed",
              line_range: [1, 1],
              message: "Đầu ra công khai #1 trả `1 0` thay vì `0 1`.",
              suggestion: "Đảm bảo in chỉ số nhỏ trước.",
            },
          ],
          complexity: null,
          next_steps: ["Chỉnh thứ tự in rồi Chạy thử lại."],
          citations: [],
          disclaimer: "Kết hợp kết quả chấm công khai đã được Judge xác thực.",
        });
      }),
    );

    renderProblemPage(problem.slug);
    await screen.findByLabelText("Mã nguồn bài tập");

    // Trigger Run so WorkspaceHandle.getTutorContext() has a verified completed executionResult
    const runBtn = await screen.findByRole("button", { name: /^Run$/ });
    await waitFor(() => expect(runBtn).toBeEnabled());
    await user.click(runBtn);
    await screen.findByText(/Run · Đã chấm xong/, {}, { timeout: 4000 });

    // Open Tutor Panel -> active Judge notice -> switch to debug_assistance -> submit
    await user.click(screen.getByTestId("tutor-toggle-button"));
    expect(await screen.findByTestId("tutor-judge-active-notice")).toBeInTheDocument();
    await user.click(screen.getByTestId("tutor-mode-debug_assistance"));
    await user.click(screen.getByTestId("tutor-submit-button"));

    expect(await screen.findByTestId("tutor-judge-verified-badge")).toHaveTextContent(/wrong_answer/i);
    expect(capturedBodies).toHaveLength(1);
    expect(capturedBodies[0].submission_id).toBe(execId);
    expect(capturedBodies[0]).not.toHaveProperty("verdict");
  });
});
