import { defineConfig, devices } from "@playwright/test";

const port = Number(process.env.TWIGGY_TEST_PORT || 4173);
const baseURL = "http://127.0.0.1:" + port;

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  reporter: "list",
  use: {
    baseURL,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "npm run build && npm run preview -- --host 127.0.0.1 --port " + port + " --strictPort",
    url: baseURL,
    reuseExistingServer: !process.env.CI && !process.env.TWIGGY_LOCAL_API,
    timeout: 30_000,
  },
});


