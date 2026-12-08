import { defineConfig, devices } from "@playwright/test";

const realStack = Boolean(process.env.E2E_BACKEND_URL);

export default defineConfig({
  testDir: "./e2e",
  testMatch: realStack ? "**/auth.real.spec.ts" : "**/app.spec.ts",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:4173",
    trace: realStack ? "off" : "on-first-retry",
  },
  webServer: {
    command: process.platform === "win32" ? "npm.cmd run dev -- --port 4173" : "npm run dev -- --port 4173",
    url: "http://127.0.0.1:4173",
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
