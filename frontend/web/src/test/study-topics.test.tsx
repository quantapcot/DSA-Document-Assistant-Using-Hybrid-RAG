import { QueryClient } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import { AppProviders } from "@/App";
import { server } from "@/mocks/server";
import { resetMockBackend } from "@/mocks/state";

function renderStudyTopics() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <MemoryRouter initialEntries={["/study-topics"]}>
      <AppProviders queryClient={queryClient} />
    </MemoryRouter>,
  );
}

describe("Study Topics & Legacy Roadmap", () => {
  beforeEach(() => {
    resetMockBackend({ seedFirstSession: false });
  });

  it("uses topic_filter (never obsolete topic), separates supported vs mentioned_only vs uncertain, and groups by category", async () => {
    const user = userEvent.setup();
    const sentPayloads: Array<Record<string, unknown>> = [];

    server.use(
      http.post(/\/api\/study-topics$/, async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>;
        sentPayloads.push(body);
        expect("topic" in body).toBe(false);
        return HttpResponse.json({
          workspace_id: "session-00000001a1b2c3d4e5f60718293a4b5c",
          corpus_id: "study-sessions",
          topic_filter: body.topic_filter ?? null,
          topics: [
            {
              canonical_id: "avl",
              name: "AVL",
              aliases: ["cây avl"],
              category: "Trees & Heaps",
              workspace_id: "session-00000001a1b2c3d4e5f60718293a4b5c",
              corpus_id: "study-sessions",
              document_id: "doc1",
              filename: "avl.pdf",
              sources: [
                { chunk_id: "c1", filename: "avl.pdf", page: 12, section: "4.2 AVL", snippet: "Cân bằng O(log n)." },
              ],
              evidence_status: "supported",
              extraction_method: "heading",
              fingerprint: "fp1",
            },
            {
              canonical_id: "red_black_tree",
              name: "red black tree",
              aliases: ["cây đỏ đen"],
              category: "Trees & Heaps",
              workspace_id: "session-00000001a1b2c3d4e5f60718293a4b5c",
              corpus_id: "study-sessions",
              document_id: "doc1",
              filename: "avl.pdf",
              sources: [
                { chunk_id: "c2", filename: "avl.pdf", page: 2, section: "Mục lục", snippet: "Red-Black Tree ... 20" },
              ],
              evidence_status: "mentioned_only",
              extraction_method: "toc",
              fingerprint: "fp1",
            },
            {
              canonical_id: "priority_queue",
              name: "Priority Queue",
              aliases: ["hàng đợi ưu tiên"],
              category: "Graphs",
              workspace_id: "session-00000001a1b2c3d4e5f60718293a4b5c",
              corpus_id: "study-sessions",
              document_id: "doc2",
              filename: "graph.docx",
              sources: [],
              evidence_status: "uncertain",
              extraction_method: "rule",
              fingerprint: "fp1",
            },
          ].filter((t) => (body.include_mentioned_only === false ? t.evidence_status !== "mentioned_only" : true))
            .filter((t) =>
              typeof body.topic_filter === "string" && body.topic_filter
                ? t.name.toLowerCase().includes(body.topic_filter.toLowerCase())
                : true,
            ),
          total: body.topic_filter ? 1 : body.include_mentioned_only === false ? 2 : 3,
          supported_count: 1,
          mentioned_only_count: body.topic_filter || body.include_mentioned_only === false ? 0 : 1,
          uncertain_count: body.topic_filter ? 0 : 1,
          warnings: [],
          extraction_version: "state3-v1",
          llm_calls: 0,
          cache_hit: false,
        });
      }),
    );

    renderStudyTopics();

    await waitFor(() => {
      expect(screen.getByTestId("topics-total-count")).toHaveTextContent("3");
    });

    expect(screen.getByTestId("topics-supported-count")).toHaveTextContent("1");
    expect(screen.getByTestId("topics-mentioned-count")).toHaveTextContent("1");
    expect(screen.getByTestId("topics-uncertain-count")).toHaveTextContent("1");
    expect(screen.getByRole("heading", { name: "Trees & Heaps" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Graphs" })).toBeInTheDocument();

    // Only supported concept gets "Tạo Quiz" action
    expect(screen.getAllByRole("button", { name: /Tạo Quiz/i })).toHaveLength(1);
    expect(screen.getByText(/chỉ mới xuất hiện trong mục lục hoặc được nhắc qua/i)).toBeInTheDocument();

    // Toggle include_mentioned_only off
    await user.click(screen.getByRole("checkbox"));
    await waitFor(() => {
      expect(screen.queryByText("red black tree")).not.toBeInTheDocument();
    });

    // Apply topic_filter
    const filterInput = screen.getByLabelText(/Lọc theo tên khái niệm/i);
    await user.type(filterInput, "AVL");
    await user.click(screen.getByRole("button", { name: /Áp dụng lọc/i }));
    await waitFor(() => {
      expect(sentPayloads.some((p) => p.topic_filter === "AVL")).toBe(true);
    });
  });

  it("supports quick actions to Quiz and AI Chat, plus Legacy Roadmap secondary tab", async () => {
    const user = userEvent.setup();
    renderStudyTopics();

    await waitFor(() => {
      expect(screen.getByText("AVL")).toBeInTheDocument();
    });

    // Quick action to Quiz from supported concept
    const treesSection = screen.getByRole("region", { name: "Nhóm Trees & Heaps" });
    const quizBtns = within(treesSection).getAllByRole("button", { name: /Tạo Quiz/i });
    await user.click(quizBtns[0]);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Luyện tập Trắc nghiệm DSA/i })).toBeInTheDocument();
    });
    expect((screen.getByLabelText(/Chủ đề DSA/i) as HTMLInputElement).value).toBeTruthy();

    // Navigate back to Study Topics and open Legacy Roadmap tab
    await user.click(screen.getByRole("link", { name: /Chủ đề học tập/i }));
    await user.click(screen.getByRole("tab", { name: /Lộ trình ôn tập \(Legacy Roadmap\)/i }));

    await user.type(screen.getByLabelText(/Chủ đề muốn lập lộ trình/i), "Tree");
    await user.click(screen.getByRole("button", { name: /Tạo lộ trình ôn tập/i }));

    await waitFor(() => {
      expect(screen.getByText(/Bước 1 — Binary Search Tree \(BST\)/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Bước 2 — Cây cân bằng AVL/i)).toBeInTheDocument();
    expect(screen.getByText(/Red-Black Tree \(chỉ nhắc trong mục lục\)/i)).toBeInTheDocument();
  });
});
