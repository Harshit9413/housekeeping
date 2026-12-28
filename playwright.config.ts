import { defineConfig, devices } from '@playwright/test'

// P1-T12. Browser tests live in tests/e2e (D-006 X4). Each run starts its own throwaway
// app + database, seeds it and keeps the logins in memory only (D-017): see tests/e2e/stack.ts.
// Not 5173, so a running `make up` is never touched. `make e2e` runs desktop and phone side by side, each with its own stack.
export const PORT = Number(process.env.HK_E2E_PORT ?? 5174)
export const STACK = `hk-e2e-${PORT}`
// A failed test always writes error-context.md: a text copy of the page, typed passwords and PINs
// included, and Playwright has no setting to stop it. So every run file lives in RAM (tmpfs, never
// on disk) and stack.ts deletes the folder when the run ends (D-017). ponytail: Linux only.
export const OUTPUT_DIR = `/dev/shm/${STACK}-results`

export default defineConfig({
  testDir: 'tests/e2e',
  outputDir: OUTPUT_DIR,
  globalSetup: './tests/e2e/stack.ts',
  forbidOnly: true,
  retries: 0, // flaky = fix the cause, never retry (TEST_PLAN §1)
  // Both projects share the seeded logins, and logout ends a user's logins on every device
  // (session_version). Run in parallel, one project's logout kills the other's session.
  // One worker per stack; `make e2e` gives each project its own stack instead.
  workers: 1,
  reporter: [['list']],
  use: {
    // localhost, not 127.0.0.1: the login cookie is `secure`, and browsers allow that only on localhost (ISS-010).
    baseURL: `http://localhost:${PORT}`,
    trace: 'off', // a trace records typed values: passwords and PINs must never land in a file (D-017)
    screenshot: 'off', // our own evidence screenshots are taken by hand, after login (seed.spec.ts)
    video: 'off',
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'phone', use: { ...devices['Pixel 7'] } },
  ],
})
