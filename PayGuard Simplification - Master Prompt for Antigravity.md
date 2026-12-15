# PayGuard Simplification — Master Prompt for Antigravity

*Version 1.0 · Written 14 Dec 2026 · Companion to PayGuard\_Antigravity\_Master\_Prompt.md and AGENTS.md*

## Kick-off message (paste into the agent chat)

```text
Read AGENTS.md, docs/PROGRESS.md, then this file completely. This is a SIMPLIFICATION pass on the finished PayGuard app, not a rebuild. Keep the current look, every route, every permission and every API. Work phase by phase (S0 to S6), record evidence in docs/SIMPLIFY_PROGRESS.md, commit after each green gate, and never claim something works that you have not run. Start with S0, then do S1 (the fixed sidebar) before anything else.
```

---

## 0. Mission

PayGuard has the right ideas but shows too much at once: many pages, many charts, technical words, and dense tables. Your job is to make it **easy for any user, including someone who has never seen a fraud or payments tool, to finish their task in a few clicks**.

Do this by **changing presentation, not the product**:

- Show the answer first, in plain words, then the proof.
- Show only what the user needs by default; keep everything else one click away.
- Replace jargon with everyday labels (with a tooltip for the technical term).
- Fix the layout bug: the left navigation must stay fixed while the right side scrolls.

The five tasks every user must be able to do quickly (each reachable in 2 clicks or fewer from Overview):

1. Find a specific payment.
2. Understand why payments are failing.
3. See which payments look suspicious.
4. Review a case and record a decision (analysts only).
5. Download a report.

## 1. Guardrails — what must NOT change

- Keep the visual identity: Stitch tokens in tailwind.config.js, fonts, card style, colours, icons (Lucide). Do not redesign.
- Keep all 13 pages, all URLs/routes, query-string deep links, the backend API contracts (changes must be additive only), the database, the ML pipeline, RBAC and audit logging.
- Keep every domain and security rule in AGENTS.md. In particular, plain language must never become misleading:
  - Never say a payment is fraud unless a human disposition says so. Use 'to double-check', 'flagged for review', 'looks unusual'.
  - Never call the anomaly score a probability. Never describe model importance as a cause.
  - Demo/simulated labels, scope notes and 'risk scores are indicators, not proof' stay visible in both views. Make them compact (one line or a chip), never remove them.
  - Success rate formula stays SUCCESS ÷ (SUCCESS + FAILED); say 'pending and on-hold payments are not counted' in the tooltip.
- No hard-coded numbers. Plain-English summaries are templates filled from API data (Appendix D audit must still pass).
- Exports (CSV/PDF) keep their technical column names so analysis stays stable. Only on-screen labels change.
- No new heavy dependencies. No tour library, no UI kit. Use the existing Tailwind + React + Recharts.
- Where this file conflicts with the earlier master prompt (D-12 nav labels, the default-visibility parts of §8.8), this file wins. Record each such change in docs/DECISIONS.md. Everything else in the earlier prompt still applies.

## 2. Fix first: fixed left sidebar (Phase S1)

**Problem:** the whole document scrolls, so the sidebar scrolls away with the page. **Required behaviour:** the sidebar never moves; only the right-hand content area scrolls.

**Implementation (frontend/src/layouts/DashboardLayout.jsx and components/Sidebar.jsx):**

- Root wrapper: `flex h-dvh overflow-hidden` (use `h-screen` as a fallback). Do not use `min-h-screen`.
- Sidebar (desktop, lg and up): `h-dvh shrink-0 flex flex-col`, width 250 px (68 px collapsed, existing React state).
  - Brand block: pinned at the top.
  - Nav list: `flex-1 min-h-0 overflow-y-auto overscroll-contain` so it scrolls inside itself only if the window is very short.
  - Footer (Demo badge, collapse button): pinned at the bottom.
