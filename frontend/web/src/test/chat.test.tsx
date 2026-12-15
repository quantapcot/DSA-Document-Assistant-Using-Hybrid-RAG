import { QueryClient } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppProviders } from "@/App";
import { MarkdownContent } from "@/components/shared/MarkdownContent";
import { server } from "@/mocks/server";
import { resetMockBackend } from "@/mocks/state";

function renderChat() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <MemoryRouter initialEntries={["/chat"]}>
      <AppProviders queryClient={queryClient} />
    </MemoryRouter>,
  );
}

describe("Conversational AI Chat & Safe Rendering", () => {
  beforeEach(() => {
    resetMockBackend({ seedFirstSession: false });
  });

  it("renders markdown, code blocks, KaTeX math, and neutralizes embedded scripts/HTML", () => {
    const malicious = [
      "### Giải thuật Quick Sort",
      "Độ phức tạp trung bình $O(n \\log n)$.",
      "<script>window.__xssExecuted = true;</script>",
      '<img src="x" onerror="window.__xssExecuted = true" />',
      "[Nguy hiểm](javascript:alert(1))",
      "```cpp\nint x = 1;\n```",
    ].join("\n\n");

    const { container } = render(<MarkdownContent content={malicious} />);
    expect(screen.getByText("Giải thuật Quick Sort")).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    const link = screen.queryByRole("link", { name: "Nguy hiểm" });
    if (link) {
      expect(link.getAttribute("href") || "").not.toMatch(/^javascript:/i);
    }
    expect(container.querySelector(".katex")).not.toBeNull();
    expect(container.querySelector("pre")).not.toBeNull();
  });

  it("handles multi-turn chat, sanitizes history (<=6 turns, <=500 chars, excludes errors), and renders citations", async () => {
    const user = userEvent.setup();
    const capturedHistories: unknown[] = [];

    server.use(
      http.post(/\/api\/chat$/, async ({ request }) => {
        const body = (await request.json()) as { query: string; history?: unknown[] };
        capturedHistories.push(body.history ?? []);
        return HttpResponse.json(
          {
            query: body.query,
            answer: `Trả lời cho: ${body.query} [1]`,
            citations: [
              {
                filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
                page: 12,
                section: "4.2 Cây AVL",
                snippet: "Hệ số cân bằng nằm trong {-1, 0, 1}.",
                label: 1,
              },
            ],
            confidence_score: 0.91,
            is_safe: true,
            generation_mode: "llm",
            generation_error: null,
          },
          { headers: { "X-Process-Time-MS": "123.45" } },
        );
      }),
    );

    renderChat();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    const input = screen.getByLabelText("Nhập câu hỏi DSA của bạn");

    // Turn 1 via suggested question
    await user.click(screen.getByRole("button", { name: /Cây AVL là gì/i }));
    await waitFor(() => {
      expect(screen.getByText(/Trả lời cho: Cây AVL là gì/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/không phải xác suất đúng/i)).toBeInTheDocument();

    // Open citations accordion
    await user.click(screen.getByRole("button", { name: /Nguồn minh chứng \(1\)/i }));
    expect(screen.getByText(/Trang 12/)).toBeInTheDocument();
    expect(screen.getByText(/4\.2 Cây AVL/)).toBeInTheDocument();

    // Copy answer
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });
    await user.click(screen.getByRole("button", { name: /Sao chép câu trả lời/i }));
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("Trả lời cho: Cây AVL là gì"));

    // Turn 2 sends prior history
    await user.type(input, "Độ phức tạp của nó là bao nhiêu?");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
    await waitFor(() => {
      expect(screen.getByText(/Trả lời cho: Độ phức tạp của nó/i)).toBeInTheDocument();
    });
    expect(capturedHistories[0]).toEqual([]);
    expect(capturedHistories[1]).toHaveLength(2);

    // Clear conversation
    await user.click(screen.getByRole("button", { name: /Xóa hội thoại/i }));
    expect(screen.getByText(/Bắt đầu phiên hỏi đáp tài liệu DSA/i)).toBeInTheDocument();
  });

  it("caps outgoing history to 6 turns of <=500 chars and skips failed messages", async () => {
    const user = userEvent.setup();
    let lastHistory: Array<{ role: string; content: string }> = [];
    let callNum = 0;

    server.use(
      http.post(/\/api\/chat$/, async ({ request }) => {
        callNum += 1;
        const body = (await request.json()) as { query: string; history?: Array<{ role: string; content: string }> };
        lastHistory = body.history ?? [];
        if (callNum === 2) {
          return HttpResponse.json({ detail: "Temporary error" }, { status: 503 });
        }
        return HttpResponse.json({
          query: body.query,
          answer: `Phản hồi ${callNum}: ` + "z".repeat(650),
          citations: [],
          confidence_score: 0.9,
          is_safe: true,
          generation_mode: "llm",
          generation_error: null,
        });
      }),
    );

    renderChat();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    const input = screen.getByLabelText("Nhập câu hỏi DSA của bạn");
    for (let i = 1; i <= 5; i += 1) {
      await user.type(input, `Turn ${i}`);
      await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
      await waitFor(() => {
        expect(screen.getByText(i === 2 ? /Temporary error/i : new RegExp(`Phản hồi ${i}:`))).toBeInTheDocument();
      });
    }

    // Turn 5 sent after 4 prior turns (turn 2 errored, so valid prior turns = 1, 3, 4 = 3*2 + turn 2 user = 7 valid items -> capped to 6)
    expect(lastHistory).toHaveLength(6);
    expect(lastHistory.every((h) => h.content.length <= 500)).toBe(true);
    expect(lastHistory.every((h) => !h.content.includes("Temporary error"))).toBe(true);
  });

  it("distinguishes extractive, abstained, unavailable, and unexpected generation modes", async () => {
    const user = userEvent.setup();
    renderChat();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    const input = screen.getByLabelText("Nhập câu hỏi DSA của bạn");

    // 1. Extractive fallback
    await user.type(input, "Cho xem extractive fallback");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
    await waitFor(() => {
      expect(screen.getByText(/Chế độ trích xuất trực tiếp \(Extractive Fallback\)/i)).toBeInTheDocument();
    });

    // 2. Abstained (no confidence score displayed)
    await user.type(input, "Giải thích blockchain quantum");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
    await waitFor(() => {
      expect(screen.getByText(/Hệ thống từ chối trả lời \(Abstained\)/i)).toBeInTheDocument();
    });

    // 3. Unexpected mode
    server.use(
      http.post(/\/api\/chat$/, () =>
        HttpResponse.json({
          query: "test",
          answer: "Phản hồi chế độ lạ.",
          citations: [],
          confidence_score: 0.5,
          is_safe: true,
          generation_mode: "experimental_v9",
          generation_error: null,
        }),
      ),
    );
    await user.type(input, "Thử mode lạ");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
    await waitFor(() => {
      expect(screen.getByText("experimental_v9")).toBeInTheDocument();
    });
  });

  it("allows cancelling frontend waiting state without claiming backend cancellation and rejects >2000 chars", async () => {
    const user = userEvent.setup();
    server.use(
      http.post(/\/api\/chat$/, async () => {
        await delay(5000);
        return HttpResponse.json({
          query: "slow",
          answer: "Late response",
          citations: [],
          confidence_score: 0.9,
          is_safe: true,
          generation_mode: "llm",
          generation_error: null,
        });
      }),
    );

    renderChat();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    const input = screen.getByLabelText("Nhập câu hỏi DSA của bạn");

    // Reject >2000 characters
    await user.click(input);
    // Paste/change directly for fast test
    await user.paste("x".repeat(2005));
    expect(screen.getByRole("button", { name: /Gửi câu hỏi/i })).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("Câu hỏi tối đa 2000 ký tự");

    await user.clear(input);
    await user.type(input, "Câu hỏi chậm");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Dừng chờ phản hồi/i })).toBeInTheDocument();
    });
    await user.click(screen.getByRole("button", { name: /Dừng chờ phản hồi/i }));

    await waitFor(() => {
      expect(screen.getByText(/tác vụ phía máy chủ có thể vẫn tiếp tục xử lý/i)).toBeInTheDocument();
    });
  });

  it("prevents late chat response from updating UI after switching sessions", async () => {
    const user = userEvent.setup();
    let resolveDelayed!: (res: Response) => void;
    server.use(
      http.post(/\/api\/chat$/, () => {
        return new Promise<Response>((resolve) => {
          resolveDelayed = resolve;
        });
      }),
    );

    renderChat();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    const input = screen.getByLabelText("Nhập câu hỏi DSA của bạn");
    await user.type(input, "Câu hỏi phiên cũ");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));

    // Switch session while request is in flight
    await user.click(screen.getByRole("button", { name: /Tạo phiên học mới/i }));
    await user.click(screen.getByRole("button", { name: /Mở phiên mới/i }));

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("Chưa có tài liệu trong phiên");
    });

    // Resolve delayed response from old session
    resolveDelayed(
      HttpResponse.json({
        query: "Câu hỏi phiên cũ",
        answer: "DỮ LIỆU RÒ RỈ TỪ PHIÊN CŨ",
        citations: [],
        confidence_score: 0.9,
        is_safe: true,
        generation_mode: "llm",
        generation_error: null,
      }),
    );

    await waitFor(() => {
      expect(screen.queryByText("DỮ LIỆU RÒ RỈ TỪ PHIÊN CŨ")).not.toBeInTheDocument();
    });
    expect(screen.getByText(/Bắt đầu phiên hỏi đáp tài liệu DSA/i)).toBeInTheDocument();
  });

  it("sends stable conversation_id, resets it on clear, and renders conversational/clarification/reuse states", async () => {
    const user = userEvent.setup();
    const capturedConvIds: Array<string | undefined> = [];
    let callCount = 0;

    server.use(
      http.post(/\/api\/chat$/, async ({ request }) => {
        callCount += 1;
        const body = (await request.json()) as { query: string; conversation_id?: string };
        capturedConvIds.push(body.conversation_id);
        if (callCount === 1) {
          return HttpResponse.json({
            query: body.query,
            answer: "Xin chào! Bạn muốn hỏi về nội dung DSA nào?",
            citations: [],
            confidence_score: 1.0,
            is_safe: true,
            generation_mode: "conversational",
            generation_error: null,
            query_type: "greeting",
            retrieval_action: "none",
            evidence_reused: false,
          });
        }
        if (callCount === 2) {
          return HttpResponse.json({
            query: body.query,
            answer: "Vui lòng nêu rõ tên thuật toán bạn đang nhắc tới.",
            citations: [],
            confidence_score: 0.0,
            is_safe: true,
            generation_mode: "clarification",
            generation_error: null,
            query_type: "clarification",
            retrieval_action: "none",
            evidence_reused: false,
          });
        }
        return HttpResponse.json({
          query: body.query,
          answer: "Giải thích đơn giản hơn về cây AVL [1].",
          citations: [
            {
              filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
              page: 12,
              section: "4.2 Cây AVL",
              snippet: "Hệ số cân bằng thuộc {-1, 0, 1}.",
              label: 1,
            },
          ],
          confidence_score: 0.94,
          is_safe: true,
          generation_mode: "llm",
          generation_error: null,
          query_type: "explanation_refinement",
          retrieval_action: "reuse",
          evidence_reused: true,
        });
      }),
    );

    renderChat();
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    const input = screen.getByLabelText("Nhập câu hỏi DSA của bạn");

    // Turn 1: greeting
    await user.type(input, "Xin chào!");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
    await waitFor(() => {
      expect(screen.getByText("Trao đổi hội thoại")).toBeInTheDocument();
    });

    // Turn 2: clarification (same conversation_id)
    await user.type(input, "Nó có độ phức tạp bao nhiêu?");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
    await waitFor(() => {
      expect(screen.getByText(/Cần làm rõ câu hỏi:/i)).toBeInTheDocument();
    });
    expect(capturedConvIds[0]).toBeTruthy();
    expect(capturedConvIds[1]).toBe(capturedConvIds[0]);

    // Clear conversation -> generates a NEW conversation_id for the next turn
    await user.click(screen.getByRole("button", { name: /Xóa hội thoại/i }));
    await user.type(input, "Giải thích đơn giản hơn đi.");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));
    await waitFor(() => {
      expect(screen.getByText("Tái sử dụng bằng chứng")).toBeInTheDocument();
    });
    expect(capturedConvIds[2]).toBeTruthy();
    expect(capturedConvIds[2]).not.toBe(capturedConvIds[0]);
  });
});
