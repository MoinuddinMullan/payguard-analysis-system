# PayGuard Simplification Pass 2 Progress

| Phase | Status | Key Verification & Evidence |
|---|---|---|
| R0 Baseline | `done` | `eslint` 0 errors · `vitest` 6 files / 23 passed (Windows sandbox `EPERM D:\moin\package.json` teardown exit 1) · `vite build` 15.96s · `pytest tests/unit -q` 30 passed · `audit_hardcoded` 0 hits · 13 `screenshots/before2/` captured · R0 baseline scan completed across all 13 routes × 4 roles (132 total Simple-view jargon hits across admin routes). |
| R1 Sidebar & shell | `done` | Already working via `DashboardLayout` (`h-dvh overflow-hidden`, `main overflow-y-auto`) and `index.css` `@media print`. Verified in Playwright across BOTH `vite dev` and `vite preview`, all 12 auth routes × `simple` & `detailed`, and 4 viewports (`1440×900`, `1280×600`, `768×1024`, `375×812`) with `0` failures (`asideY: 0`, `winY: 0`, `navScrollable: true`, `horizOverflow: false`). Expanded permanent regression test in `frontend/e2e/simplify.spec.js`. |
| R2 Labels & jargon lint | `done` | Extended `labels.js`, added `formatFriendlyTime`/`formatFriendlyDate`/`formatFriendlyRef` in `format.js`, added `CopyRef.jsx`, created `utils/jargon.js`, regenerated `documentation/glossary.md`, updated `summaries.js` and Simple-view pages. `npx eslint src` 0 errors · `npx vitest run` 7 files / 26 passed · Playwright 13 routes × 4 roles scan (`r2_jargon_audit.mjs`): `0` banned jargon issues (`[]`). |
| R3 Navigation & Home | `done` | Regrouped `Sidebar.jsx` into `Everyday` + collapsed `More tools` (persisted `payguard.moreToolsOpen`); matched all page H1s to sidebar labels; upgraded `Overview.jsx` (`Home`) with computed health status banner, 3 KPIs, role-gated task cards (locked cards show plain tooltip reasons), and 1 header CTA; created skippable once-per-user `WelcomeTour.jsx` (re-openable from `?` in `PageHelp`); added plain disabled tooltips across restricted buttons; verified `eslint` 0 errors and `vitest` 7 files / 26 passed. |
| R4 Tighter page budgets | `done` | Enforced §7 Simple-view limits across all 13 pages: Home (`3` KPIs, `1` chart, `1` button), Payments (`3` chips, `5` cols, `10` rows/page, `Search` CTA), Why payments fail (`2` KPIs, `1` chart w/ `Other` grouping & `How to read this`, `1` button), Suspicious payments (`3` KPIs, `5` cols, `Review now` CTA), Review cases (`3` cols, 3-step guide, plain confirm reason), Customers (`2` KPIs, `4` cols), Merchants (`2` KPIs, `1` chart, `4` cols), Fraud detection quality (`0` tables/charts/KPIs, `2` plain sentences + `Based on demo data.`), Live demo feed (`5` cols, `Start/Pause` CTA), Reports (`1` button `Download`), Notifications (`3` tabs: `Needs action`, `Updates`, `Everything`). `npx eslint src` 0 errors · `npx vitest run` 7 files / 26 passed. |
| R5 Settings, errors & help | `done` | Updated `Settings.jsx` (`My account` + `Workspace`, `"How careful should PayGuard be?"` + `Relaxed`/`Balanced`/`Strict` presets saved via existing `PUT /api/settings` & documented as `S-04`, `"Connect another system"`, `"Activity history"`, raw numbers tucked under `More options`); plain errors in `SignIn.jsx`; rewrote all 12 `helpContent.js` entries at age-12 level; verified `0` jargon hits across `PAGE_HELP`, `GLOSSARY`, and `summaries`; `eslint` 0 errors · `vitest` 7 files / 26 passed. |
| R6 Full QA & report | `done` | `eslint` 0 errors · `vite build` 2.54s · `vitest` 7 files / 26 passed (sandbox `EPERM D:\moin\package.json` teardown exit 1) · Playwright `12 passed (3.9m)` across `acceptance.spec.js` (8/8 incl. `@axe-core` `0` critical/serious across 13 screens × Simple & Full details + 6 viewports `1920..375`) & `simplify.spec.js` (4/4: 5 core 2-click tasks, §7 DOM budgets, fixed sidebar + welcome tour + `0`-hit jargon lint across `13 routes × 4 roles`, Beginner 6-task role flow `<= 3 clicks`) · `audit_hardcoded` 0 hits · `pytest tests/unit -q` 30 passed (`backend/` untouched) · `screenshots/after2/` (13 PNGs) captured · `docs/SIMPLIFY2_REPORT.md` written. |

## R0 Baseline Counts & Jargon Hits (Simple View, Admin)

| Page | Route | KPIs | Charts | Tables | Max Cols | Header Btns | Jargon Hits (Admin Simple) | Banned Terms Found |
|---|---|---|---|---|---|---|---|---|
| Sign In | `/login` | 0 | 0 | 0 | 0 | 0 | 0 | — |
| Home (`Overview`) | `/overview` | 4 | 1 | 0 | 0 | 2 | 4 | `ist`, `raw_id` |
| Payments | `/transactions` | 0 | 0 | 1 | 7 | 2 | 53 | `ist`, `raw_id`, `threshold` |
| Why Payments Fail | `/payment-analytics` | 3 | 2 | 0 | 0 | 2 | 5 | `ist`, `threshold` |
| Suspicious Payments | `/fraud-detection` | 3 | 0 | 1 | 6 | 2 | 19 | `ist`, `raw_enum`, `raw_id` |
| Review Cases | `/investigations` | 0 | 0 | 1 | 4 | 0 | 22 | `raw_id`, `ist` |
| Customers | `/customers` | 3 | 0 | 1 | 5 | 0 | 26 | `ist`, `raw_id` |
| Merchants | `/merchants` | 3 | 1 | 1 | 5 | 0 | 1 | `ist` |
| Fraud Models | `/ml-lab` | 0 | 0 | 1 | 4 | 2 | 2 | `anomaly`, `split` |
| Live Feed | `/monitoring` | 0 | 0 | 0 | 0 | 2 | 1 | `ist` |
| Reports | `/reports` | 0 | 0 | 0 | 0 | 2 | 1 | `ist` |
| Notifications | `/notifications` | 0 | 0 | 0 | 0 | 1 | 19 | `raw_id` |
| Settings | `/settings` | 0 | 0 | 0 | 0 | 0 | 0 | — |
