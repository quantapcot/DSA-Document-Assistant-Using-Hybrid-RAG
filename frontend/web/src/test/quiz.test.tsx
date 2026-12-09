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
});
