import { defineConfig } from '@playwright/test'
export default defineConfig({ testDir: '.', testMatch: 'record.pw.ts', globalSetup: '../../../tests/e2e/stack.ts', timeout: 0, workers: 1, reporter: 'line' })
