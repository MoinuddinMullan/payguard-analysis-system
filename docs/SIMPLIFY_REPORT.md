# PayGuard Simplification Report

> **Pass:** PayGuard Simplification (`S0`–`S6`)  
> **Scope:** Presentation, layout, plain-language glossary, Simple/Detailed view toggle, accessibility, and documentation — preserving all 13 routes, backend API contracts, database schemas, ML pipeline rules, and RBAC enforcement.

---

## 1. Executive Summary

PayGuard now defaults to a **Simple** view (`ViewModeContext`, `Simple | Detailed` toggle in the top bar, `?view=detailed` / `?view=simple` URL override, and `localStorage` persistence under `payguard.viewMode`) while restoring every full analytical panel in **Detailed** view or on one-click **`Show more details`** expansion.

Key improvements delivered and verified:
- **Fixed Left Sidebar (`S1`):** Eliminated page-level vertical scrolling so `DashboardLayout` locks to `h-screen h-dvh overflow-hidden`; the desktop sidebar (`250px` / `68px` collapsed) stays fixed with internal `<nav>` scrolling, `<main id="main-content">` is the sole vertical scroller (resetting scroll on route change), and the mobile drawer traps focus and returns focus on `Escape`.
- **Plain-Language Layer & Shared Building Blocks (`S2`):** Added `frontend/src/utils/labels.js` covering every enum in `constants.js` plus 25 `<=20`-word glossary definitions (`Term.jsx`), null-safe non-causal templates (`utils/summaries.js` + `PlainSummary.jsx`), per-page `?` help popovers (`utils/helpContent.js` + `PageHelp.jsx`), `NextStep.jsx`, grouped 6-section sidebar labels, and `MoreDetails.jsx`.
- **Simplicity Budgets Across All 13 Screens (`S3`–`S5`):** Reduced visible KPI cards to `<= 4` (`3` on analytical drill-downs), visible charts to `<= 2` (`1` trend chart + top-5 failure list on Overview), table columns to `<= 7`, visible filters to `<= 4` (with `More filters`), and page header actions to `<= 2`, while keeping all original charts, columns, ML controls, and audit views intact behind **Detailed** view.
- **Defects Found & Fixed During QA (`S6`):**
  - Fixed `ViewModeContext.jsx` to sync URL `?view=` overrides into React state and `InvestigationCenter.jsx` to preserve existing query parameters when auto-selecting the first case.
  - Fixed `LiveMonitoring.jsx` stream ingestion (`ev?.transaction || ev?.row`) to match `simulator_service.py` event payloads (`ev.transaction`) so live simulated payments render immediately.
  - Fixed `transactionService.js` CSV upload (`multipart/form-data` boundary handling by omitting a hard manual `Content-Type` header).
  - Fixed `@axe-core/playwright` violations: raised sidebar group caption contrast (`text-on-sidebar`), aligned `Topbar.jsx` notification link accessible text (`label-content-name-mismatch`), and added keyboard focusability (`tabIndex={0}`) to scrollable `.overflow-x-auto` table containers.

---

## 2. Before / After Element Counts (Desktop `1440×900`, Admin)

Before counts were recorded in Phase `S0` (`docs/SIMPLIFY_PROGRESS.md`). After counts were measured directly via Playwright against the running production build in **Simple** view (`task-1332`), with **Detailed** counts shown in parentheses where expanded sections open automatically.

