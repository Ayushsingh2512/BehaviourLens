import { existsSync } from "node:fs";
import { defineConfig } from "@playwright/test";
import { randomBytes } from "node:crypto";
const token = randomBytes(24).toString("hex");
process.env.TEST_TOKEN = process.env.TEST_TOKEN || token;
const python = process.env.BL_TEST_PYTHON ? JSON.stringify(process.env.BL_TEST_PYTHON.replaceAll("\\", "/")) :
  process.platform === "win32"
    ? "\".venv/Scripts/python.exe\""
    : ".venv/bin/python";
const apiPort = Number(process.env.BL_TEST_API_PORT || 8000);
const webPort = Number(process.env.BL_TEST_WEB_PORT || 3000);
const apiAddress = "http://127.0.0.1:" + apiPort;
const webAddress = "http://127.0.0.1:" + webPort;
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
    baseURL: webAddress,
    video: process.env.BL_DEMO_VIDEO === "1" ? { mode: "on", size: { width: 1280, height: 720 } } : "off",
  },
  webServer: [
    {
      command:
        python +
        " -m alembic upgrade head && " +
        python +
        " -m uvicorn api:app --port " + apiPort,
      cwd: "..",
      url: apiAddress + "/ready",
      timeout: 420000,
      env: {
        BL_TOKEN: process.env.TEST_TOKEN,
        BL_KEY: randomBytes(32).toString("base64url") + "=",
        DATABASE_URL: "sqlite:///e2e-" + token + ".db",
        BL_CHECKPOINT: "e2e-graph-" + token + ".db",
        BL_ALLOWED_ORIGINS: webAddress,
        REDIS_URL: "",
      },
    },
    { command: "npm run start -- --port " + webPort, url: webAddress, timeout: 240000 },
  ],
});

