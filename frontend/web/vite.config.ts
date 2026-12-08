import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    host: "127.0.0.1",
    proxy: process.env.E2E_BACKEND_URL ? Object.fromEntries(
      ["/api", "/health", "/ready"].map((path) => [path, process.env.E2E_BACKEND_URL!]),
    ) : undefined,
  },
  test: {
    environment: "./src/test/vitest-jsdom-env.ts",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    css: false,
  },
});