| Page (Route) | KPIs (Before → After) | Charts (Before → After) | Table Cols (Before → After) | Header Actions (Before → After) | Simple Budget Met |
|---|---|---|---|---|---|
| **Sign In** (`/login`) | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | Verified |
| **Overview** (`/overview`) | 6 → 4 (4+2 hero in Detailed) | 2 → 1 (4 in Detailed) | 5 → 0 (5 in Detailed) | 3 → 2 (3 in Detailed) | Verified |
| **Payments** (`/transactions`) | 5 chips → 4 chips (5 Detailed) | 0 → 0 | 9 → 7 (9 in Detailed) | 3 → 2 (3 in Detailed) | Verified |
| **Why Payments Fail** (`/payment-analytics`) | 5 → 3 (5 in Detailed) | 3 → 2 (5 in Detailed) | 0 → 0 | 2 → 2 | Verified |
| **Suspicious Payments** (`/fraud-detection`) | 5 → 3 (5 in Detailed) | 2 → 0 (2 in Detailed) | 8 → 6 (8 in Detailed) | 1 → 2 | Verified |
| **Review Cases** (`/investigations`) | 0 → 0 | 0 → 0 | 7 → 4 (7 in Detailed) | 0 → 0 | Verified |
| **Customers** (`/customers`) | 4 → 3 (4 in Detailed) | 0 → 0 | 7 → 5 (7 in Detailed) | 0 → 0 | Verified |
| **Merchants** (`/merchants`) | 5 → 3 (5 in Detailed) | 2 → 1 (2 in Detailed) | 8 → 5 (8 in Detailed) | 0 → 0 | Verified |
| **Fraud Models** (`/ml-lab`) | 0 → 0 | 1 → 0 (1 in Detailed) | 7 → 4 (7 in Detailed) | 2 → 2 | Verified |
| **Live Feed** (`/monitoring`) | 5 tiles → 1 summary line | 0/1 → 0 (1 in Detailed) | 7 → 6 (7 in Detailed) | 2+ → 2 | Verified |
| **Reports** (`/reports`) | 5 → <=4 (5 in Detailed) | 0 → 0 | 6 → 0 (History in MoreDetails) | 3 → 2 | Verified |
| **Notifications** (`/notifications`) | 0 → 0 (5 grouped tabs) | 0 → 0 | 0 → 0 | 1 → 1 | Verified |
| **Settings** (`/settings`) | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | Verified |

---

## 3. Definition of Done & Verification Evidence

| Requirement / Checklist Item | Status | Verification Evidence |
|---|---|---|
| **Fixed left sidebar across all 13 routes & viewports** | **Verified** | `s1_gate.mjs` (`task-906`) & `s6_qa_and_screenshots.mjs` (`task-1332`): across all 13 routes at `1440×900`, `sidebar.y === 0` before and after `main.scrollTop = 800`, `window.scrollY === 0`; `1280×600` internal `<nav>` scrolls (`501px > 483px`); `375×812` mobile drawer returns focus on `Escape`. |
| **Simple view default & per-page budgets met** | **Verified** | Measured DOM counts via `task-1332` (`<=4` KPIs, `<=2` charts / `1` on Overview, `<=7` table columns, `<=2` header actions, `PageHelp` + `PlainSummary` present) + Vitest page suites (`dailyPages.test.jsx`, `fraudPages.test.jsx`, `otherPages.test.jsx`). |
| **Detailed view restores every original feature** | **Verified** | Verified via `?view=detailed` in Vitest (`18` page/component assertions) and Playwright (`task-1332`): hero KPI splits, status donut, heatmaps, scatter & anomaly charts, ROC/PR curves, full tables, and report history all render open in Detailed mode. |
| **Plain-language labels & tooltips (`<=20` words)** | **Verified** | `frontend/src/utils/labels.test.js` (`4 tests`) asserts every enum in `constants.js` has a friendly label and every glossary tooltip is `<= 20` words; `documentation/glossary.md` generated directly from `labels.js`. |
| **5 core tasks reachable in <= 2 clicks from Overview** | **Verified** | `task-1332` (`CHECK 5-TASK-2-CLICKS: PASS`) navigated in 1 click from Overview to `/transactions` (Find a payment), `/payment-analytics` (See why payments fail), `/fraud-detection` (Review suspicious payments), `/investigations?case=...` (Review case), and `/reports` (Download a report). |
| **Domain, security, and RBAC rules intact** | **Verified** | `pytest tests/unit -q` (`30 passed in 52.96s` including `test_domain_rules.py`, `test_rbac_full_matrix.py`, `test_fraud_investigations.py`); Playwright (`task-1332`) verified all 4 roles (`admin`, `fraud_analyst`, `financial_analyst`, `viewer`), 401 no-leak login, read-only financial analyst guard, and analyst `Confirm as fraud` 10+ char confirmation dialog. |
| **Backend tests (`pytest`)** | **Partial** | `pytest tests/unit -q` → **`30 passed, 1 warning in 52.96s`** (`task-1337`). `pytest -q` (`task-1125`) ran 31 collected items: 30 unit tests passed, 1 integration test (`tests/integration/test_phase1_atlas.py`) errored at setup with `pymongo.errors.InvalidURI` due to unescaped password characters in local `backend/.env`. |
| **Frontend lint, unit tests, and build** | **Verified** | `task-1337`: `npx eslint src` (`0` errors), `npx vitest run` (**`6 passed (6), 23 passed (23) in 5.18s`** — prints a non-fatal upward `EPERM` lookup warning for `D:\moin\package.json`), `npm run build` (`dist/` built in `1.57s`). |
| **Accessibility (`@axe-core/playwright`) & 6 viewports** | **Verified** | `task-1332`: **0 critical or serious violations** across Sign In + all 12 workspace routes in **both** `simple` and `detailed` views (`25` scans total); zero horizontal overflow (`scrollWidth - innerWidth <= 2px`) across `1920`, `1440`, `1280`, `768`, `430`, `375` px. |
| **End-to-end Playwright suite (`acceptance.spec.js` & `simplify.spec.js`)** | **Verified (isolated runner)** | All scenarios executed end-to-end against seeded `e2e_server.py` (`9,000` txns, `155` open cases) + `frontend/dist/` via `s6_qa_and_screenshots.mjs` (`task-1332`, exit `0`). `frontend/e2e/acceptance.spec.js` and `frontend/e2e/simplify.spec.js` are updated and in sync (`npx playwright test` itself was not launched because port `8000` is currently in use on the host). |
| **Hardcoded mockup literal audit** | **Verified** | `python -m scripts.audit_hardcoded` → `OK: 0 hardcoded mockup literals found across frontend/src and backend/app.` (`task-1337`). |
| **Documentation & `screenshots/after/`** | **Verified** | Captured all 13 `screenshots/after/01-sign-in.png`–`13-settings.png` at `1440×900`; generated `documentation/glossary.md`; updated `README.md`, `documentation/demo_guide.md`, `AGENTS.md`, `docs/DECISIONS.md`, and `docs/SIMPLIFY_PROGRESS.md`. |

