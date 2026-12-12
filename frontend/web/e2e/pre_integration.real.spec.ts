import { expect, test } from "@playwright/test";

const BACKEND_URL = process.env.E2E_BACKEND_URL ?? "http://127.0.0.1:18100";

test.describe("Independent Pre-Integration Real Full-Stack E2E (Real PG16 + Real Qdrant + Mocked LLM)", () => {
  test("verifies health, guest session, account login/logout persistence, exam quiz, persistent chat, roadmap->dashboard, and cross-account isolation", async ({
    page,
    request,
  }) => {
    // 1. Backend Health & Readiness
    const health = await request.get(`${BACKEND_URL}/health`);
    expect(health.status()).toBe(200);

    // 2. Load real Frontend & verify anonymous Guest Session bootstraps
    await page.goto("/");
    await expect(page.getByText("Phiên ẩn danh", { exact: true })).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Đang hoạt động", { exact: true })).toBeVisible({ timeout: 15_000 });

    // 3. Login as Alice (real Auth API + real PostgreSQL 16!)
    await page.goto("/login");
    await page.getByLabel(/email/i).fill("alice_e2e@example.com");
    await page.getByLabel(/mật khẩu|password/i).fill("PreIntPass#2026!");
    await page.getByRole("button", { name: /đăng nhập/i }).click();
    await expect(page).not.toHaveURL(/\/login$/, { timeout: 15_000 });

    // 4. Switch to Account Workspace (C63)
    const switchAcctBtn = page.getByRole("button", { name: "Dùng không gian tài khoản" });
    await expect(switchAcctBtn).toBeVisible({ timeout: 10_000 });
    await switchAcctBtn.click();
    await expect(page.getByText("Không gian tài khoản", { exact: true })).toBeVisible({ timeout: 10_000 });

    // 5. Chat & Persistent Conversations (6.7.3) via SPA navigation
    await page.getByRole("link", { name: "Hỏi đáp AI" }).click();
    const chatInput = page.locator("textarea").first();
    await chatInput.fill("Cây AVL có độ phức tạp tìm kiếm là bao nhiêu?");
    await chatInput.press("Enter");
    await expect(page.getByText(/Cây AVL luôn cân bằng chiều cao/i)).toBeVisible({ timeout: 20_000 });
    // Verify saved conversation appears
    await expect(page.getByText("Hội thoại đã lưu:")).toBeVisible({ timeout: 15_000 });

    // 6. Server-Side Exam Quiz Grading (6.7.2 & C62): verify answers hidden before submit!
    await page.getByRole("link", { name: "Trắc nghiệm" }).click();
    await expect(page.getByText("Chế độ làm bài (Tài khoản):")).toBeVisible({ timeout: 10_000 });
    const createAttemptPromise = page.waitForResponse(
      (res) => res.url().includes("/api/quiz/attempts") && res.request().method() === "POST" && !res.url().includes("/submit"),
    );
    await page.locator("#quiz-topic-input").fill("AVL");
    await page.locator("#quiz-count-select").selectOption("3");
    await page.getByRole("button", { name: /Tạo bài trắc nghiệm/i }).click();

    const createRes = await createAttemptPromise;
    expect(createRes.status()).toBe(200);
    const createdBody = await createRes.json();
    expect(createdBody.mode).toBe("exam");
    expect(createdBody.questions).toHaveLength(3);
    // Strict C62 anti-leakage assertion on real network payload!
    for (const q of createdBody.questions) {
      expect(q.correct_index).toBeNull();
      expect(q.explanation).toBeNull();
      expect(q.evidence).toEqual([]);
    }

    // Answer Q0 correctly (index 1: "O(log n)"), leave Q1 & Q2 unanswered -> submit to Backend!
    await page.getByRole("radio", { name: /B\.\s*O\(log n\)/i }).click();
    const submitPromise = page.waitForResponse(
      (res) => res.url().includes("/submit") && res.request().method() === "POST",
    );
    await page.getByRole("button", { name: /Nộp bài & Chấm điểm/i }).click();
    const submitRes = await submitPromise;
    expect(submitRes.status()).toBe(200);
    const gradedBody = await submitRes.json();
    expect(gradedBody.status).toBe("submitted");
    expect(gradedBody.correct_count).toBe(1);
    expect(gradedBody.score_percent).toBe(33.33);

    // 7. Generate & Save Roadmap (C65) -> Dashboard -> Toggle Progress -> Reload Persistence
    await page.getByRole("link", { name: "Chủ đề học tập" }).click();
    await page.getByRole("tab", { name: /Lộ trình/i }).click();
    await page.getByPlaceholder(/Ví dụ/i).fill("Trees");
    await page.getByRole("button", { name: /Tạo lộ trình/i }).click();
    await expect(page.getByRole("heading", { name: "Bước 1 — Binary Search Tree" })).toBeVisible({ timeout: 20_000 });

    const saveBtn = page.getByRole("button", { name: "Lưu lộ trình vào tài khoản" });
    await expect(saveBtn).toBeVisible();
    await saveBtn.click();
    await expect(page.getByText(/Đã lưu.*v1/i)).toBeVisible({ timeout: 10_000 });

    // Open Personal Dashboard directly via the C65 saved-roadmap banner link!
    await page.getByRole("link", { name: "Mở Bảng điều khiển →" }).click();
    await expect(page.getByText("Ôn tập lại chủ đề AVL")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("33.3%").first()).toBeVisible();
    const bstCheckbox = page.getByRole("checkbox").first();
    await bstCheckbox.click();
    await expect(page.getByText("1/2 (50%)")).toBeVisible({ timeout: 10_000 });

    // Reload browser -> progress persists in PostgreSQL 16!
    await page.reload();
    await expect(page.getByText("1/2 (50%)")).toBeVisible({ timeout: 10_000 });

    // 8. Responsive mobile viewport check on Dashboard
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByText("Bảng điều khiển học tập")).toBeVisible();
    await page.setViewportSize({ width: 1280, height: 800 });

    // 8b. Practice Problem Bank -> Coding Workspace -> AI Code Tutor Panel (State 6.4 + 6.6.5 Pre-Judge)
    await page.goto("/practice");
    await expect(page.getByText("Two Sum (E2E Synthetic)")).toBeVisible({ timeout: 15_000 });
    await page.getByRole("link", { name: /Two Sum \(E2E Synthetic\)/i }).click();
    await expect(page).toHaveURL(/\/practice\/two-sum-e2e$/, { timeout: 15_000 });
    await expect(page.getByTestId("tutor-panel")).toBeVisible({ timeout: 15_000 });

    // Open AI Code Tutor Panel, verify Judge-unavailable notice & live backend /modes + /assist
    await page.getByTestId("tutor-toggle-button").click();
    await expect(page.getByTestId("tutor-judge-unavailable-notice")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("tutor-mode-explain_code")).toBeVisible({ timeout: 10_000 });

    const assistPromise = page.waitForResponse(
      (res) => res.url().includes("/api/practice/tutor/assist") && res.request().method() === "POST",
    );
    await page.getByTestId("tutor-submit-button").click();
    const assistRes = await assistPromise;
    expect(assistRes.status()).toBe(200);
    const assistReqBody = assistRes.request().postDataJSON();
    expect(assistReqBody.submission_id).toBeNull();
    expect(assistReqBody).not.toHaveProperty("executionResult");
    const assistJson = await assistRes.json();
    expect(assistJson.judge_context_status).toBe("not_provided");
    await expect(page.getByTestId("tutor-response-card")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("tutor-summary")).toContainText(/bảng băm/i);

    // 9. Cross-account isolation via real API: Bob logs in, sees empty dashboard & gets 403 on Alice's attempt!
    const bobLogin = await request.post(`${BACKEND_URL}/api/auth/login`, {
      headers: { "X-CSRF-Protection": "1", Origin: "http://127.0.0.1:15173" },
      data: { email: "bob_e2e@example.com", password: "PreIntPass#2026!" },
    });
    expect(bobLogin.status()).toBe(200);
    const bobToken = (await bobLogin.json()).access_token;

    const bobDash = await request.get(`${BACKEND_URL}/api/learning/dashboard`, {
      headers: { Authorization: `Bearer ${bobToken}` },
    });
    expect(bobDash.status()).toBe(200);
    expect((await bobDash.json()).is_empty).toBe(true);

    const bobCrossAttempt = await request.get(`${BACKEND_URL}/api/quiz/attempts/${createdBody.attempt_id}`, {
      headers: { Authorization: `Bearer ${bobToken}` },
    });
    expect(bobCrossAttempt.status()).toBe(403);
  });
});
