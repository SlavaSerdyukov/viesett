import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

const stage = process.env.VIESETT_QA_STAGE;
const apiPort = stage ? 18080 : 8000;
const webPort = stage ? 15173 : 5173;
const origin = "http://127.0.0.1:" + webPort;
const storage = stage
  ? path.join(stage, "objects")
  : path.resolve("../.local/m6-e2e-objects");

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  reporter: "line",
  use: {
    baseURL: origin,
    trace: "off",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        channel: "chromium",
        viewport: { width: 1440, height: 1050 },
      },
    },
    {
      name: "tablet",
      grepInvert: /@desktop/,
      use: {
        channel: "chromium",
        viewport: { width: 900, height: 1100 },
        hasTouch: true,
      },
    },
    {
      name: "mobile",
      grepInvert: /@desktop/,
      use: { ...devices["Pixel 7"], channel: "chromium" },
    },
    {
      name: "firefox",
      use: { ...devices["Desktop Firefox"] },
      grep: /address →|@reliability/,
    },
    {
      name: "webkit",
      use: { ...devices["Desktop Safari"] },
      grep: /address →|@reliability/,
    },
  ],
  webServer: [
    {
      command:
        "cd .. && .venv/bin/uvicorn viesett.demo:create_demo_app --factory --host 127.0.0.1 --port " +
        apiPort +
        " --no-access-log",
      url: "http://127.0.0.1:" + apiPort + "/health/ready",
      reuseExistingServer: false,
      timeout: 30_000,
      env: {
        PYTHONPATH: path.resolve("../src"),
        VIESETT_STORAGE_ROOT: storage,
        VIESETT_BROWSER_SESSIONS_ENABLED: "true",
        VIESETT_BROWSER_COOKIE_SECURE: "false",
        VIESETT_DEMO_MODE: "true",
        VIESETT_ALLOW_DEVELOPMENT_WEB_SESSIONS: "true",
        VIESETT_ALLOW_DEVELOPMENT_SAFETY: "true",
        VIESETT_WEB_ORIGINS: JSON.stringify([origin]),
        VIESETT_SOURCE_MIN_INTERVAL: "0",
        VIESETT_SOURCE_RETRY_BASE: "0",
        VIESETT_RATE_LIMIT_PER_MINUTE: "1000",
        VIESETT_PREVIEW_RATE_LIMIT_PER_MINUTE: "30",
      },
    },
    {
      command:
        "npm run dev -- --port " +
        webPort +
        " --strictPort" +
        (stage ? " --config vite.qa.config.ts" : ""),
      url: origin,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: "cd .. && .venv/bin/python -m viesett.document_worker",
      wait: { stderr: /document_worker_ready/ },
      timeout: 30_000,
      env: {
        PYTHONPATH: path.resolve("../src"),
        VIESETT_STORAGE_ROOT: storage,
        VIESETT_OCR_EXECUTABLE: path.resolve(
          "e2e/fixtures/synthetic_ocr_worker.py",
        ),
      },
    },
  ],
});
