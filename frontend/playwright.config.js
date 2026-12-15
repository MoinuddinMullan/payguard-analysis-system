import crypto from 'node:crypto'
import fs from 'node:fs'
import { defineConfig } from '@playwright/test'

if (!process.env.PAYGUARD_E2E_PASSWORD) {
  process.env.PAYGUARD_E2E_PASSWORD = `${crypto.randomBytes(12).toString('base64url')}!A1`
}
const e2ePass = process.env.PAYGUARD_E2E_PASSWORD

const systemChrome = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const launchOptions = fs.existsSync(systemChrome) ? { executablePath: systemChrome } : {}

export default defineConfig({
  testDir: './e2e',
  timeout: 60000,
  expect: { timeout: 10000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: 'http://127.0.0.1:5173',
    trace: 'retain-on-failure',
    viewport: { width: 1440, height: 900 },
    launchOptions,
  },
  webServer: [
    {
      command: '..\\backend\\.venv\\Scripts\\python.exe ..\\backend\\tests\\e2e_server.py',
      url: 'http://127.0.0.1:8000/api/health',
      timeout: 300000,
      reuseExistingServer: true,
      env: {
        ...process.env,
        FRONTEND_ORIGIN: 'http://127.0.0.1:5173',
        LOGIN_RATE_LIMIT_ATTEMPTS: '200',
        SEED_PASSWORD_ADMIN: e2ePass,
        SEED_PASSWORD_FRAUD_ANALYST: e2ePass,
        SEED_PASSWORD_FINANCIAL_ANALYST: e2ePass,
        SEED_PASSWORD_VIEWER: e2ePass,
        E2E_SEED_SIZE: '9000',
        E2E_SEED_DAYS: '30',
      },
    },
    {
      command: 'node node_modules/vite/bin/vite.js preview --port 5173 --host 127.0.0.1',
      url: 'http://127.0.0.1:5173',
      timeout: 60000,
      reuseExistingServer: true,
    },
  ],
})
