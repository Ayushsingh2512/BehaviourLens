import { existsSync } from "node:fs";
import { defineConfig } from "@playwright/test";
import { randomBytes } from "node:crypto";
const token = randomBytes(24).toString("hex");
process.env.TEST_TOKEN = process.env.TEST_TOKEN || token;
const python = process.env.BL_TEST_PYTHON ? JSON.stringify(process.env.BL_TEST_PYTHON.replaceAll("\\", "/")) :
  process.platform === "win32"
    ? "\".venv/Scripts/python.exe\""
    : ".venv/bin/python";
const localShell =
  process.env.LOCALAPPDATA +
  "/ms-playwright/chromium_headless_shell-1259/chrome-headless-shell-win64/chrome-headless-shell.exe";
export default defineConfig({
  testDir: "e2e",
  timeout: 240000,
  expect: { timeout: 60000 },
  use: {
    launchOptions: {
      executablePath:
        process.env.CHROMIUM_PATH ||
        (existsSync(localShell) ? localShell : undefined),
    },
    baseURL: "http://127.0.0.1:3000",
  },
  webServer: [
    {
      command:
        python +
        " -m alembic upgrade head && " +
        python +
        " -m uvicorn api:app --port 8000",
      cwd: "..",
      url: "http://127.0.0.1:8000/ready",
      timeout: 420000,
      env: {
        BL_TOKEN: process.env.TEST_TOKEN,
        BL_KEY: randomBytes(32).toString("base64url") + "=",
        DATABASE_URL: "sqlite:///e2e.db",
        BL_CHECKPOINT: "e2e-graph.db",
        REDIS_URL: "",
      },
    },
    { command: "npm run start", url: "http://127.0.0.1:3000", timeout: 240000 },
  ],
});

