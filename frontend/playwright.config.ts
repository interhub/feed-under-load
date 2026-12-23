import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  // One stack for all tests, and some of them stop its containers
  workers: 1,
  timeout: 60_000,
  reporter: "list",
  use: {
    baseURL: process.env.BASE_URL ?? "http://localhost:8080",
    // The installed browser, so that nothing is downloaded
    channel: "chrome",
  },
});
