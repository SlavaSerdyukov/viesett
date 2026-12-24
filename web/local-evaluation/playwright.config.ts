import path from "node:path";
import { defineConfig } from "@playwright/test";

const live = process.env.VIESETT_AUTHORIZE_M93 === "yes" && !process.env.CI;
const factory = live
  ? "viesett.demo:create_demo_app"
  : "tests.planning_demo:create";
const target = process.env.VIESETT_DATABASE_URL;
if (
  !target?.includes("///m93_browser?") ||
  process.env.VIESETT_ENVIRONMENT !== "test"
) {
  throw new Error("Provide an isolated m93_browser test database");
}
export default defineConfig({
  testDir: ".",
  testMatch: "planning.spec.ts",
  workers: 1,
  retries: 0,
  timeout: 85000,
  use: {
    baseURL: "http://127.0.0.1:15179",
    channel: "chromium",
    trace: "off",
    screenshot: "off",
  },
  webServer: [
    {
      command:
        "cd .. && .venv/bin/uvicorn " +
        factory +
        " --factory --host 127.0.0.1 --port 18419 --no-access-log",
      cwd: path.resolve("."),
      url: "http://127.0.0.1:18419/health/ready",
      reuseExistingServer: false,
      env: {
        PYTHONPATH: path.resolve("../src") + ":" + path.resolve(".."),
        VIESETT_STORAGE_ROOT: path.resolve("../.local/m93-planning-objects"),
        VIESETT_BROWSER_SESSIONS_ENABLED: "true",
        VIESETT_BROWSER_COOKIE_SECURE: "false",
        VIESETT_DEMO_MODE: "true",
        VIESETT_ALLOW_DEVELOPMENT_WEB_SESSIONS: "true",
        VIESETT_ALLOW_DEVELOPMENT_SAFETY: "true",
        VIESETT_WEB_ORIGINS: '["http://127.0.0.1:15179"]',
        VIESETT_SOURCE_MIN_INTERVAL: "0",
        VIESETT_SOURCE_RETRY_BASE: "0",
        VIESETT_ASSISTANT_PROVIDER: "ollama",
        VIESETT_ASSISTANT_LOCAL_REVIEWED: "true",
        VIESETT_ASSISTANT_RETENTION_REVIEWED: "true",
        VIESETT_ASSISTANT_SECTIONS_REVIEWED: "true",
        VIESETT_RATE_LIMIT_PER_MINUTE: "1000",
      },
    },
    {
      command:
        "npm run dev -- --config local-evaluation/vite.config.ts --port 15179 --strictPort",
      cwd: path.resolve("."),
      url: "http://127.0.0.1:15179",
      reuseExistingServer: false,
    },
  ],
});
