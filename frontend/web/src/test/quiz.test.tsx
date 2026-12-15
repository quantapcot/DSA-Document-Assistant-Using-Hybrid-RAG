import { QueryClient } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import { AppProviders } from "@/App";
import { server } from "@/mocks/server";
import { resetMockBackend } from "@/mocks/state";

function renderQuiz() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <MemoryRouter initialEntries={["/quiz"]}>
      <AppProviders queryClient={queryClient} />
    </MemoryRouter>,
  );
}

describe("Interactive Quiz workflow", () => {
  beforeEach(() => {
    resetMockBackend({ seedFirstSession: false });
    window.sessionStorage?.clear();
  });

  it("hides correct_index and explanation before submission, tracks progress, and scores 0-based after submission", async () => {
    const user = userEvent.setup();
    renderQuiz();

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "AVL" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "AVL" }));
    await user.selectOptions(screen.getByLabelText(/Số câu hỏi/i), "2");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));

    await waitFor(() => {
      expect(screen.getByText(/Câu 1\/2/i)).toBeInTheDocument();
    });

    // Must NOT reveal explanation or correct answer label before submission
    expect(screen.queryByText("Giải thích")).not.toBeInTheDocument();
    expect(screen.queryByText(/Đáp án đúng/i)).not.toBeInTheDocument();

    // Prevent submitting incomplete quiz
    await user.click(screen.getByRole("button", { name: /Nộp bài & Chấm điểm/i }));
    expect(screen.getByRole("alert")).toHaveTextContent("0/2 câu");

    // Answer Q1 correctly (index 0) and navigate to Q2
    const radios1 = screen.getAllByRole("radio");
    await user.click(radios1[0]);
    expect(screen.getByTestId("quiz-answered-tracker")).toHaveTextContent("Đã trả lời: 1/2 câu");

    await user.click(screen.getByRole("button", { name: /Câu tiếp/i }));
    expect(screen.getByText(/Câu 2\/2/i)).toBeInTheDocument();

    // Answer Q2 incorrectly (index 0, correct_index is 1)
    const radios2 = screen.getAllByRole("radio");
    await user.click(radios2[0]);
    expect(screen.getByTestId("quiz-answered-tracker")).toHaveTextContent("Đã trả lời: 2/2 câu");

    await user.click(screen.getByRole("button", { name: /Nộp bài & Chấm điểm/i }));

    await waitFor(() => {
      expect(screen.getByTestId("quiz-final-score")).toHaveTextContent("1/2 câu đúng (50%)");
    });
    expect(screen.getAllByText("Giải thích")).toHaveLength(2);
    expect(screen.getByTestId("quiz-review-0")).toHaveTextContent("Đúng");
    expect(screen.getByTestId("quiz-review-1")).toHaveTextContent("Sai");
  });

  it("handles partial quiz (3/5) explicitly and scores based on actual generated count", async () => {
    const user = userEvent.setup();
    renderQuiz();

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Dijkstra" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Dijkstra" }));
    await user.selectOptions(screen.getByLabelText(/Số câu hỏi/i), "5");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));

    await waitFor(() => {
      expect(screen.getByTestId("partial-quiz-banner")).toHaveTextContent("Chỉ tạo được 3/5 câu đạt kiểm chứng");
    });
    expect(screen.getByText(/3 câu khả dụng/i)).toBeInTheDocument();
    expect(screen.getByTestId("quiz-answered-tracker")).toHaveTextContent("0/3 câu");

    // Answer all 3 available questions correctly (index 1 for all 3 Dijkstra questions)
    for (let i = 0; i < 3; i += 1) {
      const radios = screen.getAllByRole("radio");
      await user.click(radios[1]);
      if (i < 2) {
        await user.click(screen.getByRole("button", { name: /Câu tiếp/i }));
      }
    }

    await user.click(screen.getByRole("button", { name: /Nộp bài & Chấm điểm/i }));
    await waitFor(() => {
      expect(screen.getByTestId("quiz-final-score")).toHaveTextContent("3/3 câu đúng (100%)");
    });
  });

  it("handles empty quiz, provider unavailable error, and HTTP 422 mixed-topic validation", async () => {
    const user = userEvent.setup();
    renderQuiz();

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    const input = screen.getByLabelText(/Chủ đề DSA/i);

    // 1. Mixed topic -> HTTP 422
    await user.type(input, "Tree, Graph, Sorting");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/chỉ nhận một chủ đề/i);
    });

    // 2. Empty quiz (abstained)
    await user.clear(input);
    await user.type(input, "Segment Tree");
    expect(screen.getByLabelText("Số câu hỏi")).toHaveValue("5");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));
    await waitFor(() => {
      expect(screen.getByText('Chưa thể tạo câu hỏi cho "Segment Tree"')).toBeInTheDocument();
      expect(screen.queryAllByRole("radio")).toHaveLength(0);
    });

    // 3. Quota exhausted (unavailable)
    await user.click(screen.getByRole("button", { name: /Chọn chủ đề khác/i }));
    const input2 = screen.getByLabelText(/Chủ đề DSA/i);
    await user.clear(input2);
    await user.type(input2, "quota");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));
    await waitFor(() => {
      expect(screen.getByText(/Không thể sinh nội dung \(Unavailable\)/i)).toBeInTheDocument();
    });
  });

  it("prevents late quiz response from updating UI after switching sessions", async () => {
    const user = userEvent.setup();
    let resolveDelayed!: (res: Response) => void;
    server.use(
      http.post(/\/api\/quiz$/, () => new Promise<Response>((resolve) => {
        resolveDelayed = resolve;
      })),
    );

    renderQuiz();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    await user.type(screen.getByLabelText(/Chủ đề DSA/i), "AVL");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));

    await user.click(screen.getByRole("button", { name: /Tạo phiên học mới/i }));
    await user.click(screen.getByRole("button", { name: /Mở phiên mới/i }));

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("Chưa có tài liệu trong phiên");
    });

    resolveDelayed(
      HttpResponse.json({
        query: "AVL",
        answer: "LATE_LEAKED_QUIZ",
        citations: [],
        confidence_score: 0.9,
        is_safe: true,
        generation_mode: "llm",
        generation_error: null,
        requested_count: 1,
        generated_count: 1,
        questions: [
          {
            topic: "AVL",
            question: "LATE_LEAKED_QUESTION",
            options: ["A", "B", "C", "D"],
            correct_index: 0,
            explanation: "E",
            sources: [1],
            evidence: [],
          },
        ],
      }),
    );

    await waitFor(() => {
      expect(screen.queryByText("LATE_LEAKED_QUESTION")).not.toBeInTheDocument();
    });
  });

  it("sends selected quiz_generation_mode (topic_based default vs document_grounded) and renders code markdown safely", async () => {
    const user = userEvent.setup();
    const capturedBodies: Array<Record<string, unknown>> = [];
    server.use(
      http.post(/\/api\/quiz$/, async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>;
        capturedBodies.push(body);
        return HttpResponse.json({
          query: String(body.topic ?? "AVL"),
          answer: "Đã tạo đủ 1/1 câu.",
          citations: [],
          confidence_score: 1,
          is_safe: true,
          generation_mode: "llm",
          generation_error: null,
          quiz_generation_mode: body.quiz_generation_mode ?? "topic_based",
          requested_count: 1,
          generated_count: 1,
          questions: [
            {
              topic: String(body.topic ?? "AVL"),
              question: "Đoạn mã sau in ra gì?\n```python\nx = 2 + 3\nprint(x)\n```",
              options: ["4", "5", "6", "7"],
              correct_index: 1,
              explanation: "Biến `x` bằng `5` nên kết quả là `5`.",
              sources: [],
              evidence: [],
              question_source: "ai_generated",
              question_type: "code_trace",
            },
          ],
        });
      }),
    );

    renderQuiz();
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "AVL" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "AVL" }));
    await user.selectOptions(screen.getByLabelText(/Số câu hỏi/i), "1");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));

    await waitFor(() => {
      expect(screen.getByText(/Đoạn mã sau in ra gì/i)).toBeInTheDocument();
    });
    expect(capturedBodies[0]?.quiz_generation_mode).toBe("topic_based");
    expect(screen.getByText("AI theo chủ đề")).toBeInTheDocument();

    // Switch to new quiz & choose document_grounded mode
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm khác/i }));
    await user.click(screen.getByLabelText(/Bám sát tài liệu/i));
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));

    await waitFor(() => {
      expect(capturedBodies.length).toBe(2);
    });
    expect(capturedBodies[1]?.quiz_generation_mode).toBe("document_grounded");
  });

  it("preserves authenticated serverAttempt across route navigation (/quiz -> /chat -> /quiz), warns on incomplete submit, and grades on server (IMP-02)", async () => {
    const user = userEvent.setup();
    let submitCalls = 0;

    server.use(
      http.post(/\/api\/auth\/refresh$/, () =>
        HttpResponse.json({
          access_token: "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMTExMTExMSJ9.signature123",
          token_type: "Bearer",
          expires_in: 900,
          user: {
            id: "11111111-1111-1111-1111-111111111111",
            email: "learner@example.com",
            role: "user",
            status: "active",
            verified_at: "2026-12-12T00:00:00Z",
            created_at: "2026-12-12T00:00:00Z",
            updated_at: "2026-12-12T00:00:00Z",
          },
        }),
      ),
      http.get(/\/api\/learning\/workspace$/, () =>
        HttpResponse.json({
          workspace_id: "acct-11111111111111111111111111111111",
          corpus_id: "account-study",
          user_id: "11111111-1111-1111-1111-111111111111",
          persistent: true,
          created_at: "2026-12-12T00:00:00Z",
        }),
      ),
      http.get(/\/api\/documents$/, () =>
        HttpResponse.json({
          documents: [{ document_id: "d1", filename: "avl.pdf", chunk_count: 4, page_count: 2, file_type: "pdf", size_kb: 12, uploaded_at: "2026-12-15T00:00:00Z" }],
          total: 1,
          workspace_id: "acct-11111111111111111111111111111111",
          corpus_id: "account-study",
        }),
      ),
      http.post(/\/api\/study-topics$/, () =>
        HttpResponse.json({
          workspace_id: "acct-11111111111111111111111111111111",
          corpus_id: "account-study",
          topic_filter: null,
          topics: [],
          total: 0,
          supported_count: 0,
          mentioned_only_count: 0,
          uncertain_count: 0,
          warnings: [],
          extraction_version: "state6.8.4-v2",
          llm_calls: 0,
          cache_hit: true,
        }),
      ),
      http.get(/\/api\/learning\/conversations/, () =>
        HttpResponse.json({ total: 0, limit: 20, offset: 0, items: [] }),
      ),
      http.get(/\/api\/learning\/quiz-history/, () =>
        HttpResponse.json({
          total: 1,
          limit: 8,
          offset: 0,
          items: [
            {
              attempt_id: "hist-attempt-1",
              workspace_id: "acct-11111111111111111111111111111111",
              topic: "AVL",
              mode: "exam",
              status: "submitted",
              requested_count: 2,
              generated_count: 2,
              answered_count: 2,
              correct_count: 1,
              score_percent: 50,
              created_at: "2026-12-15T10:00:00Z",
              submitted_at: "2026-12-15T10:02:00Z",
            },
          ],
        }),
      ),
      http.get(/\/api\/quiz\/attempts\/hist-attempt-1$/, () =>
        HttpResponse.json({
          attempt_id: "hist-attempt-1",
          workspace_id: "acct-11111111111111111111111111111111",
          topic: "AVL",
          mode: "exam",
          quiz_generation_mode: "topic_based",
          status: "submitted",
          generation_status: "llm",
          message: null,
          requested_count: 2,
          generated_count: 2,
          answered_count: 2,
          correct_count: 1,
          score_percent: 50,
          created_at: "2026-12-15T10:00:00Z",
          submitted_at: "2026-12-15T10:02:00Z",
          idempotent_replay: false,
          questions: [
            {
              question_index: 0,
              topic: "AVL",
              question: "Câu lịch sử 1 về AVL",
              options: ["Đúng 1", "Sai 1", "Sai 2", "Sai 3"],
              evidence: [],
              correct_index: 0,
              explanation: "Giải thích lịch sử 1",
              selected_index: 0,
              is_correct: true,
              question_source: "ai_generated",
            },
            {
              question_index: 1,
              topic: "AVL",
              question: "Câu lịch sử 2 về AVL",
              options: ["Sai A", "Đúng B", "Sai C", "Sai D"],
              evidence: [],
              correct_index: 1,
              explanation: "Giải thích lịch sử 2",
              selected_index: 0,
              is_correct: false,
              question_source: "solver_verified",
            },
          ],
        }),
      ),
      http.post(/\/api\/quiz\/attempts$/, () =>
        HttpResponse.json({
          attempt_id: "exam-attempt-99",
          workspace_id: "acct-11111111111111111111111111111111",
          topic: "AVL",
          mode: "exam",
          quiz_generation_mode: "topic_based",
          status: "created",
          generation_status: "llm",
          message: null,
          requested_count: 2,
          generated_count: 2,
          answered_count: 0,
          correct_count: 0,
          score_percent: null,
          created_at: "2026-12-16T01:00:00Z",
          submitted_at: null,
          idempotent_replay: false,
          questions: [
            {
              question_index: 0,
              topic: "AVL",
              question: "Câu Exam 1 (ẩn đáp án)",
              options: ["Opt A", "Opt B", "Opt C", "Opt D"],
              evidence: [],
              correct_index: null,
              explanation: null,
              selected_index: null,
              is_correct: null,
              question_source: "solver_verified",
            },
            {
              question_index: 1,
              topic: "AVL",
              question: "Câu Exam 2 (ẩn đáp án)",
              options: ["Opt 1", "Opt 2", "Opt 3", "Opt 4"],
              evidence: [],
              correct_index: null,
              explanation: null,
              selected_index: null,
              is_correct: null,
              question_source: "ai_generated",
            },
          ],
        }),
      ),
      http.post(/\/api\/quiz\/attempts\/exam-attempt-99\/submit$/, () => {
        submitCalls += 1;
        return HttpResponse.json({
          attempt_id: "exam-attempt-99",
          workspace_id: "acct-11111111111111111111111111111111",
          topic: "AVL",
          mode: "exam",
          quiz_generation_mode: "topic_based",
          status: "submitted",
          generation_status: "llm",
          message: null,
          requested_count: 2,
          generated_count: 2,
          answered_count: 1,
          correct_count: 1,
          score_percent: 50,
          created_at: "2026-12-16T01:00:00Z",
          submitted_at: "2026-12-16T01:02:00Z",
          idempotent_replay: false,
          questions: [
            {
              question_index: 0,
              topic: "AVL",
              question: "Câu Exam 1 (ẩn đáp án)",
              options: ["Opt A", "Opt B", "Opt C", "Opt D"],
              evidence: [],
              correct_index: 0,
              explanation: "Server giải thích 1",
              selected_index: 0,
              is_correct: true,
              question_source: "solver_verified",
            },
            {
              question_index: 1,
              topic: "AVL",
              question: "Câu Exam 2 (ẩn đáp án)",
              options: ["Opt 1", "Opt 2", "Opt 3", "Opt 4"],
              evidence: [],
              correct_index: 1,
              explanation: "Server giải thích 2",
              selected_index: null,
              is_correct: false,
              question_source: "ai_generated",
            },
          ],
        });
      }),
    );

    renderQuiz();

    // Wait for initial session bootstrap to settle before switching into Account Workspace
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Dùng không gian tài khoản/i })).toBeInTheDocument();
    });
    await user.click(screen.getByRole("button", { name: /Dùng không gian tài khoản/i }));

    // 1. History panel loads & allows viewing past attempt + filtering wrong answers
    await waitFor(() => {
      expect(screen.getByTestId("quiz-history-card")).toBeInTheDocument();
    });
    await user.click(screen.getByRole("button", { name: /Xem lại/i }));
    await waitFor(() => {
      expect(screen.getByTestId("quiz-final-score")).toHaveTextContent("1/2 câu đúng (50%)");
    });
    await user.click(screen.getByRole("button", { name: /Chỉ xem câu làm sai/i }));
    expect(screen.queryByTestId("quiz-review-0")).not.toBeInTheDocument();
    expect(screen.getByTestId("quiz-review-1")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Làm bài mới/i }));

    // 2. Create authenticated exam attempt
    await waitFor(() => {
      expect(screen.getByLabelText(/Chủ đề DSA/i)).toBeInTheDocument();
    });
    await user.clear(screen.getByLabelText(/Chủ đề DSA/i));
    await user.type(screen.getByLabelText(/Chủ đề DSA/i), "AVL");
    await user.selectOptions(screen.getByLabelText(/Số câu hỏi/i), "2");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));

    await waitFor(() => {
      expect(screen.getByText(/Câu Exam 1/i)).toBeInTheDocument();
    });

    // Answer Q1 only
    await user.click(screen.getAllByRole("radio")[0]);

    // Navigate away to Chat and back to Quiz -> serverAttempt MUST survive!
    await user.click(screen.getByRole("link", { name: /Hỏi đáp/i }));
    await waitFor(() => {
      expect(screen.queryByText(/Câu Exam 1/i)).not.toBeInTheDocument();
    });
    await user.click(screen.getByRole("link", { name: /Trắc nghiệm/i }));
    await waitFor(() => {
      expect(screen.getByText(/Câu Exam 1/i)).toBeInTheDocument();
    });

    // First click warns about 1 unanswered question instead of silently submitting
    await user.click(screen.getByRole("button", { name: /Nộp bài & Chấm điểm/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/1 câu chưa trả lời/i);
    expect(submitCalls).toBe(0);

    // Confirm submit -> MUST hit server submit endpoint (not client fallback 0/2!)
    await user.click(screen.getByTestId("confirm-incomplete-submit"));
    await waitFor(() => {
      expect(screen.getByTestId("quiz-final-score")).toHaveTextContent("1/2 câu đúng (50%)");
    });
    expect(submitCalls).toBe(1);
    expect(screen.getByText("Server giải thích 1")).toBeInTheDocument();
  });

  it("reveals immediate feedback in authenticated Practice Mode when confirming an answer", async () => {
    const user = userEvent.setup();
    server.use(
      http.post(/\/api\/auth\/refresh$/, () =>
        HttpResponse.json({
          access_token: "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMTExMTExMSJ9.signature123",
          token_type: "Bearer",
          expires_in: 900,
          user: {
            id: "11111111-1111-1111-1111-111111111111",
            email: "learner@example.com",
            role: "user",
            status: "active",
            verified_at: "2026-12-12T00:00:00Z",
            created_at: "2026-12-12T00:00:00Z",
            updated_at: "2026-12-12T00:00:00Z",
          },
        }),
      ),
      http.get(/\/api\/learning\/workspace$/, () =>
        HttpResponse.json({
          workspace_id: "acct-11111111111111111111111111111111",
          corpus_id: "account-study",
          user_id: "11111111-1111-1111-1111-111111111111",
          persistent: true,
          created_at: "2026-12-12T00:00:00Z",
        }),
      ),
      http.get(/\/api\/documents$/, () =>
        HttpResponse.json({
          documents: [{ document_id: "d1", filename: "avl.pdf", chunk_count: 4, page_count: 2, file_type: "pdf", size_kb: 12, uploaded_at: "2026-12-15T00:00:00Z" }],
          total: 1,
          workspace_id: "acct-11111111111111111111111111111111",
          corpus_id: "account-study",
        }),
      ),
      http.post(/\/api\/study-topics$/, () =>
        HttpResponse.json({
          workspace_id: "acct-11111111111111111111111111111111",
          corpus_id: "account-study",
          topic_filter: null,
          topics: [],
          total: 0,
          supported_count: 0,
          mentioned_only_count: 0,
          uncertain_count: 0,
          warnings: [],
          extraction_version: "state6.8.4-v2",
          llm_calls: 0,
          cache_hit: true,
        }),
      ),
      http.get(/\/api\/learning\/conversations/, () =>
        HttpResponse.json({ total: 0, limit: 20, offset: 0, items: [] }),
      ),
      http.get(/\/api\/learning\/quiz-history/, () =>
        HttpResponse.json({ total: 0, limit: 8, offset: 0, items: [] }),
      ),
      http.post(/\/api\/quiz\/attempts$/, () =>
        HttpResponse.json({
          attempt_id: "practice-attempt-7",
          workspace_id: "acct-11111111111111111111111111111111",
          topic: "Stack",
          mode: "practice",
          quiz_generation_mode: "topic_based",
          status: "created",
          generation_status: "llm",
          message: null,
          requested_count: 1,
          generated_count: 1,
          answered_count: 0,
          correct_count: 0,
          score_percent: null,
          created_at: "2026-12-16T01:00:00Z",
          submitted_at: null,
          idempotent_replay: false,
          questions: [
            {
              question_index: 0,
              topic: "Stack",
              question: "Stack hoạt động theo nguyên tắc nào?",
              options: ["LIFO", "FIFO", "Random", "Priority"],
              evidence: [],
              correct_index: 0,
              explanation: "Stack là cấu trúc LIFO (vào sau ra trước).",
              selected_index: null,
              is_correct: null,
              question_source: "ai_generated",
            },
          ],
        }),
      ),
    );

    renderQuiz();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Dùng không gian tài khoản/i })).toBeInTheDocument();
    });
    await user.click(screen.getByRole("button", { name: /Dùng không gian tài khoản/i }));
    await waitFor(() => {
      expect(screen.getByLabelText(/Luyện tập/i)).toBeInTheDocument();
    });
    await user.click(screen.getByLabelText(/Luyện tập/i));
    await user.type(screen.getByLabelText(/Chủ đề DSA/i), "Stack");
    await user.selectOptions(screen.getByLabelText(/Số câu hỏi/i), "1");
    await user.click(screen.getByRole("button", { name: /Tạo bài trắc nghiệm/i }));

    await waitFor(() => {
      expect(screen.getByText(/Stack hoạt động theo nguyên tắc nào/i)).toBeInTheDocument();
    });

    // Not revealed yet until user confirms
    expect(screen.queryByTestId("practice-immediate-feedback")).not.toBeInTheDocument();

    // Select option A ("LIFO") and click "Kiểm tra đáp án câu này"
    await user.click(screen.getAllByRole("radio")[0]);
    await user.click(screen.getByTestId("practice-check-button"));

    await waitFor(() => {
      expect(screen.getByTestId("practice-immediate-feedback")).toBeInTheDocument();
    });
    expect(screen.getByTestId("practice-immediate-feedback")).toHaveTextContent("Chính xác");
    expect(screen.getByTestId("practice-immediate-feedback")).toHaveTextContent("LIFO (vào sau ra trước)");
  });
});
