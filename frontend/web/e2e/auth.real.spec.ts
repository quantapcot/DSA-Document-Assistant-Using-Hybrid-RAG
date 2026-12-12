import { randomUUID } from "node:crypto";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const password = "đây là mật khẩu dài thử integration";
const replacement = "a completely different password";
const finalPassword = "a third long account password";
const mailOrigin = process.env.E2E_MAIL_URL ?? "http://127.0.0.1:8025";
const studyStorageKey = "dsa_active_study_session";

async function findEmail(request: APIRequestContext, recipient: string, path: string, origin: string) {
  let link = "";
  await expect.poll(async () => {
    const listing = await request.get(`${mailOrigin}/api/v1/messages`);
    if (!listing.ok()) return false;
    const items = (await listing.json()).messages ?? [];
    for (const item of items) {
      if (!item.To.some((address: { Address: string }) => address.Address === recipient)) continue;
      const response = await request.get(`${mailOrigin}/api/v1/message/${item.ID}`);
      const body = (await response.json()).Text as string;
      const match = body.match(/https?:\/\/[^\s<>]+#token=[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])/);
      if (match && new URL(match[0]).origin === origin && new URL(match[0]).pathname === path) {
        link = match[0];
        return true;
      }
    }
    return false;
  }, { timeout: 25_000 }).toBe(true);
  return link;
}

async function login(page: Page, email: string, secret: string) {
  await page.goto("/login");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(secret);
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Tài khoản", exact: true })).toBeVisible();
  await expect(page.getByRole("main").getByText(email, { exact: true })).toBeVisible();
}

async function workspace(page: Page) {
  return page.evaluate((key) => {
    const stored = sessionStorage.getItem(key);
    return stored ? JSON.parse(stored).workspace_id as string : null;
  }, studyStorageKey);
}

test("real Auth lifecycle with PostgreSQL, Mailpit, reload and independent Study Sessions", async ({ page, browser, request, baseURL }) => {
  test.setTimeout(120_000);
  const origin = new URL(baseURL!).origin;
  const email = `state6-${randomUUID()}@example.com`;
  await page.goto("/documents");
  await expect(page.getByText("Chưa có tài liệu trong phiên", { exact: true }).first()).toBeVisible();
  await expect.poll(() => workspace(page)).toBeTruthy();
  const initialWorkspace = await workspace(page);

  await page.getByRole("link", { name: "Đăng ký", exact: true }).click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Mật khẩu mới", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Đăng ký", exact: true }).click();
  await expect(page.getByRole("main").getByRole("status")).toContainText("Nếu yêu cầu hợp lệ");

  await page.getByRole("link", { name: "Quay lại đăng nhập" }).click();
  const main = page.getByRole("main");
  await expect(main.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
  await main.getByLabel("Email", { exact: true }).fill(email);
  const resend = page.waitForResponse((response) => response.url().endsWith("/api/auth/resend-verification"));
  await page.getByRole("button", { name: "Gửi lại thư xác minh" }).click();
  expect((await resend).status()).toBe(202);
  await expect(page.getByRole("main").getByRole("status")).toContainText("Nếu yêu cầu hợp lệ");

  await page.goto(await findEmail(request, email, "/verify-email", origin));
  await expect.poll(() => new URL(page.url()).hash).toBe("");
  await page.getByLabel("Mật khẩu tài khoản").fill(password);
  await page.getByRole("button", { name: "Xác minh email" }).click();
  await expect(page.getByText("Đã xác minh email. Bạn có thể đăng nhập.")).toBeVisible();
  await login(page, email, password);
  expect(await workspace(page)).toBe(initialWorkspace);
  const cookies = await page.context().cookies();
  expect(cookies.find((cookie) => cookie.name === "dsa_refresh")).toMatchObject({
    httpOnly: true, path: "/api/auth", sameSite: "Lax", secure: origin.startsWith("https:"),
  });
  await expect(page.getByRole("main").getByText("Đang hoạt động")).toBeVisible();

  const tab = await page.context().newPage();
  await tab.goto("/account");
  await expect(tab.getByRole("main").getByText(email, { exact: true })).toBeVisible();
  await expect.poll(() => workspace(tab)).toBeTruthy();
  expect(await workspace(tab)).not.toBe(initialWorkspace);
  await Promise.all([page.reload(), tab.reload()]);
  for (const openPage of [page, tab]) {
    await expect(openPage.getByRole("main").getByText(email, { exact: true })).toBeVisible();
  }

  await page.getByLabel("Mật khẩu hiện tại").fill(password);
  await page.getByLabel("Mật khẩu mới").fill(replacement);
  await page.getByRole("button", { name: "Lưu mật khẩu mới" }).click();
  await expect(page.getByText(/Đã đổi mật khẩu và thu hồi/)).toBeVisible();
  await expect(tab.getByRole("link", { name: "Đăng nhập để xem tài khoản" })).toBeVisible();
  await login(page, email, replacement);
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  await expect(page.getByRole("main").getByText("Đã đăng xuất.")).toBeVisible();

  await page.goto("/forgot-password");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByRole("button", { name: "Gửi liên kết đặt lại mật khẩu" }).click();
  await expect(page.getByRole("main").getByRole("status")).toContainText("Nếu yêu cầu hợp lệ");
  await page.goto(await findEmail(request, email, "/reset-password", origin));
  await expect.poll(() => new URL(page.url()).hash).toBe("");
  await page.getByLabel("Mật khẩu mới").fill(finalPassword);
  await page.getByRole("button", { name: "Đặt lại mật khẩu" }).click();
  await expect(page.getByText("Đã đặt lại mật khẩu. Vui lòng đăng nhập lại.")).toBeVisible();
  await login(page, email, finalPassword);

  const otherDevice = await browser.newContext({ baseURL: origin });
  try {
    const otherPage = await otherDevice.newPage();
    await login(otherPage, email, finalPassword);
    await page.getByRole("button", { name: "Đăng xuất mọi thiết bị" }).click();
    await expect(page.getByText("Đã đăng xuất khỏi tất cả thiết bị.")).toBeVisible();
    await otherPage.reload();
    await expect(otherPage.getByRole("link", { name: "Đăng nhập để xem tài khoản" })).toBeVisible();
  } finally {
    await otherDevice.close();
  }
  await page.goto("/documents");
  expect(await workspace(page)).toBe(initialWorkspace);
  await expect(page.getByText("Chưa có tài liệu trong phiên", { exact: true }).first()).toBeVisible();
});

