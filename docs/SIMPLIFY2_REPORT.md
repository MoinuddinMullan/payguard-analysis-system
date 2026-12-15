# PayGuard Simplification Pass 2 Report

> **Pass:** PayGuard Simplification Pass 2 (`R0`–`R6`)  
> **Scope:** Beginner-friendly presentation, plain-language sweep, automated jargon linting, navigation simplification, tighter per-page budgets, and Full QA — preserving all 13 routes, backend API contracts, MongoDB schemas, ML pipeline rules, and RBAC enforcement (`backend/` untouched).

---

## 1. Executive Summary

Building on Pass 1 (`S0`–`S6`), **Pass 2 (`R0`–`R6`)** removes remaining technical jargon, visible arithmetic formulas, raw enum codes, `TXN-/CASE-/CUST-/MRC-/DEV-` ID prefixes, and `IST`/`UTC` timestamps from the default **Simple** view while keeping every analytical chart, metric, model training/deployment control, and advanced filter accessible under **Full details** (`Simple | Full details` toggle or `?view=detailed`) and **`Show more`** sections.

Key changes delivered and verified:
- **Task A — Fixed Left Sidebar (`R1`):** Confirmed root shell pinning (`DashboardLayout` with `h-dvh overflow-hidden`, internal `<nav>` scrolling, `<main id="main-content">` as sole vertical scroller, `@media print` overflow rules) across both `vite dev` and `vite preview`, all `12` authenticated routes × `simple` & `detailed`, and 4 viewports (`1440×900`, `1280×600`, `768×1024`, `375×812`), and added a permanent Playwright regression test in `frontend/e2e/simplify.spec.js`.
- **Task B — Plain-Language Sweep & Jargon Lint (`R2`):** Extended `frontend/src/utils/labels.js`, regenerated `documentation/glossary.md`, replaced visible formulas (`÷`, `(SUCCESS + FAILED)`) with plain sentences, added `CopyRef.jsx` (short `#1234` refs with one-click copy of the full ID) and `formatFriendlyTime` / `formatFriendlyDate` / `formatFriendlyRef` in `frontend/src/utils/format.js`, updated `frontend/src/utils/summaries.js`, and added automated jargon linting (`frontend/src/utils/jargon.js` + `jargon.test.js`) checking `0` hits across `13 routes × 4 roles` in Simple view.
- **Task C — Navigation, Home & Welcome Tour (`R3`):** Regrouped `Sidebar.jsx` into **Everyday** (`Home`, `Payments`, `Why payments fail`, `Suspicious payments`, `Review cases`, `Reports`) and a collapsed-by-default **More tools** section (`payguard.moreToolsOpen`), matched page H1 titles to sidebar labels, upgraded `Home` (`Overview.jsx`) with a live computed health banner, role-gated task cards (with plain locked-reason tooltips for restricted roles), `3` KPIs, and `1` header CTA, and added a skippable once-per-user `WelcomeTour.jsx` re-openable via `?` (`PageHelp`).
- **Task D — Tighter Page Budgets (`R4`):** Enforced Pass 2 §7 budgets across all 13 screens (`10` rows/page default in Simple tables, `Other` tail grouping & `How to read this` captions on charts, plain-English sentences computed from stored metrics on `Fraud detection quality`, 3-step review guide on `Review cases`, and `Needs action` / `Updates` / `Everything` tabs on `Notifications`).
- **Settings, Errors, Empty States & Help (`R5`):** Reorganized `Settings.jsx` into `My account` + `Workspace`, added `"How careful should PayGuard be?"` (`Relaxed` / `Balanced` / `Strict` presets calling existing `PUT /api/settings`, recorded as `S-04`), `"Connect another system"`, `"Activity history"`, plain Sign-In errors, and age-12 level `PAGE_HELP` content (`0` jargon hits).

---

## 2. Before / After Element Counts (`1440×900`, Admin, Simple View)

Before counts and jargon hits were recorded in Phase `R0` (`r0_baseline_report.json` against Pass 1 Simple view). After counts were verified in Phase `R6` Playwright runs (`frontend/e2e/simplify.spec.js` tests `#10` and `#11` against the seeded demo backend and production build).

