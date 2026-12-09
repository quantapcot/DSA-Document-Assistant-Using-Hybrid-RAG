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
