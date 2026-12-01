import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  use: { baseURL: "http://localhost:5178" },
  webServer: [
    {
      command: "uv run -m uvicorn e2e.stub_backend:app --port 8123",
      url: "http://127.0.0.1:8123/api/health",
      reuseExistingServer: false,
    },
    {
      command: "npx vite dashboard --port 5178 --strictPort",
      url: "http://localhost:5178",
      env: { UNDERCOVER_API_URL: "http://127.0.0.1:8123" },
      reuseExistingServer: false,
    },
  ],
});
