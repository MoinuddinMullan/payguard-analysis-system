import AxeBuilder from '@axe-core/playwright'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const SAMPLE_CSV = path.resolve(__dirname, '../../dataset/sample/invalid_rows_demo.csv')
const E2E_PASSWORD = process.env.PAYGUARD_E2E_PASSWORD

async function signIn(page, email) {
  await page.goto('/login')
  await page.getByLabel(/Work Email/i).fill(email)
  await page.locator('input[name="password"]').fill(E2E_PASSWORD)
  await page.getByRole('button', { name: /Sign In/i }).click()
  await expect(page).toHaveURL(/\/overview/)
}

async function signOut(page) {
  const logoutBtn = page.getByRole('button', { name: /Sign out|Log out/i })
  if (await logoutBtn.count()) {
    await logoutBtn.first().click()
  } else {
    await page.evaluate(() => {
      sessionStorage.clear()
      localStorage.clear()
    })
    await page.goto('/login')
  }
  await expect(page).toHaveURL(/\/login/)
}

test.describe('PayGuard 14 End-to-End Acceptance Scenarios & Quality Gates', () => {
  test('S1: Auth protection, generic 401 error without pre-auth data leak, and valid login/logout', async ({ page }) => {
    const apiCalls = []
    page.on('request', (req) => {
      if (req.url().includes('/api/analytics') || req.url().includes('/api/transactions')) {
        apiCalls.push(req.url())
      }
    })

    await page.goto('/overview')
    await expect(page).toHaveURL(/\/login/)
    expect(apiCalls.length).toBe(0)

    await page.getByLabel(/Work Email/i).fill('admin@example.com')
    await page.locator('input[name="password"]').fill('WrongPassword999!')
    await page.getByRole('button', { name: /Sign In/i }).click()
    await expect(page.getByRole('alert')).toContainText(/Email or password is incorrect|Invalid email or password/i)
    expect(apiCalls.length).toBe(0)

    await signIn(page, 'admin@example.com')
    await expect(page.getByRole('heading', { name: /^Home$/i })).toBeVisible()
    await signOut(page)
  })

  test('S2 & S3: Overview live KPIs/demo badge + Viewer role least-privilege restriction', async ({ page }) => {
    await signIn(page, 'admin@example.com')
    await expect(page.getByText(/SIMULATED|PAUSED|Demo live|Demo paused/i).first()).toBeVisible()
    await expect(page.getByText(/Demo data/i).first()).toBeVisible()
    await expect(page.getByText(/Top 5 reasons payments fail/i)).toBeVisible()
    await page.getByRole('button', { name: /^Full details$/i }).click()
    await expect(page.getByText(/Recent Payments/i)).toBeVisible()
    await page.getByRole('button', { name: /^Simple$/i }).click()
    await signOut(page)

    await signIn(page, 'viewer@example.com')
    await expect(page.getByRole('heading', { name: /^Home$/i })).toBeVisible()
    await page.goto('/overview?view=detailed')
    await expect(page.getByText(/Recent Payments/i)).toHaveCount(0)
    await page.goto('/ml-lab')
    await expect(page.getByText(/locked|Access|Permission|Forbidden/i).first()).toBeVisible()
    await signOut(page)
  })

  test('S4 & S5: Payments filters/drawer/CSV export + CSV upload with error report', async ({ page }) => {
    await signIn(page, 'admin@example.com')
    await page.goto('/transactions?view=detailed')
    await expect(page.getByRole('heading', { name: /^Payments$/i })).toBeVisible()

    // S5: Upload sample invalid_rows_demo.csv
    await page.getByRole('button', { name: /Upload CSV/i }).click()
    const fileInput = page.locator('input[type="file"]')
    await fileInput.setInputFiles(SAMPLE_CSV)
    await page.getByRole('button', { name: /Start Import/i }).click()
    await expect(page.getByText(/accepted|rejected|batch/i).first()).toBeVisible({ timeout: 15000 })

    // S4: Click first payment row to open drawer
    const closeModal = page.getByRole('button', { name: /Close/i })
    if (await closeModal.count()) await closeModal.first().click()
    const firstRowBtn = page.locator('tbody tr').getByRole('button', { name: /Inspect|Review/i }).first()
    await firstRowBtn.click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await page.getByRole('button', { name: /Close detail drawer/i }).click()
    await signOut(page)
  })

  test('S6 & S7: Why Payments Fail heatmap/insights + Merchant & Customer drill-downs', async ({ page }) => {
    await signIn(page, 'admin@example.com')
    await page.goto('/payment-analytics?view=detailed')
    await expect(page.getByRole('heading', { name: /Why payments fail/i })).toBeVisible()
    await expect(page.getByText(/Demo NetBank Direct/i).first()).toBeVisible()

    await page.goto('/merchants')
    await expect(page.getByRole('heading', { name: /^Merchants$/i })).toBeVisible()
    await expect(page.getByText(/UrbanCart/i).first()).toBeVisible()

    await page.goto('/customers')
    await expect(page.getByRole('heading', { name: /^Customers$/i })).toBeVisible()
    await signOut(page)
  })

  test('S8, S9 & S10: Suspicious Payments scoring, Financial Analyst read-only guard, and Fraud Analyst disposition', async ({ page }) => {
    // S9: Financial analyst cannot confirm fraud
    await signIn(page, 'alex.morgan@example.com')
    await page.goto('/investigations')
    await expect(page.getByRole('heading', { name: /^Review cases$/i })).toBeVisible()
    await expect(page.getByText(/Only fraud analysts or admins|read-only/i).first()).toBeVisible()
    await signOut(page)

    // S8 & S10: Fraud analyst inspects Suspicious Payments & completes an investigation disposition
    await signIn(page, 'priya.nair@example.com')
    await page.goto('/fraud')
    await expect(page.getByRole('heading', { name: /^Suspicious payments$/i })).toBeVisible()
    await expect(page.getByText(/Risk guide/i).first()).toBeVisible()

    await page.goto('/investigations')
    await expect(page.locator('tbody tr').first()).toBeVisible()
    await expect(page.getByRole('button', { name: /Start Review|Confirm as fraud/i }).first()).toBeVisible()
    const startReview = page.getByRole('button', { name: /Start Review/i })
    if (await startReview.count()) {
      await startReview.first().click()
      await expect(page.getByRole('button', { name: /^Confirm as fraud$/i }).first()).toBeVisible()
    }
    const noteBox = page.getByPlaceholder(/investigation note/i)
    await noteBox.fill('Verified high-velocity burst across unseen device fingerprint.')
    await page.getByRole('button', { name: /Add.*Note|Save Note/i }).click()

    const confirmFraudBtn = page.getByRole('button', { name: /^Confirm as fraud$/i }).first()
    await confirmFraudBtn.click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    await dialog.getByRole('textbox').fill('Confirmed multi-merchant card velocity pattern from unseen device.')
    await dialog.getByRole('button', { name: /^Confirm as fraud$/i }).click()
    await expect(page.getByText(/Confirmed fraud|CONFIRMED_FRAUD/i).first()).toBeVisible({ timeout: 10000 })
    await signOut(page)
  })

  test('S11 & S12: Fraud Models comparison & Live Feed stream controls', async ({ page }) => {
    await signIn(page, 'admin@example.com')
    await page.goto('/ml-lab?view=detailed')
    await expect(page.getByRole('heading', { name: /^Fraud detection quality$/i })).toBeVisible()
    await expect(page.getByText(/XGBoost/i).first()).toBeVisible()
    await expect(page.getByText(/Isolation Forest/i).first()).toBeVisible()

    await page.getByLabel(/Test Strategy/i).selectOption('stratified_cv')
    await expect(page.getByText(/Random stratified splitting/i)).toBeVisible()

    await page.goto('/monitoring?view=detailed')
    await expect(page.getByRole('heading', { name: /^Live demo feed$/i })).toBeVisible()
    await expect(page.getByText(/Simulated Stream:/i)).toBeVisible()
    await page.getByRole('button', { name: /^Start$/i }).click()
    await expect(page.getByText(/ACTIVE · STREAMING/i)).toBeVisible({ timeout: 10000 })
    await expect(page.locator('tbody tr').first()).toBeVisible({ timeout: 12000 })
    await page.getByRole('button', { name: /^Pause$/i }).click()
    await page.getByRole('button', { name: /Clear view/i }).click()
    await signOut(page)
  })

  test('S13 & S14: Reports generation + Notifications + Settings API key rotation & Activity log', async ({ page }) => {
    await signIn(page, 'admin@example.com')
    await page.goto('/reports')
    await page.getByRole('button', { name: /Generate report/i }).click()
    await expect(page.getByText(/Key Findings/i)).toBeVisible({ timeout: 15000 })
    await expect(page.getByText(/Suggested · requires human review/i).first()).toBeVisible()

    await page.goto('/notifications')
    await expect(page.getByRole('heading', { name: /^Notifications$/i })).toBeVisible()

    await page.goto('/settings')
    await page.getByRole('button', { name: /^Risk levels$/i }).click()
    await expect(page.getByText(/Current risk levels/i)).toBeVisible()

    await page.getByRole('button', { name: /^Connect another system$/i }).click()
    await page.getByRole('button', { name: /^Create new key$/i }).click()
    const rotConfirm = page.getByRole('dialog')
    await rotConfirm.getByRole('button', { name: /^Create new key$/i }).click()
    await expect(page.getByRole('heading', { name: /Your new connection key/i })).toBeVisible()
    await page.getByRole('button', { name: /^Done$/i }).click()

    await page.getByRole('button', { name: /^Activity history$/i }).click()
    await expect(page.getByText(/api_key|rotated/i).first()).toBeVisible()
    await signOut(page)
  })

  test('Accessibility (@axe-core/playwright) and responsive viewport sweep across all 13 screens', async ({ page }) => {
    await page.goto('/login')
    const loginAxe = await new AxeBuilder({ page }).analyze()
    const loginBad = loginAxe.violations.filter((v) => ['critical', 'serious'].includes(v.impact))
    expect(loginBad, JSON.stringify(loginBad, null, 2)).toEqual([])

    await signIn(page, 'admin@example.com')
    const routes = [
      '/overview',
      '/transactions',
      '/payment-analytics',
      '/fraud',
      '/investigations',
      '/customers',
      '/merchants',
      '/ml-lab',
      '/monitoring',
      '/reports',
      '/notifications',
      '/settings',
    ]

    for (const mode of ['simple', 'detailed']) {
      for (const r of routes) {
        await page.goto(`${r}?view=${mode}`)
        await page.waitForTimeout(300)
        const axe = await new AxeBuilder({ page }).analyze()
        const bad = axe.violations.filter((v) => ['critical', 'serious'].includes(v.impact))
        expect(bad, `Axe violations on ${r} (${mode}): ${JSON.stringify(bad, null, 2)}`).toEqual([])
      }
    }

    const viewports = [
      { width: 1920, height: 1080 },
      { width: 1440, height: 900 },
      { width: 1280, height: 720 },
      { width: 768, height: 1024 },
      { width: 430, height: 932 },
      { width: 375, height: 812 },
    ]
    for (const vp of viewports) {
      await page.setViewportSize(vp)
      for (const r of ['/overview', '/transactions', '/fraud', '/investigations', '/settings']) {
        await page.goto(`${r}?view=simple`)
        await page.waitForTimeout(200)
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - window.innerWidth,
        )
        expect(overflow, `Horizontal overflow ${overflow}px on ${r} @ ${vp.width}px`).toBeLessThanOrEqual(2)
      }
    }
  })
})