- Right column: `flex min-w-0 flex-1 flex-col h-dvh`. Topbar is `shrink-0`. `<main id='main-content'>` is `flex-1 min-h-0 overflow-y-auto overscroll-contain`. This is the only vertical scroller.
- Mobile (below lg): sidebar stays an off-canvas drawer (fixed overlay, focus trap, Esc closes, closes on navigation). The same main-scrolls layout applies.
- Side effects to handle:
  - On every route change, scroll `main` to the top (window scroll restoration no longer applies). Keep the Skip to content link working.
  - Search the codebase for `window.scrollTo`, `window.scrollY`, `document.documentElement` scroll logic and IntersectionObserver roots, and switch them to the main container.
  - Sticky table headers and the DetailDrawer must still work inside the new scroller.
  - Add `@media print { html, body, main { overflow: visible; height: auto } }`.

**Gate (Playwright):**

- At 1440×900 on /transactions: scroll `main` down 800 px. The sidebar's bounding box top stays 0 and unchanged, `window.scrollY` is 0, and the last nav item is still visible.
- At 1280×600: the nav list scrolls internally while the brand and footer stay pinned.
- At 375 px: no horizontal page scroll; the drawer opens and closes; focus returns to the menu button.
- Repeat the first check on all 13 routes.

## 3. Simplicity budgets (apply to the Simple view)

| Element | Limit per page |
| --- | --- |
| KPI cards | 4 maximum (3 preferred) |
| Visible charts | 2 maximum (Overview may show 1 chart + 1 ranked list) |
| Table columns | 7 maximum |
| Visible filters | 4 maximum; the rest under 'More filters' |
| Primary buttons in the page header | 2 maximum |
| Page subtitle | 1 sentence |
| Every page must have | a one-line purpose, a plain-English summary sentence, and one obvious next action |

Writing rules: short sentences (under 20 words), everyday words, buttons start with a verb ('Download report', 'Review case'), no abbreviations in titles or KPI labels, no jargon without a tooltip.

Add `data-kpi`, `data-chart` and `data-testid` attributes so tests can count visible elements per page.

## 4. Simple and Detailed view

This keeps every feature while making the first impression calm.

- Add `ViewModeContext` with `simple` (default for every role) and `detailed`. Persist in localStorage under `payguard.viewMode` (wrap in try/catch). Allow `?view=detailed` in the URL to override.
- Add a small segmented control **Simple | Detailed** in the Topbar (and in the user menu on mobile).
- Add a `MoreDetails` component. In Simple view it is collapsed with the label 'Show more details' and an item count. In Detailed view it is open. It is keyboard accessible and remembers nothing per section.
- Detailed view restores today's full page, so nothing is lost. Anything hidden in Simple view must be reachable in one click.
- Always visible in both views: Demo/Simulated chip, the one-line scope note, and the 'risk indicator, not proof' note next to scores.

## 5. Plain-language layer

Create **one** source of truth: `frontend/src/utils/labels.js`, plus a `Term` component (dotted underline, tooltip of 20 words or fewer, keyboard focusable). Add a unit test that fails if any enum value in `constants.js` has no friendly label. Do not scatter label strings across pages.

### 5.1 Sidebar (grouped with small caption headings, hidden when collapsed or when a group is empty for the role)

| Group | Item (new label) | Was | Route (unchanged) |
| --- | --- | --- | --- |
| Start | Overview | Overview | /overview |
| Payments | Payments | Transactions | /transactions |
| Payments | Why Payments Fail | Payment Analytics | /payment-analytics |
| Payments | Live Feed | Real-Time Monitoring | /monitoring |
| Fraud | Suspicious Payments | Fraud Detection | /fraud-detection |
| Fraud | Review Cases | Investigation Center | /investigations |
| People and partners | Customers | Customer Intelligence | /customers |
| People and partners | Merchants | Merchant Analytics | /merchants |
| Insights | Reports | Reports & Insights | /reports |
| Advanced | Fraud Models (small 'Advanced' tag) | ML Model Lab | /ml-lab |
| Advanced | Settings | Settings | /settings |

Use a plain H1 for each page that matches the sidebar label.

### 5.2 Glossary (implement exactly; tooltip text in the right column)

