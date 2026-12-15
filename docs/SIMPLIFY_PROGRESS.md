# PayGuard Simplification Progress

Last updated: 2026-12-14 20:58 IST

| Phase | Status | Gate evidence (commands → result) | Commit |
|---|---|---|---|
| **S0 — Baseline** | done | Backend `pytest tests/unit -q` → `30 passed in 54.41s`; Frontend `npm run lint` (`0` errors), `npm run test` (`6 passed`), `npm run build` (`dist/` built in `2.89s`); Captured all 13 `screenshots/before/*.png` at `1440×900`; Reproduced sidebar scroll bug on `/transactions` (`beforeBox.y=0`, after `window.scrollBy(0, 800)` → `afterBox.y=-800`, `windowScrollY=800`, `docScrollHeight=1794`); fixed pre-existing `NaN` serialization bug in `transactions` and `fraudService.getFraudAnalytics` import bug so baseline renders all 13 pages cleanly | pending (commit after S1 or S0 clean) |
| **S1 — Fixed Sidebar Shell** | done | Built `h-screen h-dvh overflow-hidden` shell in `DashboardLayout.jsx`, fixed `Sidebar.jsx` + internal `<nav>` scroll, `<main>` scroll reset on route change, mobile drawer `Esc` focus return, `shrink-0` `Topbar.jsx`, and `@media print`; Playwright S1 gate passed across all 13 routes at `1440×900` (`before/afterBox.y=0`, `window.scrollY=0`), `1280×600` (`navScrollHeight=501 > navClientHeight=483`, pinned brand & footer), and `375×812` (zero overflow, mobile Esc focus return); `npm run lint` (`0` errors) + `npm run build` (`2.82s`) | pending commit |
| **S2 — Simplification Foundations** | done | Built `utils/labels.js` (full `constants.js` enum mapping + <=20w glossary), `Term.jsx`, `ViewModeContext.jsx`, `ViewModeToggle.jsx`, `MoreDetails.jsx`, `utils/summaries.js` + `PlainSummary.jsx`, `utils/helpContent.js` + `PageHelp.jsx`, `NextStep.jsx`, grouped 6-section `Sidebar.jsx`, `StatusBadge`/`RiskBadge` plain labels, `Topbar` toggle + breadcrumbs; `eslint src` (`0` errors), Vitest (`3 files, 12 tests passed`), `vite build` clean | pending commit |
| **S3 — Daily-Use Pages** | done | Simplified Overview (`4` KPIs, `1` chart + top-5 failure list, dismissible `Start here` card, role-gated quick actions, `Needs your attention`, `<MoreDetails count={6}>`), Payments (`TransactionExplorer` w/ 4 chips, 4 filters + `More filters`, 7 columns, plain drawer summary + `<MoreDetails>`), and Why Payments Fail (`PaymentFailureIntelligence` w/ 3 KPIs, 2 sorted charts grouping tail into `Other`, top 3 `What we noticed`, `<MoreDetails count={4}>`); `eslint src` (`0` errors), Vitest (`4 files, 15 tests passed`), `vite build` (`2.47s`) | pending commit |
| **S4 — Fraud Pages** | done | Simplified Suspicious Payments (`FraudDetection`: 3 KPIs, 0 charts in Simple, risk legend, 6-col alerts table, anomaly vs probability wording, `<MoreDetails count={3}>`), Review Cases (`InvestigationCenter`: 4 queue cols, 4-step progress bar, plain 4-stage flow, `Not fraud (false alarm)` / `Confirm as fraud` w/ >=10-char dialog & 409 handling & role tooltip, `Assign to me`, `<MoreDetails count={4}>`), and Fraud Models (`MLModelLab`: `"Advanced"` banner, Active model quality summary, 4-col Simple comparison table, `<MoreDetails count={5}>`); `eslint src` (`0` errors), Vitest (`5 files, 18 tests passed`), `vite build` (`1.83s`) | pending commit |
| **S5 — Remaining 7 Pages** | done | Simplified Customers (`3` KPIs, 5 cols, `<MoreDetails count={3}>`), Merchants (`3` KPIs, 1 chart, elevated list, 5 cols, `<MoreDetails count={1}>`), Live Feed (`0` charts, 6 cols, compact summary, `<MoreDetails count={4}>`), Reports (3-step generator, 4 summary KPIs, `<MoreDetails count={4}>`), Notifications (5 grouped tabs in Simple), Settings (`Me` & `Workspace` sections, 3 plain Risk level labels + advanced `<MoreDetails count={3}>`), and Sign In (`Email or password is incorrect.`); `eslint src` (`0` errors), Vitest (`6 files, 23 tests passed`), `vite build` (`1.70s`) | pending commit |
| **S6 — Full QA & Docs** | done | `audit_hardcoded` (`0` hits), `pytest tests/unit -q` (`30 passed in 52.96s`), `eslint src` (`0` errors), `vitest run` (`6 files, 23 tests passed`), `vite build` (`1.57s`), Playwright QA (`task-1332`, exit `0`: `0` serious/critical axe issues across all 13 screens in both Simple & Detailed views, 5 core tasks `<=2` clicks, Simple budgets met across all 13 pages, fixed sidebar on all 13 routes, 6 responsive viewports, 4 RBAC roles + disposition flow), generated `documentation/glossary.md`, updated `README.md`, `demo_guide.md`, `AGENTS.md`, captured 13 `screenshots/after/*.png`, wrote `docs/SIMPLIFY_REPORT.md` | pending host commit |

