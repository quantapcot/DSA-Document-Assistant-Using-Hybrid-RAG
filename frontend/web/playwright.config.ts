import { defineConfig, devices } from "@playwright/test";

const externalWebUrl = process.env.E2E_WEB_URL;
const realStack = Boolean(externalWebUrl || process.env.E2E_BACKEND_URL);
const baseURL = externalWebUrl ?? "http://127.0.0.1:4173";

export default defineConfig({
  testDir: "./e2e",
  testMatch: realStack ? "**/auth.real.spec.ts" : "**/app.spec.ts",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL,
    trace: realStack ? "off" : "on-first-retry",
    ...(process.env.PLAYWRIGHT_CHANNEL
      ? { channel: process.env.PLAYWRIGHT_CHANNEL as "msedge" | "chrome" }
      : {}),
  },
  webServer: externalWebUrl ? undefined : {
    command: process.platform === "win32" ? "npm.cmd run dev -- --port 4173" : "npm run dev -- --port 4173",
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    env: {
      VITE_USE_MOCK_API: realStack ? "false" : "true",
      ...(realStack ? { VITE_API_BASE_URL: "/" } : {}),
    },
  },
  projects: realStack ? [{ name: "real-chromium", use: { ...devices["Desktop Chrome"] } }] : [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 860 } },
    },
    {
      name: "tablet",
      use: { ...devices["Desktop Chrome"], viewport: { width: 768, height: 1024 } },
    },
    {
      name: "mobile",
      use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 } },
    },
  ],
});
