import { expect, test } from "@playwright/test";

test.describe("DSA Study Workspace — Mock Mode Browser E2E", () => {
  test("startup, responsive layout, navigation, and theme toggle", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/");

    await expect(page.getByTestId("backend-status-badge")).toContainText("Chế độ thử nghiệm");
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
    await page.getByRole("button", { name: "Tải lên" }).click();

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
    await page.getByRole("tab", { name: "Lộ trình ôn tập" }).click();
    await page.getByLabel(/Chủ đề muốn lập lộ trình/i).fill("Tree");
    await page.getByRole("button", { name: "Tạo lộ trình ôn tập" }).click();
    await expect(page.getByText(/Bước 1 — Binary Search Tree \(BST\)/i)).toBeVisible();

    // Back to Study Topics and launch Quiz on supported Dijkstra (returns partial 3/5)
    await page.getByRole("tab", { name: "Chủ đề học tập" }).click();
    await page.getByLabel(/Lọc theo tên khái niệm/i).fill("Dijkstra");
    await page.getByRole("button", { name: "Lọc" }).click();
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

  test("Coding Practice bank & problem detail responsive layout without horizontal overflow", async ({ page }) => {
    const draft = "// workspace e2e draft";
    const outboundDrafts: string[] = [];
    const cdnRequests: string[] = [];
    page.on("request", (request) => {
      if (request.postData()?.includes(draft)) outboundDrafts.push(new URL(request.url()).pathname);
      if (/cdn\.jsdelivr\.net|unpkg\.com/.test(request.url())) cdnRequests.push(new URL(request.url()).hostname);
    });
    const account = {
      id: "11c23af9-00d1-4b95-8b61-a66128754ced",
      email: "student@example.com",
      role: "user",
      status: "active",
      verified_at: "2026-12-08T03:00:00Z",
      created_at: "2026-12-08T02:55:00Z",
      updated_at: "2026-12-08T03:00:00Z",
    };

    await page.context().route(/\/api\/auth\/refresh$/, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          access_token: "e2e.access.jwt",
          token_type: "Bearer",
          expires_in: 900,
          user: account,
        }),
      });
    });

    await page.context().route(/\/api\/practice\/topics$/, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          { slug: "array", label: "Array", problem_count: 2 },
          { slug: "hash-table", label: "Hash Table", problem_count: 1 },
        ]),
      });
    });

    await page.context().route(/\/api\/practice\/problems(\?.*)?$/, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [
            {
              id: "00000000-0000-4000-8000-000000000001",
              slug: "two-sum",
              title: "Two Sum",
              difficulty: "easy",
              topics: [
                { slug: "array", label: "Array" },
                { slug: "hash-table", label: "Hash Table" },
              ],
            },
          ],
          total: 1,
          page: 1,
          page_size: 20,
        }),
      });
    });

    await page.context().route(/\/api\/practice\/problems\/two-sum$/, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "00000000-0000-4000-8000-000000000001",
          version_id: "10000000-0000-4000-8000-000000000001",
          version: 1,
          slug: "two-sum",
          title: "Two Sum",
          difficulty: "easy",
          topics: [
            { slug: "array", label: "Array" },
            { slug: "hash-table", label: "Hash Table" },
          ],
          description_md: "Tìm hai chỉ số $i < j$ sao cho $a[i] + a[j] = target$.",
          input_md: "Dòng đầu gồm $n$ và $target$.",
          output_md: "In hai chỉ số $i$ và $j$.",
          constraints_md: "- $2 \\le n \\le 100\\,000$.",
          cpu_limit_ms: 2000,
          memory_limit_kib: 262144,
          languages: [
            {
              language: "cpp17",
              source_code:
                "std::pair<int, int> solve_with_very_long_signature_for_horizontal_overflow_safety_check(const std::vector<long long>& values, long long target) { return {-1, -1}; }\n",
            },
            {
              language: "python3",
              source_code: "def solve(values, target):\n    return (-1, -1)\n",
            },
            { language: "cpp20", source_code: "// C++20 starter\n" },
            { language: "cpp23", source_code: "// C++23 starter\n" },
          ],
          examples: [
            {
              position: 1,
              stdin: "4 5\n4 8 -1 6\n",
              expected_stdout: "2 3\n",
              explanation_md: "Tổng của `-1` và `6` là `5`.",
            },
          ],
        }),
      });
    });

    let executionReady = false;
    const executionId = "98969aa4-c60d-47cb-bb06-bd70dd0912af";
    await page.context().route(/\/api\/practice\/execution-capabilities$/, (route) =>
      route.fulfill({ json: { ready: executionReady, languages: ["cpp17", "python3"] } }));
    let sent: Record<string, string> | undefined;
    await page.context().route(/\/api\/practice\/run$/, (route) => {
      sent = route.request().postDataJSON() as Record<string, string>;
      expect(route.request().headers()["idempotency-key"]).toMatch(/^[\da-f-]{36}$/);
      return route.fulfill({ status: 202, json: { id: executionId, status: "queued" } });
    });
    await page.context().route(/\/api\/practice\/executions\//, (route) => route.fulfill({ json: {
      id: executionId, problemId: sent?.problemId, problemVersionId: sent?.problemVersionId,
      language: sent?.language, kind: "run", acceptedAt: "2026-12-13T12:00:00Z",
      status: "completed", verdict: "accepted", runtimeMs: 12, memoryKiB: 1024,
      publicTestcases: [{ position: 1, verdict: "accepted", stdout: "synthetic result",
        runtimeMs: 12, memoryKiB: 1024 }],
    } }));

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Tổng quan phiên học" })).toBeVisible();
    const menuBtn = page.getByRole("button", { name: "Mở menu điều hướng" });
    if (await menuBtn.isVisible()) {
      await menuBtn.click();
    }
    await page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("link", { name: "Luyện Code" }).click();
    await expect(page).toHaveURL(/\/practice$/);
    await expect(page.getByRole("heading", { name: "Luyện Code DSA" })).toBeVisible();
    await expect(page.getByText("Two Sum")).toBeVisible();

    const bankOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(bankOverflow).toBe(false);

    await page.getByRole("link", { name: "Two Sum" }).click();
    await expect(page).toHaveURL(/\/practice\/two-sum$/);
    await expect(page.getByRole("heading", { name: "Two Sum" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "C++17" })).toHaveAttribute("aria-selected", "true");

    const detailOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(detailOverflow).toBe(false);

    const workspace = page.getByRole("region", { name: "Không gian soạn mã" });
    const lines = workspace.locator(".view-lines");
    const editor = workspace.getByRole("textbox", { name: "Mã nguồn bài tập" });
    await expect(lines).toContainText("solve_with_very_long_signature");
    await expect(lines.locator("[class^=mtk]").first()).toBeVisible();
    await expect(workspace.getByRole("tab")).toHaveCount(2);
    await expect(workspace.getByRole("tab", { name: "C++20" })).toHaveCount(0);
    await expect(workspace.getByRole("tab", { name: "C++23" })).toHaveCount(0);
    await workspace.getByRole("tab", { name: "Python 3", exact: true }).click();
    await expect(lines).toContainText("def solve");
    await editor.focus();
    await page.keyboard.press("Control+Home");
    await page.keyboard.insertText(draft + "\n");
    await expect(lines).toContainText(draft);
    await expect(workspace.getByRole("status")).toContainText("Đã lưu nháp");
    await workspace.getByRole("tab", { name: "C++17" }).click();
    await expect(lines).toContainText("solve_with_very_long_signature");
    await expect(lines).not.toContainText(draft);
    await workspace.getByRole("tab", { name: "Python 3" }).click();
    await expect(lines).toContainText(draft);

    await workspace.getByLabel("Cỡ chữ").selectOption("18");
    await expect.poll(() => lines.evaluate((element) => getComputedStyle(element).fontSize)).toBe("18px");
    if (await menuBtn.isVisible()) await menuBtn.click();
    await page.getByRole("button", { name: "Chuyển sang giao diện tối" }).click();
    const closeMenu = page.getByRole("button", { name: "Đóng menu điều hướng" });
    if (await closeMenu.isVisible()) await closeMenu.click();
    await expect(workspace.locator(".monaco-editor")).toHaveClass(/\bvs-dark\b/);
    await workspace.getByRole("button", { name: "Phóng to trình soạn thảo" }).click();
    await expect(workspace).toHaveAttribute("data-maximized", "true");
    await expect(lines).toContainText(draft);
    await page.keyboard.press("Escape");
    await expect(workspace).toHaveAttribute("data-maximized", "false");
    if (page.viewportSize()!.width >= 1024) {
      const statement = page.getByTestId("workspace-statement-pane");
      const oldWidth = (await statement.boundingBox())!.width;
      await page.getByRole("separator", { name: "Điều chỉnh độ rộng đề bài và trình soạn thảo" }).press("ArrowRight");
      await expect.poll(async () => (await statement.boundingBox())!.width).toBeGreaterThan(oldWidth);
    }
    await page.reload();
    await expect(lines).toContainText("solve_with_very_long_signature");
    await workspace.getByRole("tab", { name: "Python 3" }).click();
    await expect(workspace.getByRole("tab", { name: "Python 3" })).toHaveAttribute("aria-selected", "true");
    await expect(lines).toContainText(draft);
    await workspace.getByRole("button", { name: "Khôi phục mã", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Khôi phục mã" }).click();
    await expect(lines).toContainText("def solve");
    await expect(lines).not.toContainText(draft);
    await expect(workspace.getByRole("button", { name: "Run", exact: true })).toBeDisabled();
    await expect(workspace.getByRole("button", { name: "Submit", exact: true })).toBeDisabled();
    expect(outboundDrafts).toEqual([]);
    executionReady = true;
    await page.reload();
    await expect(lines).toContainText("solve_with_very_long_signature");
    await workspace.getByRole("tab", { name: "Python 3" }).click();
    await expect(lines).toContainText("def solve");
    await editor.focus();
    await page.keyboard.press("Control+Home");
    await page.keyboard.insertText(draft + "\n");
    await workspace.getByRole("button", { name: "Run", exact: true }).click();
    await expect(page.getByText("synthetic result")).toBeVisible();
    expect(sent?.language).toBe("python3");
    expect(sent?.sourceCode).toContain(draft);
    expect(outboundDrafts).toEqual(["/api/practice/run"]);
    expect(cdnRequests).toEqual([]);
  });
});