test("mobile login remains keyboard accessible when the browser loses connectivity", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
  await expect(page.getByRole("main").getByLabel("Email", { exact: true })).toBeVisible();
  await page.getByLabel("Email", { exact: true }).fill("offline@example.com");
  await page.getByLabel("Email", { exact: true }).press("Tab");
  await expect(page.getByLabel("Mật khẩu", { exact: true })).toBeFocused();
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  await page.context().setOffline(true);
  await page.getByLabel("Mật khẩu", { exact: true }).press("Enter");
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Dịch vụ tài khoản hiện không khả dụng");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("real Practice catalog, account boundary and unavailable database", async ({ page, request, baseURL }) => {
  test.skip(process.env.E2E_PRACTICE_GOLDEN !== "1", "Requires an isolated stack with the Golden catalog");
  test.setTimeout(120_000);
  const unavailable = process.env.E2E_PRACTICE_UNAVAILABLE_URL;
  if (!unavailable) throw new Error("Set E2E_PRACTICE_UNAVAILABLE_URL to the isolated backend without a Practice DSN");
  const origin = new URL(baseURL!).origin;
  const email = `practice-${randomUUID()}@example.com`;
  const practiceEndpoints = ["topics", "problems", "problems/two-sum"];
  for (const endpoint of practiceEndpoints) {
    const response = await request.get(`/api/practice/${endpoint}`);
    expect(response.status()).toBe(401);
    expect((await response.json()).detail.code).toBe("invalid_access_token");
    expect(response.headers()["cache-control"]).toBe("private, no-store");
  }

  await page.goto("/practice");
  await expect(page.getByRole("heading", { name: "Đăng nhập để sử dụng Luyện Code" })).toBeVisible();
  await page.goto("/register");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Mật khẩu mới", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Đăng ký", exact: true }).click();
  await expect(page.getByRole("main").getByRole("status")).toContainText("Nếu yêu cầu hợp lệ");
  await page.goto(await findEmail(request, email, "/verify-email", origin));
  await page.getByLabel("Mật khẩu tài khoản").fill(password);
  await page.getByRole("button", { name: "Xác minh email" }).click();
  await expect(page.getByText("Đã xác minh email. Bạn có thể đăng nhập.")).toBeVisible();
  await login(page, email, password);

  const bankResponse = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/practice/problems");
  await page.goto("/practice");
  const bank = await bankResponse;
  expect(bank.status()).toBe(200);
  expect(bank.headers()["cache-control"]).toBe("private, no-store");
  expect((await bank.json()).total).toBe(8);
  const problemCards = page.getByTestId("practice-problem-list").getByTestId(/^problem-card-/);
  await expect(problemCards).toHaveCount(8);

  await page.getByRole("textbox", { name: "Tìm kiếm bài tập lập trình" }).fill("binary");
  await expect(problemCards).toHaveCount(2);
  await page.getByRole("group", { name: "Lọc theo chủ đề" }).getByRole("button", { name: /Array/i }).click();
  await expect(problemCards).toHaveCount(1);
  await expect(problemCards.first().getByRole("link", { name: "Binary Search", exact: true })).toBeVisible();
  await page.getByRole("group", { name: "Lọc theo độ khó" }).getByRole("button", { name: "Trung bình" }).click();
  await expect(page.getByRole("heading", { name: "Không có bài tập phù hợp" })).toBeVisible();
  await page.getByRole("group", { name: "Lọc theo độ khó" }).getByRole("button", { name: "Dễ" }).click();

  const detailResponse = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/practice/problems/binary-search");
  await page.getByRole("link", { name: "Binary Search", exact: true }).click();
  const detail = await detailResponse;
  expect(detail.status()).toBe(200);
  expect(detail.headers()["cache-control"]).toBe("private, no-store");
  const problem = await detail.json();
  expect(Object.keys(problem).sort()).toEqual([
    "constraints_md", "cpu_limit_ms", "description_md", "difficulty", "examples", "id", "input_md", "languages",
    "memory_limit_kib", "output_md", "slug", "title", "topics", "version", "version_id",
  ]);
  await expect(page.getByRole("heading", { name: "Binary Search" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ví dụ công khai (3)" })).toBeVisible();
  const editorArea = page.getByRole("region", { name: "Không gian soạn mã" });
  expect(problem.examples).toHaveLength(3);
  for (const example of problem.examples) {
    expect(Object.keys(example).sort()).toEqual(["expected_stdout", "explanation_md", "position", "stdin"]);
    const exampleCard = page.getByTestId(`example-case-${example.position}`);
    await expect(exampleCard).toBeVisible();
    const [input, output] = await exampleCard.locator("pre code").allTextContents();
    expect(input === example.stdin && output === example.expected_stdout, "Rendered example matches public I/O").toBe(true);
  }
  const languages = [["cpp17", "C++17"], ["cpp20", "C++20"], ["cpp23", "C++23"], ["python3", "Python 3"]];
  expect(problem.languages).toHaveLength(4);
  await expect(page.getByRole("tab", { name: "C++17" })).toHaveAttribute("aria-selected", "true");
  await page.evaluate(() => {
    Object.defineProperty(navigator.clipboard, "writeText", {
      configurable: true,
      value: async (code: string) => { document.documentElement.dataset.copiedStarter = code; },
    });
  });
  for (const [language, label] of languages) {
    const starter = problem.languages.find((entry: { language: string }) => entry.language === language);
    expect(Object.keys(starter).sort()).toEqual(["language", "source_code"]);
    await page.getByRole("tab", { name: label, exact: true }).click();
    await expect(page.getByRole("tab", { name: label, exact: true })).toHaveAttribute("aria-selected", "true");
    await expect(editorArea.locator(".view-lines")).toBeVisible();
    await expect(editorArea.getByRole("textbox", { name: "Mã nguồn bài tập" })).toBeAttached();
    await editorArea.getByRole("button", { name: "Sao chép mã khởi tạo" }).click();
    await expect.poll(async () => await page.locator("html").getAttribute("data-copied-starter") === starter.source_code,
      { message: `Copied ${label} starter matches the API` }).toBe(true);
  }
  const draft = "# State 6.4 real integration draft";
  await editorArea.getByRole("textbox", { name: "Mã nguồn bài tập" }).focus();
  await page.keyboard.press("Control+Home");
  await page.keyboard.insertText(draft + "\n");
  await expect(editorArea.locator(".view-lines")).toContainText(draft);
  await page.reload();
  await editorArea.getByRole("tab", { name: "Python 3" }).click();
  await expect(editorArea.locator(".view-lines")).toContainText(draft);

  // Forward only Practice traffic to the second real backend. The Account JWT remains in the request.
  await page.route("**/api/practice/**", async (route) => {
    const path = new URL(route.request().url());
    const response = await route.fetch({ url: new URL(path.pathname + path.search, unavailable).href });
    await route.fulfill({ response });
  });
  const topicsError = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/practice/topics");
  const problemsError = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/practice/problems");
  await page.goto("/practice");
  for (const responsePromise of [topicsError, problemsError]) {
    const response = await responsePromise;
    expect(response.status()).toBe(503);
    expect(response.headers()["cache-control"]).toBe("private, no-store");
    expect(await response.json()).toEqual({
      detail: { code: "practice_unavailable", message: "Practice catalog is unavailable." },
    });
  }
  await expect(page.getByText("Không tải được danh sách chủ đề")).toBeVisible();
  await expect(page.getByText("Không thể tải danh sách bài tập")).toBeVisible();
  await page.goto("/account");
  await expect(page.getByRole("main").getByText(email, { exact: true })).toBeVisible();
});