| Page (Route) | KPIs / Chips (R0 → R6) | Charts (R0 → R6) | Table Cols (R0 → R6) | Header Buttons (R0 → R6) | Jargon Hits (R0 → R6) |
|---|---|---|---|---|---|
| **Sign in** (`/login`) | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| **Home** (`/overview`) | 4 → 3 | 1 → 1 | 0 → 0 | 2 → 1 | 4 → 0 |
| **Payments** (`/transactions`) | 3 chips → 3 chips | 0 → 0 | 7 → 5 | 2 → 1 (`Search`) | 53 → 0 |
| **Why payments fail** (`/payment-analytics`) | 3 → 2 | 2 → 1 | 0 → 0 | 2 → 1 (`Download report`) | 5 → 0 |
| **Suspicious payments** (`/fraud-detection`) | 3 → 3 | 0 → 0 | 6 → 5 | 2 → 1 (`Review now`) | 19 → 0 |
| **Review cases** (`/investigations`) | 0 → 0 | 0 → 0 | 4 → 3 | 0 → 0 | 22 → 0 |
| **Customers** (`/customers`) | 3 → 2 | 0 → 0 | 5 → 4 | 0 → 0 | 26 → 0 |
| **Merchants** (`/merchants`) | 3 → 2 | 1 → 1 | 5 → 4 | 0 → 0 | 1 → 0 |
| **Fraud detection quality** (`/ml-lab`) | 0 → 0 | 0 → 0 | 4 → 0 | 2 → 0 | 2 → 0 |
| **Live demo feed** (`/monitoring`) | 1 line → 1 line | 0 → 0 | 0 (empty) → 5 (with data) | 2 → 1 (`Start`/`Pause`) | 1 → 0 |
| **Reports** (`/reports`) | 0 → 0 | 0 → 0 | 0 → 0 | 2 → 1 (`Download`) | 1 → 0 |
| **Notifications** (`/notifications`) | 0 → 0 (3 tabs) | 0 → 0 | 0 → 0 (list) | 1 → 1 (`Mark all read`) | 19 → 0 |
| **Settings** (`/settings`) | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |

### R0 vs R6 Jargon Lint Totals Across All 4 Roles (`13` routes each)

| Role | R0 Baseline Simple Hits | R6 Final Simple Hits | Verified By |
|---|---|---|---|
| `admin` | 153 | **0** | Playwright (`simplify.spec.js` test `#11`) |
| `fraud_analyst` | 153 | **0** | Playwright (`simplify.spec.js` test `#11`) |
| `financial_analyst` | 134 | **0** | Playwright (`simplify.spec.js` test `#11`) |
| `viewer` | 10 | **0** | Playwright (`simplify.spec.js` test `#11`) |

---

## 3. Verification Evidence

### 3.1 Sidebar Pinning Evidence (`R1` & `R6`)
- Verified across all `12` authenticated routes × both `Simple` and `Full details` views in `vite dev` and `vite preview`, and at `1440×900`, `1280×600`, `768×1024`, and `375×812` viewports.
- Permanent Playwright regression test (`simplify.spec.js` test `#11`) scrolls `<main id="main-content">` by `800px` on every route and asserts `aside.getBoundingClientRect().y === 0`, `window.scrollY === 0`, internal `<nav>` scrolling at short heights, mobile drawer focus return on `Escape`, and no horizontal page overflow (`<= 2px`).

### 3.2 Beginner 6-Task Test Results (`R6`)
Playwright test `#12` (`simplify.spec.js`) executed all 6 beginner tasks in Simple view (`<= 3 clicks` each) against the seeded backend (`9,000` transactions, `152` open cases):
1. **Find yesterday's failed payment:** Reached and filtered in Payments (`<= 3 clicks`) — **Passed**.
2. **Identify the top failure reason:** Verified from `Why payments fail` summary & sorted bar chart — **Passed**.
3. **Check whether payments look healthy right now:** Verified live `home-health-banner` status on `Home` — **Passed**.
4. **Fraud analyst clears top urgent case as "Not fraud (false alarm)":** Opened case, entered `10+` char reason, submitted disposition via backend API — **Passed**.
5. **Download a report:** Picked period & report type and triggered download — **Passed**.
6. **Viewer checks Home + Report and sees restricted pages/actions explained:** Verified viewer navigation scope and plain locked-card/tooltip explanations — **Passed**.

