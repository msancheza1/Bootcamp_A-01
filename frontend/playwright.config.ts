import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: 'tests',
  use: {
    baseURL: process.env.CARSYSTEM_E2E_URL ?? 'http://127.0.0.1:8000',
    channel: process.env.CARSYSTEM_BROWSER || undefined,
    screenshot: 'only-on-failure',
  },
})