| Technical term | Friendly label | Tooltip idea |
| --- | --- | --- |
| Success Rate | Payments that went through | Successful ÷ (successful + failed). Pending and on-hold payments are not counted. |
| Failure Rate | Payments that failed | Failed ÷ (successful + failed). |
| Potential Fraud Alerts | Payments to double-check | Flagged by the system. Not confirmed fraud. |
| Confirmed Fraud Cases | Fraud confirmed by an analyst | Only counts decisions made by a person. |
| FLAGGED | On hold for review | Held until an analyst decides. |
| PENDING | In progress | Waiting for a final result. |
| Risk Score | Risk level (0–100) | A warning sign, not proof. |
| Low / Medium / High / Critical | Looks normal / Worth a glance / Review soon / Review now | Cut-offs come from Settings. |
| Anomaly score | Unusual-behaviour score (0–1) | How different a payment is from normal. Not a fraud probability. |
| Top contributing factors | What stood out | Patterns in the data, not proven causes. |
| Elevated Failure Rate | Failing more than usual | Above its category average by the set margin. |
| Fraud Alert Rate | Share of payments double-checked | Alerts ÷ scored payments. Not confirmed fraud. |
| Hourly Failure Heatmap | When payments fail | Darker cells mean more failures in that 2-hour window (IST). |
| Provider Performance | Which payment partner fails most | Fictional demo providers. |
| Mark False Positive | Not fraud (false alarm) | Restores the payment's earlier status. |
| Confirm Fraud | Confirm as fraud | Saves your decision and a label. Does not retrain models. |
| Precision | Alerts that are right | Of the payments flagged, how many were truly fraud. |
| Recall | Fraud caught | Of all fraud, how much was flagged. |
| F1 | Balance of right alerts and caught fraud | Combines the two scores above. |
| ROC-AUC | Ranking quality | How well riskier payments rank above safer ones. |
| PR-AUC | Fraud-finding quality (main score) | Best single score when fraud is rare. |
| Brier score | Probability accuracy | Lower is better. |
| Confusion matrix | Right and wrong calls | Counts of correct and incorrect flags. |
| Decision threshold | Decision cut-off | The score above which the model says 'fraud'. |
| Test strategy: time-based | Train on older payments, test on newer | Avoids peeking at the future. |

Failure reasons: NETWORK\_ERROR → Network problem · TIMEOUT → Took too long · INSUFFICIENT\_FUNDS → Not enough balance · BANK\_SERVER\_ERROR → Bank system error · LIMIT\_EXCEEDED → Limit exceeded · INVALID\_DETAILS → Wrong details entered · null → Reason not provided.

## 6. Page-by-page (Simple view)

Open each page's current component and the Stitch HTML before editing. Keep the layout and look. Only reorder, rename and collapse.

