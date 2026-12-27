import { defineConfig } from "@playwright/test";

/** REPRISE_APP is the address of the app, with a server behind it. REPRISE_STORED=1 says that it is the stored copy. */
export default defineConfig({
  testDir: "tests",
  timeout: 90_000,
  expect: { timeout: 60_000 },
  retries: 0,
  use: {
    baseURL: process.env.REPRISE_APP ?? "http://127.0.0.1:8472/app/",
    channel: process.env.REPRISE_CHROME,
    launchOptions: { args: ["--enable-unsafe-swiftshader"] },
    screenshot: "only-on-failure",
  },
});
