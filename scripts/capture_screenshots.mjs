import { spawn } from 'node:child_process'
import crypto from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { chromium } from '../frontend/node_modules/playwright/index.mjs'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(__dirname, '..')
const OUT_DIR = path.join(ROOT, 'screenshots')
const COMPARE_DIR = path.join(OUT_DIR, 'compare')
fs.mkdirSync(OUT_DIR, { recursive: true })
fs.mkdirSync(COMPARE_DIR, { recursive: true })

const e2ePass = process.env.PAYGUARD_E2E_PASSWORD || `${crypto.randomBytes(12).toString('base64url')}!A1`
const API_PORT = '8000'
const UI_PORT = '5173'

const PAGES = [
  { slug: '01-sign-in', route: '/login', stitch: 'payguard_sign_in.html', preAuth: true },
  { slug: '02-overview', route: '/overview', stitch: 'payment_intelligence_overview.html' },
  { slug: '03-transactions', route: '/transactions', stitch: 'transaction_explorer.html' },
  { slug: '04-payment-failures', route: '/payment-analytics', stitch: 'payment_failure_intelligence.html' },
  { slug: '05-fraud-detection', route: '/fraud', stitch: 'fraud_detection_intelligence.html' },
  { slug: '06-investigations', route: '/investigations', stitch: 'investigation_center.html' },
  { slug: '07-customers', route: '/customers', stitch: 'customer_intelligence.html' },
  { slug: '08-merchants', route: '/merchants', stitch: 'merchant_performance_intelligence.html' },
  { slug: '09-ml-lab', route: '/ml-lab', stitch: 'ml_model_intelligence_lab.html' },
  { slug: '10-monitoring', route: '/monitoring', stitch: 'live_transaction_monitoring.html' },
  { slug: '11-reports', route: '/reports', stitch: 'reports_intelligence.html' },
  { slug: '12-notifications', route: '/notifications', stitch: 'notifications_center.html' },
  { slug: '13-settings', route: '/settings', stitch: 'settings.html' },
]

const VIEWPORTS = [
  { key: 'desktop', width: 1440, height: 900 },
  { key: 'tablet', width: 768, height: 1024 },
  { key: 'mobile', width: 430, height: 932 },
]

async function waitForUrl(url, timeoutMs = 120000) {
  const start = Date.now()
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url)
      if (res.ok) return
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 800))
  }
  throw new Error(`Timed out waiting for ${url}`)
}

async function main() {
  const py = path.join(ROOT, 'backend', '.venv', 'Scripts', 'python.exe')
  const serverScript = path.join(ROOT, 'backend', 'tests', 'e2e_server.py')

  const apiProc = spawn(py, [serverScript], {
    cwd: path.join(ROOT, 'backend'),
    env: {
      ...process.env,
      E2E_API_PORT: API_PORT,
      E2E_SEED_SIZE: '9000',
      E2E_SEED_DAYS: '30',
      FRONTEND_ORIGIN: `http://127.0.0.1:${UI_PORT}`,
      SEED_PASSWORD_ADMIN: e2ePass,
      SEED_PASSWORD_FRAUD_ANALYST: e2ePass,
      SEED_PASSWORD_FINANCIAL_ANALYST: e2ePass,
      SEED_PASSWORD_VIEWER: e2ePass,
    },
    stdio: 'inherit',
  })

  const viteBin = path.join(ROOT, 'frontend', 'node_modules', 'vite', 'bin', 'vite.js')
  const uiProc = spawn(process.execPath, [viteBin, 'preview', '--port', UI_PORT, '--host', '127.0.0.1'], {
    cwd: path.join(ROOT, 'frontend'),
    env: { ...process.env, VITE_API_BASE_URL: `http://127.0.0.1:${API_PORT}/api` },
    stdio: 'inherit',
  })

  const chromePath = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
  const browser = await chromium.launch(fs.existsSync(chromePath) ? { executablePath: chromePath } : {})

  try {
    await waitForUrl(`http://127.0.0.1:${API_PORT}/api/health`, 150000)
    await waitForUrl(`http://127.0.0.1:${UI_PORT}`, 30000)

    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const page = await context.newPage()

    // Pre-auth page + Stitch compare
    await page.goto(`http://127.0.0.1:${UI_PORT}/login`, { waitUntil: 'networkidle' })
    await page.waitForTimeout(400)
    await page.screenshot({ path: path.join(OUT_DIR, '01-sign-in-desktop.png') })
    await page.screenshot({ path: path.join(COMPARE_DIR, '01-sign-in-react.png') })

    // Log in as admin once
    await page.getByLabel(/Work Email/i).fill('admin@example.com')
    await page.getByLabel(/Password/i).fill(e2ePass)
    await page.getByRole('button', { name: /Sign In/i }).click()
    await page.waitForURL(/\/overview/, { timeout: 15000 })

    // Trigger one report so Reports screen shows rich content in screenshot
    await page.goto(`http://127.0.0.1:${UI_PORT}/reports`, { waitUntil: 'networkidle' })
    const genBtn = page.getByRole('button', { name: /Generate Report/i })
    if (await genBtn.count()) {
      await genBtn.click()
      await page.waitForTimeout(1000)
    }

    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height })
      for (const p of PAGES) {
        if (p.preAuth && vp.key === 'desktop') continue
        if (p.preAuth) {
          // Use clean incognito page for sign-in tablet/mobile
          const anon = await browser.newPage({ viewport: { width: vp.width, height: vp.height } })
          await anon.goto(`http://127.0.0.1:${UI_PORT}${p.route}`, { waitUntil: 'networkidle' })
          await anon.waitForTimeout(300)
          await anon.screenshot({ path: path.join(OUT_DIR, `${p.slug}-${vp.key}.png`) })
          await anon.close()
          continue
        }
        await page.goto(`http://127.0.0.1:${UI_PORT}${p.route}`, { waitUntil: 'networkidle' })
        await page.waitForTimeout(600)
        const target = path.join(OUT_DIR, `${p.slug}-${vp.key}.png`)
        await page.screenshot({ path: target })
        if (vp.key === 'desktop') {
          await page.screenshot({ path: path.join(COMPARE_DIR, `${p.slug}-react.png`) })
        }
      }
    }

    // Capture original Stitch HTML screens at 1440x900 for side-by-side comparison
    await page.setViewportSize({ width: 1440, height: 900 })
    for (const p of PAGES) {
      const stitchPath = path.join(ROOT, 'design-reference', 'stitch', p.stitch)
      if (!fs.existsSync(stitchPath)) continue
      await page.goto(pathToFileURL(stitchPath).href, { waitUntil: 'load' })
      await page.waitForTimeout(250)
      await page.screenshot({ path: path.join(COMPARE_DIR, `${p.slug}-stitch.png`) })
    }
    console.log(`Captured ${PAGES.length} x ${VIEWPORTS.length} screenshots + Stitch comparisons in ${OUT_DIR}`)
  } finally {
    await browser.close().catch(() => {})
    uiProc.kill()
    apiProc.kill()
  }
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