### 3.3 Full QA Command Results (Run After Final Code Edits)

| Check | Command | Outcome |
|---|---|---|
| **Frontend ESLint** | `cd frontend && npx eslint src` | **0 errors** |
| **Frontend Production Build** | `cd frontend && npm run build` | **Passed** (`2.54s`, `dist/` built cleanly) |
| **Frontend Unit Tests (Vitest)** | `cd frontend && npx vitest run` | **7 test files passed (7), 26 tests passed (26)** (includes `labels.test.js`, `summaries.test.js`, `jargon.test.js`; prints non-fatal Windows sandbox `EPERM: open 'D:\moin\package.json'` teardown exit `1` after all 26 assertions pass) |
| **End-to-End Playwright + `@axe-core` + 6 Viewports** | `frontend/e2e/acceptance.spec.js` + `frontend/e2e/simplify.spec.js` via `vite preview` + `backend/tests/e2e_server.py` | **12 passed (3.9m)**: `8/8` acceptance specs (including `@axe-core` `0` critical/serious violations across 13 screens × both views & 6 viewports `1920..375`) + `4/4` simplify specs |
| **Backend Hardcoded Literal Audit** | `cd backend && .\.venv\Scripts\python.exe -m scripts.audit_hardcoded` | **0 hits** (`OK: 0 hardcoded mockup literals found across frontend/src and backend/app.`) |
| **Backend Unit Suite** | `cd backend && .\.venv\Scripts\python.exe -m pytest tests/unit -q` | **30 passed, 1 warning in 86.63s** (`backend/` code verified untouched via `git status -s backend/` returning empty) |

---

## 4. Renamed Labels & Decisions

Full glossary generated directly from `frontend/src/utils/labels.js` is stored in [`documentation/glossary.md`](../documentation/glossary.md):

- **Navigation & Pages:** `Overview` → `Home`, `Transactions` → `Payments`, `Payment Analytics` → `Why payments fail`, `Fraud Detection` → `Suspicious payments`, `Investigation Center` → `Review cases`, `Customer Intelligence` → `Customers`, `Merchant Analytics` → `Merchants`, `ML Model Lab` → `Fraud detection quality`, `Real-Time Monitoring` → `Live demo feed`, `Reports & Insights` → `Reports`.
- **Dashboard Metrics & Concepts:**
  - `Success Rate` → **Payments that went through**
  - `Failure Rate` → **Payments that failed**
  - `Potential Fraud Alerts` → **Payments to double-check**
  - `Confirmed Fraud Cases` → **Fraud confirmed by a person**
  - `Risk Score (0–100)` → **Risk** (`Looks normal`, `Worth a glance`, `Review soon`, `Review now`)
  - `Anomaly score (0–1)` → **Unusual behaviour** (`Low`, `Medium`, `High`)
  - `Top contributing factors` → **What stood out**
  - `Elevated Failure Rate` → **Failing more than usual**
  - `Fraud Alert Rate` → **Payments we double-checked**
  - `Hourly Failure Heatmap` → **Busiest times for failures**
  - `Provider Performance` → **Payment partners**
  - `Mark False Positive` → **Not fraud (false alarm)** · `Confirm Fraud` → **Confirm as fraud**
  - `Precision` → **How often its alerts are right** · `Recall` → **How much fraud it catches**
  - `F1` → **Overall balance** · `ROC-AUC` → **Ranking quality** · `PR-AUC` → **Fraud-finding quality** · `Brier score` → **Probability accuracy**
  - `Confusion matrix` → **Right and wrong calls** · `Decision threshold` → **Alert sensitivity** · `Time-based split` → **Tested on newer payments than it learned from**
