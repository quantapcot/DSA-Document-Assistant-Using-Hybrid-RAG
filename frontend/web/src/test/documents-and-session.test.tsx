import { StrictMode } from "react";
import { QueryClient } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import { AppProviders } from "@/App";
import { server } from "@/mocks/server";
import { createMockSession, resetMockBackend } from "@/mocks/state";

function renderApp(initialPath = "/") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AppProviders queryClient={queryClient} />
    </MemoryRouter>,
  );
}

describe("Overview, Documents & Session lifecycle", () => {
  beforeEach(() => {
    resetMockBackend({ seedFirstSession: false });
  });

  it("creates an anonymous session on startup and renders real Overview counts", async () => {
    renderApp("/");
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });
    expect(screen.getByText("01_Cay_Tim_Kiem_AVL_BST.pdf")).toBeInTheDocument();
    expect(screen.getByText("02_Do_Thi_BFS_DFS_Dijkstra.docx")).toBeInTheDocument();
  });

  it("fires only one POST /api/sessions under React StrictMode", async () => {
    let sessionCreateCalls = 0;
    server.use(
      http.post(/\/api\/sessions$/, () => {
        sessionCreateCalls += 1;
        return HttpResponse.json(createMockSession(), { status: 201 });
      }),
    );

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
    render(
      <StrictMode>
        <MemoryRouter initialEntries={["/"]}>
          <AppProviders queryClient={queryClient} />
        </MemoryRouter>
      </StrictMode>,
    );

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });
    expect(sessionCreateCalls).toBe(1);
  });

  it("uploads a valid PDF, deletes a document after confirmation, and isolates new sessions", async () => {
    const user = userEvent.setup({ applyAccept: false });
    renderApp("/documents");

    await waitFor(() => {
      expect(screen.getByText("01_Cay_Tim_Kiem_AVL_BST.pdf")).toBeInTheDocument();
    });

    const input = screen.getByTestId("document-file-input") as HTMLInputElement;
    const validFile = new File(["Quick Sort partition notes"], "03_Sorting_QuickSort.pdf", {
      type: "application/pdf",
    });
    const validImage = new File(["fake png content"], "04_AVL_Slide.png", {
      type: "image/png",
    });
    const invalidFile = new File(["plain text"], "bad.txt", { type: "text/plain" });

    await user.upload(input, [validFile, validImage, invalidFile]);
    expect(screen.getByText("03_Sorting_QuickSort.pdf")).toBeInTheDocument();
    expect(screen.getByText("04_AVL_Slide.png")).toBeInTheDocument();
    expect(screen.getByText("Chỉ hỗ trợ định dạng .pdf, .docx, .png, .jpg và .jpeg.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("4 tài liệu sẵn sàng");
    });

    // Delete newly uploaded document with confirmation dialog
    await user.click(screen.getByRole("button", { name: /Xóa tài liệu 03_Sorting_QuickSort\.pdf/i }));
    await user.click(screen.getByRole("button", { name: /Xác nhận xóa tài liệu/i }));

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("3 tài liệu sẵn sàng");
    });

    // Switch to a fresh session -> previous documents must not leak into new session
    await user.click(screen.getByRole("button", { name: /Tạo phiên học mới/i }));
    await user.click(screen.getByRole("button", { name: /Mở phiên mới/i }));

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("Chưa có tài liệu trong phiên");
    });
    expect(screen.queryByText("01_Cay_Tim_Kiem_AVL_BST.pdf")).not.toBeInTheDocument();
  });

  it("shows explicit HTTP 202 pending cleanup notice when backend defers deletion", async () => {
    const user = userEvent.setup();
    server.use(http.delete(/\/api\/sessions\/current$/, () => new HttpResponse(null, { status: 202 })));

    renderApp("/");
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    await user.click(screen.getByRole("button", { name: /Xóa phiên hiện tại/i }));
    await user.click(screen.getByRole("button", { name: /Xác nhận xóa phiên/i }));

    await waitFor(() => {
      expect(
        screen.getAllByText(/Đã thu hồi phiên học hiện tại \(HTTP 202\)\. Máy chủ đang tiếp tục dọn dẹp/i).length,
      ).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByRole("button", { name: /Bắt đầu phiên học mới/i })).toBeInTheDocument();
  });

  it("automatically recovers on HTTP 401 expired session and clears stale data", async () => {
    const user = userEvent.setup();
    renderApp("/chat");

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("2 tài liệu sẵn sàng");
    });

    // Send one normal turn first
    await user.click(screen.getByRole("button", { name: /Cây AVL là gì/i }));
    await waitFor(() => {
      expect(screen.getByText(/Tổng hợp LLM có trích dẫn/i)).toBeInTheDocument();
    });

    // Trigger 401 expired session via mock trigger -> auto-rotates to clean empty session
    const input = screen.getByLabelText("Nhập câu hỏi DSA của bạn");
    await user.type(input, "simulate_expired 401");
    await user.click(screen.getByRole("button", { name: /Gửi câu hỏi/i }));

    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("Chưa có tài liệu trong phiên");
    });
    expect(screen.getByText(/Phiên học trước đã hết hạn/i)).toBeInTheDocument();
    expect(screen.getByText(/Bắt đầu phiên hỏi đáp tài liệu DSA/i)).toBeInTheDocument();
  });

  it("displays ocr_audit warnings on partial OCR upload and persists them across reload", async () => {
    const user = userEvent.setup({ applyAccept: false });
    const partialWarning =
      "Đã bỏ qua OCR cho 2 trang do vượt giới hạn tối đa 1 trang OCR/tài liệu.";
    let uploaded = false;

    server.use(
      http.post(/\/api\/upload$/, () => {
        uploaded = true;
        return HttpResponse.json({
          status: "success",
          document_id: "doc_partial_scan",
          filename: "partial_scan.pdf",
          workspace_id: "ws_mock",
          corpus_id: "session-uploads",
          indexed_chunks: 2,
          action: "created",
          ocr_audit: {
            ocr_enabled: true,
            ocr_used: true,
            ocr_partial: true,
            ocr_pages_processed: 1,
            ocr_pages_skipped_limit: 2,
            warnings: [partialWarning],
          },
        });
      }),
      http.get(/\/api\/documents$/, () => {
        const docs = uploaded
          ? [
              {
                document_id: "doc_partial_scan",
                filename: "partial_scan.pdf",
                file_type: "pdf",
                chunk_count: 2,
                pages: [1],
                extraction_source: "ocr",
                ocr_used: true,
                ocr_low_confidence: false,
                ocr_partial: true,
                ocr_warnings: [partialWarning],
              },
            ]
          : [];
        return HttpResponse.json({
          workspace_id: "ws_mock",
          corpus_id: "session-uploads",
          total: docs.length,
          documents: docs,
        });
      }),
    );

    const firstRender = renderApp("/documents");
    await waitFor(() => {
      expect(screen.getByTestId("document-availability-badge")).toHaveTextContent("Chưa có tài liệu trong phiên");
    });

    const input = screen.getByTestId("document-file-input") as HTMLInputElement;
    const scanFile = new File(["%PDF-1.4 fake scan"], "partial_scan.pdf", {
      type: "application/pdf",
    });
    await user.upload(input, scanFile);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    await waitFor(() => {
      expect(screen.getByTestId("upload-ocr-warnings-0")).toHaveTextContent(partialWarning);
    });
    expect(screen.getByTestId("document-ocr-warnings-doc_partial_scan")).toHaveTextContent(partialWarning);
    expect(screen.getAllByText(/OCR một phần/i).length).toBeGreaterThanOrEqual(2);

    // Giả lập reload trang -> cảnh báo OCR một phần trên thẻ tài liệu vẫn hiển thị từ GET /api/documents
    firstRender.unmount();
    renderApp("/documents");

    await waitFor(() => {
      expect(screen.getByTestId("document-ocr-warnings-doc_partial_scan")).toHaveTextContent(partialWarning);
    });
    expect(screen.getByText("OCR một phần")).toBeInTheDocument();
  });
});