| Page | Simple view shows | Behind 'Show more details' |
| --- | --- | --- |
| **Sign In** | Unchanged. Make the error text plain: 'Email or password is incorrect.' | — |
| **Overview** | Plain summary sentence. Quick-action tiles (Find a payment, See why payments fail, Review suspicious payments, Download a report), shown only for permitted roles. 4 KPI cards: Money processed, Payments that went through, Failed payments, Payments to double-check. One trend chart. Top 5 reasons payments fail. 'Needs your attention' list (max 3: open cases, biggest failure pattern, new high-risk alerts). First-visit 'Start here' card (3 steps, dismissible, persisted). | Status donut, risk distribution, hotspots, method performance, recent transactions, latest alerts, top merchants, value split. |
| **Payments** | Search box plus Status, Time period, Amount filters. Table: Payment ID, Time, Merchant, Amount, Status, Risk, Inspect. Status chips: All, Went through, Failed, On hold. Export stays visible. Drawer opens with a one-sentence summary, then Timeline and Risk check. | Customer, method, risk, source filters (More filters). Pending chip. Column picker. Drawer: IDs, device, prediction history. |
| **Why Payments Fail** | Plain summary. 3 KPIs: Failed payments, Failure rate, Money lost to failures. Failure trend line. Top reasons as sorted bars. 'What we noticed': at most 3 insight cards with a link to the matching payments. | When payments fail heatmap, partner table, method/category/merchant charts, extra filters. |
| **Suspicious Payments** | Plain summary. 3 KPIs: To review, High risk, Waiting for review. The alerts queue as the main table with a Risk level badge and one button (Review or View). A small legend explaining Low to Critical. Score box for analysts. | Scatter plot, breakdowns, anomaly histogram, average risk, confirmed-fraud KPI, model/source filters, in-sample note. |
| **Review Cases** | Queue with Case, Amount, Priority, Status. Case view in this order: What happened → Why it was flagged → Your decision → Notes. A 4-step progress bar (Assigned, In review, Decision, Closed). Two clear decision buttons and 'Assign to me'. Keep the confirm dialog and the 10-character reason. | Customer and device summaries, full timeline, model/version, priority editor, extra queue filters. Financial analysts see decisions disabled with the existing tooltip, worded plainly. |
| **Customers** | 3 KPIs: Active customers, With repeated failures, With unusual activity. Risk segmentation. Customer table: ID, Payments, Value, Failed, Risk. | Device mix, new vs returning, devices and average columns, profile details. |
| **Merchants** | 3 KPIs: Merchants, Active, Went-through rate. 'Failing more than usual' highlight list. One comparison chart. Table: Merchant, Category, Payments, Went through %, Share double-checked. | Category chart, volume ranking, average ticket, merchant drill-down trends. |
| **Live Feed** | Simulated banner, Pause/Resume, one status line, stream table: ID, Amount, Merchant, Status, Risk, Time. | Speed and poll selects, throughput chart, flagged events card, system tiles. |
| **Reports** | Three steps: 1 Choose a report (friendly names with one-line descriptions), 2 Choose a period, 3 Generate. Then summary, Key findings, Recommended actions, Download buttons. | Merchant/method filters, assumptions list, long tables, report history. |
| **Notifications** | Tabs: All, Fraud, Failures, Models, More (rest). Plain titles. Keep deep links and Mark all as read. | — |
| **Settings** | Two groups: **Me** (Profile, Password, Notifications) and **Workspace** for admins (Risk levels, Team, Connection key, Activity log). Risk levels shows three numbers plus the live preview bar, with labels like 'Flag a payment as High risk at score ≥'. | SLA hours, failure-spike rules, unusual-behaviour rules, report assumption, anomaly alert options as 'Advanced settings'. |
| **Fraud Models (Advanced)** | Banner: 'Advanced. You do not need this page for daily work.' Card 'Active model' with a plain quality sentence built from measured values (for example, 'On demo data it caught X of every 100 fraud cases; Y in 100 alerts were right'). Comparison table with three scores: Fraud caught, Alerts that are right, Fraud-finding quality. Train button with defaults pre-selected. | ROC/PR curves, confusion matrix, features, anomaly benchmark, hyper-parameters, dataset, strategy and label options (the 'Customize' panel). Deploy stays admin-only. |

If a model's measured quality is weak (as on current synthetic metrics), say so plainly. Do not soften it.

## 7. Shared building blocks (build in Phase S2)

- `utils/labels.js`, `Term`, `ViewModeContext`, `ViewModeToggle`, `MoreDetails`.
- `PlainSummary`: sentences built from templates in `utils/summaries.js`, filled from API values. Null-safe (show a neutral sentence when data is missing). No causal wording ('coincided with', not 'caused by'). Unit-tested with fixtures.
- `PageHelp`: a '?' button in PageHeader opening a popover with three parts: What is this page for? · What can I do here? · Words used on this page. Content in `utils/helpContent.js`.
- `NextStep` callout: one suggested action at the end of a section (for example, 'See the 12 payments that failed for this reason').
- `PageHeader` updated: H1, one-line purpose, `PageHelp`, at most 2 primary buttons.
- Empty and error states in plain words with a next step ('No payments in this period. Try a longer period.' with Jump to data range). Show the request ID only in a small 'Details' line.
- Confirm dialogs in plain words, keeping the required reason where it exists today.

## 8. Charts and numbers