- **Statuses & Priorities:** `SUCCESS` → `Went through`, `FAILED` → `Failed`, `PENDING` → `In progress`, `FLAGGED` → `On hold for review`; `P1 CRITICAL`..`P4 LOW` → `Urgent`, `High`, `Normal`, `Low`.
- **Failure Reasons:** `NETWORK_ERROR` → `Network problem`, `TIMEOUT` → `Took too long`, `INSUFFICIENT_FUNDS` → `Not enough balance`, `BANK_SERVER_ERROR` → `Bank system error`, `LIMIT_EXCEEDED` → `Limit exceeded`, `INVALID_DETAILS` → `Wrong details entered`, `null` → `Reason not provided`.
- **Decisions Recorded (`docs/DECISIONS.md`):**
  - `S-04`: Client-side `Relaxed` (`50/80/95`), `Balanced` (`40/70/90`), and `Strict` (`30/60/85`) risk presets in `Settings` filling existing `app_settings.risk` values via `PUT /api/settings` without backend edits.
  - `S-05`: Sidebar regrouping (`Everyday` + collapsed `More tools`), matched H1s, `Simple | Full details` toggle copy (`?view=detailed` preserved), and Pass 2 §7 Simple budgets while keeping Pass 1 panels in `Full details`.

---

## 5. Screenshots (`before2/` and `after2/`)

All 13 screens (`01-sign-in.png` through `13-settings.png`) were captured at `1440×900` in Simple view:
- **Before Pass 2:** `screenshots/before2/01-sign-in.png` … `screenshots/before2/13-settings.png`
- **After Pass 2:** `screenshots/after2/01-sign-in.png` … `screenshots/after2/13-settings.png`

---

## 6. What Remains in Full Details Only

Switching the topbar toggle to **Full details** (`?view=detailed`) or clicking **Show more** / **More options** reveals all original analytical tools without losing any backend capability:
- **Exact technical telemetry:** Full `TXN-######`, `CASE-####`, `CUST-####`, `MRC-###`, and `DEV-XXXX-YY` identifiers (with raw timestamps/timezones), exact numeric `Risk Score (0–100)`, `Anomaly score (0–1)`, and statistical thresholds (`mean + 2σ`).
- **Home (`Overview`):** Status donut, risk distribution, failure hotspots, method performance, recent payments, latest alerts, top merchants, and settled/failed value breakdown.
- **Payments (`Transactions`):** Extra filters (`Customer`, `Method`, `Risk level`, `Data source`), `In progress` (`PENDING`) chip, column picker, CSV upload/export controls, and drawer prediction history + device details.
- **Why payments fail:** Hourly failure heatmap (`When payments fail`), payment partner breakdown table, method/category/merchant charts, and extra filters.
- **Suspicious payments & Review cases:** Risk vs. unusual-behaviour scatter plot, anomaly distribution, average risk KPI, confirmed-fraud KPI, model/source filters, in-sample training cut-off disclosure, full case timeline, customer/device summaries, and model/version metadata.
- **Customers & Merchants:** Device mix, new vs. returning breakdown, category summary chart, top-volume chart, average ticket metrics, and merchant drill-downs.
- **Fraud detection quality (`ML Model Lab`):** `"For data experts"` block (`F1`, `ROC-AUC`, `PR-AUC`, `Brier score`), ROC/PR curves, confusion matrix, feature importance, unsupervised benchmark comparison, training controls, dataset/strategy/resampling selectors, and admin model deployment/rollback.
- **Live demo feed, Reports, Settings & Notifications:** Stream speed & polling selectors, throughput chart, flagged events panel, system status tiles, merchant/method report filters, report assumptions & report history table, 7-category notification filter, raw numeric risk cut-offs, SLA hours, failure-spike rules, anomaly alert percentiles, and full workspace activity history.

---

## 7. Known Issues

1. **Vitest Windows Sandbox Upward Lookup (`EPERM`):** Inside the Windows workspace sandbox, `npx vitest run` completes and passes all `7` files (`26` tests) cleanly, then exits with code `1` while probing `D:\moin\package.json` above the repository root.
2. **Local `backend/.env` Atlas `MONGODB_URI`:** `MONGODB_URI` in local `backend/.env` remains unconfigured / requires a valid percent-encoded Atlas URI for live cluster runs (`check_db`, `init_db`, `seed_all`, `tests/integration`). All Pass 2 E2E checks were verified against the seeded in-memory demo server (`backend/tests/e2e_server.py`) as specified in Pass 2 §9.
3. **Sandbox `.git/index.lock` Restriction:** Creating `.git/index.lock` inside the workspace sandbox is blocked with `Permission denied`, so final changes remain uncommitted in the working tree ready for `git add` / `git commit` from the host shell.
