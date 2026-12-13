import { expect, test, type Page } from "@playwright/test";

const base = "/api/practice";
const password = process.env.E2E_EXECUTION_PASSWORD ?? "";

async function signIn(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  const response = page.waitForResponse((item) => new URL(item.url()).pathname === "/api/auth/login" &&
    item.request().method() === "POST");
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  const login = await response;
  expect(login.status()).toBe(200);
  await expect(page.getByRole("main").getByText(email, { exact: true })).toBeVisible();
  return (await login.json()).access_token as string;
}

test("live Workspace execution, Python/C++17, readiness, ownership and public projection", async ({ page, browser, baseURL }) => {
  test.setTimeout(145_000);
  expect(Boolean(password)).toBe(true);
  const owner = await signIn(page, "u0@example.com");
  const capabilities = page.waitForResponse((item) => new URL(item.url()).pathname === base + "/execution-capabilities");
  await page.goto("/practice/queue-fixture");
  expect((await (await capabilities).json()).ready).toBe(false);
  await expect(page.getByRole("heading", { name: "Execution browser fixture" })).toBeVisible();
  const workspace = page.getByRole("region", { name: "Không gian soạn mã" });
  const editor = workspace.getByRole("textbox", { name: "Mã nguồn bài tập" });
  await expect(workspace.getByRole("button", { name: "Submit", exact: true })).toBeDisabled();
  await expect(workspace.getByRole("button", { name: "Run", exact: true })).toBeEnabled({ timeout: 30_000 });

  const polls = new Map<string, { status: string; verdict: string | null }[]>();
  page.on("response", async (response) => {
    const path = new URL(response.url()).pathname;
    if (!path.startsWith(base + "/executions/") || response.status() !== 200) return;
    const { id, status, verdict } = await response.json();
    const history = polls.get(id) ?? [];
    polls.set(id, [...history, { status, verdict }]);
  });

  async function execute(kind: "run" | "submit", language: "python3" | "cpp17", source: string, verdict: string) {
    await workspace.getByRole("tab", { name: language === "cpp17" ? "C++17" : "Python 3" }).click();
    await expect(workspace.locator(".view-lines")).toBeVisible();
    await editor.focus();
    await page.keyboard.press("Control+a");
    await page.keyboard.insertText(source);
    const admitted = page.waitForResponse((item) => new URL(item.url()).pathname === base + "/" + kind &&
      item.request().method() === "POST");
    await workspace.getByRole("button", { name: kind === "run" ? "Run" : "Submit", exact: true }).click();
    const response = await admitted;
    expect(response.status()).toBe(202);
    expect(response.headers()["cache-control"]).toBe("private, no-store");
    const sent = response.request().postDataJSON() as { language: string; sourceCode: string };
    expect(sent.language).toBe(language);
    expect(sent.sourceCode.replace(/\r\n/g, "\n")).toBe(source);
    const { id, status } = await response.json();
    expect(status).toMatch(/^(queued|running)$/);
    await expect.poll(() => polls.get(id)?.at(-1), { timeout: 25_000 }).toEqual({ status: "completed", verdict });
    const result = await page.request.get(`${base}/executions/${id}`, { headers: { Authorization: `Bearer ${owner}` } });
    expect(result.ok()).toBe(true);
    const payload = await result.json();
    expect(payload.publicTestcases.map((item: { position: number }) => item.position)).toEqual([2, 9]);
    expect(Object.keys(payload).sort()).toEqual([
      "acceptedAt", "id", "kind", "language", "memoryKiB", "problemId", "problemVersionId",
      "publicTestcases", "runtimeMs", "status", "verdict",
    ]);
    expect(payload.publicTestcases.map((item: { stdout: string }) => item.stdout.trim())).toEqual(["2", "6"]);
    for (const item of payload.publicTestcases) {
      expect(Object.keys(item).sort()).toEqual(["memoryKiB", "position", "runtimeMs", "stdout", "verdict"]);
    }
    for (const field of ["runtimeMs", "memoryKiB"] as const) {
      const values = (payload.publicTestcases as { runtimeMs: number | null; memoryKiB: number | null }[])
        .map((item) => item[field]).filter((item): item is number => item !== null);
      expect(payload[field]).toBe(values.length ? Math.max(...values) : null);
    }
    const panel = page.getByRole("tabpanel", { name: "Kết quả" });
    await expect(panel.getByRole("status")).toContainText(verdict === "accepted" ? "Đạt" : "Sai kết quả");
    await expect(panel).not.toContainText("Ví dụ 37");
    await expect(panel).not.toContainText("12345678");
    return payload as { id: string; problemId: string };
  }

  await execute("run", "python3", "print(int(input()) * 2)", "accepted");
  const pythonSubmit = await execute("submit", "python3", "n=int(input()); print(n*2 if n < 10 else 12345678)", "wrong_answer");
  const cpp = "#include <iostream>\nint main(){int n; std::cin >> n; std::cout << n*2;}";
  await execute("run", "cpp17", cpp, "accepted");
  const cppSubmit = await execute("submit", "cpp17", cpp, "accepted");
  await page.getByRole("tab", { name: "Lịch sử nộp" }).click();
  const history = page.getByRole("tabpanel", { name: "Lịch sử nộp" });
  await expect(history.getByRole("listitem")).toHaveCount(2);
  await expect(history.getByRole("listitem").first()).toContainText("C++17");
  await expect(history.getByRole("listitem").last()).toContainText("Sai kết quả");

  const separate = await browser.newContext({ baseURL });
  try {
    const otherPage = await separate.newPage();
    const other = await signIn(otherPage, "u1@example.com");
    await otherPage.goto("/practice/queue-fixture");
    await otherPage.getByRole("tab", { name: "Lịch sử nộp" }).click();
    await expect(otherPage.getByText("Chưa có bài nộp cho bài tập này.")).toBeVisible();
    for (const id of [pythonSubmit.id, cppSubmit.id]) {
      const lookup = await otherPage.request.get(`${base}/executions/${id}`, { headers: { Authorization: `Bearer ${other}` } });
      expect(lookup.status()).toBe(404);
    }
  } finally {
    await separate.close();
  }
});

