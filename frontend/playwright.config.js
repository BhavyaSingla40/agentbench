import { defineConfig } from "@playwright/test";
const baseURL = process.env.UI_URL || "http://127.0.0.1:5173";
export default defineConfig({
  testDir: "./tests/e2e",
  workers: 1,
  reporter: [["list"], ["junit",{outputFile:"../docs/playwright.xml"}]],
  timeout: 60000,
  use: { baseURL, channel: process.env.BROWSER_CHANNEL || "chromium" },
  webServer: {
    command:
      "npm run dev -- --host 127.0.0.1 --strictPort --port " +
      new URL(baseURL).port,
    url: baseURL,
    reuseExistingServer: true,
  },
});