## S0 Baseline Counts (1440×900, Admin)

| Page | KPIs / Tiles | Charts | Tables (Cols) | Filters / Selects | Header Actions | Total Visible Controls |
|---|---|---|---|---|---|---|
| Sign In (`/login`) | 0 | 0 | 0 | 0 | 0 | 3 buttons, 3 inputs |
| Overview (`/overview`) | 6 | 2 | 1 (5) | 0 | 3 | 6+ buttons + Topbar range |
| Transactions (`/transactions`) | 5 chips | 0 | 1 (9) | 10 | 3 | 39 buttons (incl. chips/sort/paging) |
| Payment Analytics (`/payment-analytics`) | 5 | 3 (line/heatmap/bars) | 0 | 4 | 2 | 4+ buttons |
| Fraud Detection (`/fraud-detection`) | 5 | 2 | 1 (8) | 5 | 1 | 20 buttons |
| Investigation Center (`/investigations`) | 0 | 0 | 1 (7) | 6 | 0 | queue + detail action buttons |
| Customer Intelligence (`/customers`) | 4 | 0 (bar panels) | 1 (7) | 2 | 0 | 8 buttons |
| Merchant Analytics (`/merchants`) | 5 | 2 | 1 (8) | 4 | 0 | 9 buttons |
| ML Model Lab (`/ml-lab`) | 0 | 1 | 1 (7) | 3+ | 2 | 15+ buttons/checkboxes |
| Real-Time Monitoring (`/monitoring`) | 5 tiles | 0 (empty when paused) | 0 (paused) | 2 | 2+ | speed/poll/pause/clear |
| Reports & Insights (`/reports`) | 5 report KPIs | 0 | 3 (6, 4, 6) | 4 | 3 | 7 buttons |
| Notifications (`/notifications`) | 0 | 0 | 0 | 8 tabs | 1 | 31 buttons |
| Settings (`/settings`) | 0 | 0 | 0 | 0 | 0 | 7 vertical tabs + form buttons |

## Known Issues / Notes
- Live MongoDB Atlas checks (`check_db`, `init_db`, `seed_all` on Atlas) remain blocked by unescaped characters in `backend/.env`'s existing `MONGODB_URI` password (`InvalidURI`); Playwright and screenshots run against the isolated seeded `e2e_server.py` (`InMemoryDatabase`, `9,000` synthetic rows + trained ML models).
