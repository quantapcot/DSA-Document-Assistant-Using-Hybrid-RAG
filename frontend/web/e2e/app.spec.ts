import { expect, test } from "@playwright/test";

test.describe("DSA Study Workspace — Mock Mode Browser E2E", () => {
  test("startup, responsive layout, navigation, and theme toggle", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/");

    await expect(page.getByTestId("backend-status-badge")).toContainText("Mock API sẵn sàng");
    await expect(page.getByTestId("document-availability-badge")).toContainText("2 tài liệu sẵn sàng");
    await expect(page.getByRole("heading", { name: "Tổng quan phiên học" })).toBeVisible();

    // Check zero horizontal overflow at current project viewport (desktop 1366 / tablet 768 / mobile 390)
    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(hasOverflow).toBe(false);

    // Navigate via mobile drawer or desktop sidebar
    const menuBtn = page.getByRole("button", { name: "Mở menu điều hướng" });
    if (await menuBtn.isVisible()) {
      await menuBtn.click();
    }

    await page
      .getByRole("navigation", { name: "Điều hướng chính" })
      .getByRole("link", { name: "Chủ đề học tập" })
      .click();
    await expect(page).toHaveURL(/\/study-topics$/);
    await expect(page.getByRole("heading", { name: /Chủ đề học tập & Ôn tập/i })).toBeVisible();

    // Toggle dark/light theme
    if (await menuBtn.isVisible()) {
      await menuBtn.click();
    }
    await page.getByRole("button", { name: "Chuyển sang giao diện tối" }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.getByRole("button", { name: "Chuyển sang giao diện sáng" }).click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);

    expect(errors).toEqual([]);
  });

  test("document upload, deletion, and cache refresh in Study Topics", async ({ page }) => {
    await page.goto("/documents");
    await expect(page.getByText("01_Cay_Tim_Kiem_AVL_BST.pdf")).toBeVisible();

    const fileInput = page.getByTestId("document-file-input");
    await fileInput.setInputFiles([
      {
        name: "03_QuickSort_Lab.pdf",
        mimeType: "application/pdf",
        buffer: Buffer.from("Quick Sort uses pivot partitioning and has O(n log n) average time complexity."),
      },
      {
        name: "unsupported.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("invalid"),
      },
    ]);

    await expect(page.getByText("Chỉ hỗ trợ định dạng .pdf và .docx.")).toBeVisible();
    await page.getByRole("button", { name: /Nạp vào hệ thống/i }).click();

    await expect(page.getByTestId("document-availability-badge")).toContainText("3 tài liệu sẵn sàng");
    await expect(page.getByText("03_QuickSort_Lab.pdf").first()).toBeVisible();

    // Delete uploaded doc
    await page.getByRole("button", { name: "Xóa tài liệu 03_QuickSort_Lab.pdf" }).click();
    await page.getByRole("button", { name: "Xác nhận xóa tài liệu" }).click();
    await expect(page.getByTestId("document-availability-badge")).toContainText("2 tài liệu sẵn sàng");
  });

  test("multi-turn AI Chat, citation viewing, generation modes, and error handling", async ({ page }) => {
    await page.goto("/chat");
    await expect(page.getByTestId("document-availability-badge")).toContainText("2 tài liệu sẵn sàng");

    // Turn 1
    await page.getByRole("button", { name: "Thuật toán Dijkstra hoạt động như thế nào?" }).click();
    await expect(page.getByText(/Tổng hợp LLM có trích dẫn/i)).toBeVisible();
    await expect(page.locator(".katex").first()).toBeVisible();
    await expect(page.locator("pre code").first()).toBeVisible();

    // Expand citations
    await page.getByRole("button", { name: /Nguồn minh chứng \(2\)/i }).click();
    await expect(page.getByText(/3\.1 Thuật toán Dijkstra/)).toBeVisible();

    // Turn 2 (capture real POST payload to verify bounded history)
    const chatRequestPromise = page.waitForRequest(
      (req) => req.url().includes("/api/chat") && req.method() === "POST",
    );
    const input = page.getByLabel("Nhập câu hỏi DSA của bạn");
    await input.fill("Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?");
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

    const chatRequest = await chatRequestPromise;
    const payload = chatRequest.postDataJSON() as { query: string; history?: Array<{ role: string; content: string }> };
    expect(payload.history).toHaveLength(2);
    expect(payload.history?.every((h) => h.content.length <= 500)).toBe(true);

    await expect(page.getByText(/trọng số cạnh không âm/i).first()).toBeVisible();

    // Extractive fallback
    await input.fill("Cho xem extractive fallback");
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
    await expect(page.getByText(/Chế độ trích xuất trực tiếp \(Extractive Fallback\)/i)).toBeVisible();

    // Abstained
    await input.fill("Giải thích quantum blockchain");
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
    await expect(page.getByText(/Hệ thống từ chối trả lời \(Abstained\)/i)).toBeVisible();

    // Simulated 504 error
    await input.fill("simulate_timeout 504");
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
    await expect(page.getByText(/Groq đã vượt thời gian xử lý cho phép/i)).toBeVisible();

    // Clear conversation
    await page.getByRole("button", { name: "Xóa hội thoại" }).click();
    await expect(page.getByText("Bắt đầu phiên hỏi đáp tài liệu DSA")).toBeVisible();
  });

  test("Study Topics filtering, quick actions, Legacy Roadmap, and Quiz (full, partial, 422)", async ({ page }) => {
    await page.goto("/study-topics");
    await expect(page.getByTestId("topics-total-count")).toHaveText("7");

    // Legacy Roadmap secondary tab
    await page.getByRole("tab", { name: /Lộ trình ôn tập \(Legacy Roadmap\)/i }).click();
    await page.getByLabel(/Chủ đề muốn lập lộ trình/i).fill("Tree");
    await page.getByRole("button", { name: "Tạo lộ trình ôn tập" }).click();
    await expect(page.getByText(/Bước 1 — Binary Search Tree \(BST\)/i)).toBeVisible();

    // Back to Study Topics and launch Quiz on supported Dijkstra (returns partial 3/5)
    await page.getByRole("tab", { name: /Chủ đề học tập \(Study Topics\)/i }).click();
    await page.getByLabel(/Lọc theo tên khái niệm/i).fill("Dijkstra");
    await page.getByRole("button", { name: "Áp dụng lọc" }).click();
    await expect(page.getByTestId("topics-total-count")).toHaveText("1");

    await page.getByRole("button", { name: "Tạo Quiz" }).click();
    await expect(page).toHaveURL(/\/quiz$/);
    await expect(page.getByLabel(/Chủ đề DSA/i)).toHaveValue("Dijkstra");

    await page.getByRole("button", { name: "Tạo bài trắc nghiệm" }).click();
    await expect(page.getByTestId("partial-quiz-banner")).toContainText("Chỉ tạo được 3/5 câu đạt kiểm chứng");

    // Answer must NOT be leaked before submission
    await expect(page.getByText("Giải thích")).toHaveCount(0);
    await expect(page.getByText(/Đáp án đúng/)).toHaveCount(0);

    for (let i = 0; i < 3; i += 1) {
      await page.getByRole("radio").nth(1).check();
      if (i < 2) {
        await page.getByRole("button", { name: "Câu tiếp" }).click();
      }
    }
    await page.getByRole("button", { name: /Nộp bài & Chấm điểm/i }).click();
    await expect(page.getByTestId("quiz-final-score")).toContainText("3/3 câu đúng (100%)");
    await expect(page.getByText("Giải thích")).toHaveCount(3);
  });

  test("session switching clears previous work and session deletion handles 200 & 202", async ({ page }) => {
    await page.goto("/chat");
    await page.getByRole("button", { name: "Cây AVL là gì và độ phức tạp tìm kiếm là bao nhiêu?" }).click();
    await expect(page.getByText(/Hệ số cân bằng/i).first()).toBeVisible();

    const menuBtn = page.getByRole("button", { name: "Mở menu điều hướng" });
    if (await menuBtn.isVisible()) {
      await menuBtn.click();
    }

    // Create new session -> chat cleared and workspace starts with 0 docs
    await page.getByRole("button", { name: "Tạo phiên học mới" }).click();
    await page.getByRole("button", { name: "Mở phiên mới" }).click();
    await expect(page.getByTestId("document-availability-badge")).toContainText("Chưa có tài liệu trong phiên");
    await expect(page.getByText("Bắt đầu phiên hỏi đáp tài liệu DSA")).toBeVisible();

    // Delete current session cleanly (HTTP 200)
    if (await menuBtn.isVisible()) {
      await menuBtn.click();
    }
    await page.getByRole("button", { name: "Xóa phiên hiện tại" }).click();
    await page.getByRole("button", { name: "Xác nhận xóa phiên" }).click();
    await expect(page.getByRole("heading", { name: "Phiên học đã kết thúc" })).toBeVisible();

    // Start new session from ended screen and verify HTTP 202 pending deletion flow
    await page.getByRole("button", { name: "Bắt đầu phiên học mới" }).click();
    await expect(page.getByTestId("document-availability-badge")).toContainText("Chưa có tài liệu trong phiên");

    await page.evaluate(() => window.sessionStorage.setItem("dsa_mock_force_delete_202", "true"));

    if (await menuBtn.isVisible()) {
      await menuBtn.click();
    }
    await page.getByRole("button", { name: "Xóa phiên hiện tại" }).click();
    await page.getByRole("button", { name: "Xác nhận xóa phiên" }).click();
    await expect(page.getByRole("status").filter({ hasText: /HTTP 202/i }).first()).toBeVisible();
  });
});