---

## 4. Deviations & Decisions (`docs/DECISIONS.md`)

- **`S-01` (Supersedes D-12 sidebar nav labels):** Grouped sidebar into `Start`, `Payments`, `Fraud`, `People and partners`, `Insights`, and `Advanced` with plain labels matching `PageHeader` H1s while preserving every existing route path.
- **`S-02` (Supersedes default visibility in Master Prompt §8.8):** Default view is `simple` enforcing §3 simplicity budgets; `?view=detailed` or the topbar toggle expands all detailed analytical sections without removing features.
- **`S-03` (Sign-in wording):** Sign-In UI renders `'Email or password is incorrect.'` on HTTP `401`, while the backend `POST /api/auth/login` response keeps `'Invalid email or password.'` so backend contract tests remain untouched.

---

## 5. Known Issues

1. **Local `backend/.env` Atlas `MONGODB_URI`:** Contains unescaped RFC 3986 characters in the user/password section (`InvalidURI`), blocking live Atlas runs (`check_db`, `init_db`, `seed_all`, `test_phase1_atlas.py`). Updating `backend/.env` with a percent-encoded password resolves this immediately.
2. **Sandbox `.git/index.lock` permission:** Creating `.git/index.lock` inside the workspace sandbox fails with `Permission denied`, so `git commit` per phase was not executed inside the sandbox. Changes remain clean in the working tree for commit on the host shell.
3. **Vitest Windows upward lookup warning:** Inside the sandbox, Vitest logs an `EPERM` lookup warning when probing `D:\moin\package.json` above the workspace root before completing all `6` test files (`23 passed`) cleanly.

---

## 6. Suggested Next Steps

1. Run `git status` and commit the simplification changes on the host terminal (`docs/SIMPLIFY_PROGRESS.md`, `docs/SIMPLIFY_REPORT.md`, `documentation/glossary.md`, `screenshots/after/`, and `frontend/` updates).
2. Update `backend/.env` with a percent-encoded `MONGODB_URI` password if you want to run live MongoDB Atlas integration tests (`cd backend && .\.venv\Scripts\python.exe -m pytest -q`).
3. Conduct a short usability walkthrough with target fraud and financial analysts in **Simple** view to fine-tune the `Start here` card copy and default quick-action ordering.
