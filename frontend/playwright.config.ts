import { defineConfig, devices } from "@playwright/test";

// Real backend (SQLite, seeded) + next dev, driven by the system Chrome with a fake camera.
const RUN = "e2e/.run";
const PY = "../backend/.venv/bin/python";

export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  expect: { timeout: 15_000 }, // next dev compiles each page on first visit
  workers: 1,
  use: {
    baseURL: "http://localhost:3100",
    channel: "chrome",
    launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] },
    permissions: ["camera"],
    video: process.env.PW_VIDEO ? { mode: "on", size: { width: 1280, height: 900 } } : "off",
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1280, height: 900 } } },
    { name: "phone", use: { ...devices["Pixel 7"], channel: "chrome" } },
  ],
  webServer: [
    {
      command: `rm -rf ${RUN} && mkdir -p ${RUN} && ${PY} e2e/seed.py ${RUN} && ${PY} -m uvicorn --factory app.main:create_app --app-dir ../backend --port 8766`,
      url: "http://localhost:8766/health",
      env: {
        DATABASE_URL: `sqlite:///${process.cwd()}/${RUN}/e2e.db`,
        MEDIA_ROOT: `${process.cwd()}/${RUN}/media`,
        STAFF_PASSWORD: "e2e-pass",
        SECRET_KEY: "e2e-secret-key-0123456789",
      },
      reuseExistingServer: false,
    },
    {
      command: "npx next dev --port 3100",
      url: "http://localhost:3100/login",
      env: { BACKEND_URL: "http://localhost:8766" },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