- Chart titles are questions or plain answers ('When do payments fail?'), with a one-sentence subtitle. Rename legends and axes with friendly labels.
- At most 6 categories per chart; group the rest into 'Other'. Sort bars. Use horizontal bars for long labels. No dual axes, no 3D. Label values directly where possible.
- Keep colour tokens. Status and risk still use text plus icon, never colour only. Keep 'View as table' and aria summaries.
- Tooltips use friendly labels and formatted INR/IST values.
- KPI card anatomy: plain label, one big value, one short meaning line, and change shown in words ('2.1 points better than the previous 30 days'). Use the inverted tone for bad-when-up metrics.
- Use compact money (₹4.86 Cr, ₹34.8 L) in cards and full values in tables and tooltips.

## 9. Phases and gates

Track everything in `docs/SIMPLIFY_PROGRESS.md` (same table style as PROGRESS.md). Do not start a phase until the previous gate passes.

| Phase | Do | Gate |
| --- | --- | --- |
| **S0 Baseline** | Run the current gates (`pytest -q`, `npm run check`) and record results. Screenshot all 13 pages at 1440×900 into screenshots/before/. For each page, count visible KPIs, charts, filters, table columns and buttons into a before/after table. Reproduce the sidebar scroll bug and note the cause. | Baseline recorded. Existing tests green, or known failures listed. |
| **S1 Shell fix** | Section 2 in full. | Sidebar Playwright checks pass on all 13 routes. `npm run check` is green. |
| **S2 Foundations** | Section 5 and 7: labels, Term, view mode, MoreDetails, PlainSummary, PageHelp, grouped sidebar with new labels. | Vitest: label coverage for every enum, view-mode persistence, summary templates with null data. |
| **S3 Daily-use pages** | Overview, Payments, Why Payments Fail. | Per-page budgets met in Simple view. Detailed view still shows today's content. Existing page tests updated and green. |
| **S4 Fraud pages** | Suspicious Payments, Review Cases, Fraud Models. | Same as S3, plus: decision flow unchanged (reason, 409 handling, role gating), and anomaly vs probability wording checked. |
| **S5 Remaining pages** | Customers, Merchants, Live Feed, Reports, Notifications, Settings, Sign In wording. | Budgets met on all 13 pages. |
| **S6 QA and docs** | See below. | All items below pass. |

**S6 checklist**

- `pytest -q` and `npm run check` green (backend should be untouched).
- Playwright: the 14 acceptance scenarios still pass. A new spec confirms each of the 5 key tasks takes 2 clicks or fewer from Overview. Another spec confirms the Simple budgets via the data attributes, and that Detailed view shows the extra sections.
- axe: zero serious or critical issues on all 13 pages in both views.
- Responsive check at 1920, 1440, 1280, 768, 430 and 375 px with no horizontal page scroll.
- `scripts/audit_hardcoded` still reports zero hits.
- Role check: viewer, financial analyst, fraud analyst and admin each see only what they are allowed to, in both views.
- Update README, documentation/demo\_guide.md (add a 'Quick start for new users' section), a new documentation/glossary.md generated from labels.js, and a short 'Simplification' section in AGENTS.md pointing to this file.
- Capture after-screenshots into screenshots/after/ and the before/after table.

## 10. Definition of done and final report

Done means:

- [ ] The sidebar never moves while content scrolls (all routes, all viewports).
- [ ] Simple view is the default and meets every budget in Section 3.
- [ ] Detailed view restores every original feature (nothing removed).
- [ ] All on-screen jargon replaced by labels.js terms, with tooltips for the rest.
- [ ] Every page has a purpose line, a plain summary, help and one clear next action.
- [ ] The 5 key tasks are reachable in 2 clicks or fewer.
- [ ] All domain, security and RBAC rules still hold. No new hard-coded values.
- [ ] Tests, axe and responsive checks pass, with evidence.

Write `docs/SIMPLIFY_REPORT.md` with: a summary, the before/after element-count table per page, evidence for each checklist item (command and result, marked verified, partial or not done), deviations from this file, known issues, and suggested next steps (for example, user testing with real analysts). Never mark an item verified because the code exists. Mark it verified because you ran it.
