import { defineConfig, devices } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const pythonBin = path.resolve(__dirname, "../../.venv/Scripts/python.exe");
const port = process.env.RM_E2E_PORT ?? "8011";
const baseURL = `http://127.0.0.1:${port}`;
const fallbackShell = path.join(
  process.env.LOCALAPPDATA ?? "",
  "ms-playwright",
  "chromium-1255",
  "chrome-win64",
  "chrome.exe",
);
const executablePath = fs.existsSync(fallbackShell) ? fallbackShell : undefined;

export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL,
    trace: "retain-on-failure",
    viewport: { width: 1440, height: 900 },
    launchOptions: executablePath ? { executablePath } : undefined,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
  ],
  webServer: {
    command: `"${pythonBin}" "${path.resolve(__dirname, "e2e/start-server.py")}"`,
    url: `${baseURL}/api/health`,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
