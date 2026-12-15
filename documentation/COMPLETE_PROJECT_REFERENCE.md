# PayGuard — Complete Project Engineering & Functional Reference

> **Platform:** PayGuard — Intelligent Payment Failure & Fraud Pattern Analytics Platform  
> **Stack:** React 19 + Vite 8 + Tailwind CSS v3.4 + Recharts + Lucide React (`frontend/`) · FastAPI + Synchronous PyMongo (`backend/`) · MongoDB Atlas / In-Memory E2E Harness · pandas / scikit-learn / XGBoost / imbalanced-learn / ReportLab (`ml/`, `data_gen/`)  
> **Locale & Timezone:** Currency INR (`₹`, `en-IN` grouping), UTC BSON storage, `Asia/Kolkata` (`IST`) display & daily/hourly bucketing.

---

## Table of Contents

1. [How PayGuard Works End-to-End](#1-how-payguard-works-end-to-end)
2. [Domain, ML & Security Rules (Invariants)](#2-domain-ml--security-rules-invariants)
3. [Roles, Permissions & Role-Based Dashboard Behaviour](#3-roles-permissions--role-based-dashboard-behaviour)
4. [Global Navigation Shell (`Sidebar`, `Topbar`, Layouts & Guards)](#4-global-navigation-shell)
5. [All 13 Pages — Detailed Flows, Buttons, Permissions & Data](#5-all-13-pages--detailed-flows-buttons-permissions--data)
6. [Complete Backend Reference (Every Module, Class, Function & Method)](#6-complete-backend-reference)
7. [Complete Frontend Reference (Contexts, Hooks, Services, Utils & Components)](#7-complete-frontend-reference)
8. [MongoDB Collections, Indexes & Validators](#8-mongodb-collections-indexes--validators)
9. [Operational Runbooks & Current Verification Status](#9-operational-runbooks--current-verification-status)

---

## 1. How PayGuard Works End-to-End

PayGuard separates **payment operational reliability** (success vs. failure rates, latency, provider outages, merchant & customer behaviour) from **fraud risk analytics** (supervised fraud probability and unsupervised anomaly detection) while routing suspicious activity into a **human-in-the-loop investigation workflow**:

1. **Data Ingestion & Generation**
   - **Synthetic Demo Seed (`app/data_gen/generator.py` & `scripts/seed_all.py`):** Deterministically creates 40 fictional Indian merchants (`MRC-101`..`MRC-140`), ~`size / 2.9` anonymized customers (`CUST-####`), devices (`DEV-XXXX-YY`), and transactions (`TXN-######`) following an IST diurnal traffic curve. Fraud (`is_fraud`) is generated *before* and *independently* of `transaction_status`.
   - **CSV Batch Upload (`POST /api/transactions/upload`):** Streams `.csv` uploads with strict byte/row limits (`MAX_UPLOAD_MB=25`, `MAX_UPLOAD_ROWS=200000`), rejects files containing forbidden columns (`card_number`, `cvv`, `pin`, `otp`, etc.), normalizes headers, deduplicates against MongoDB, writes row-level validation errors to a CSV-injection-safe downloadable error report, upserts unseen merchants, and optionally triggers scoring.
   - **Single-Event API Ingestion (`POST /api/transactions/ingest`):** Authenticated via `X-API-Key` (compared with `hmac.compare_digest` against a SHA-256 hash stored in `app_settings`), passes one JSON transaction through the validate -> insert -> score -> alert -> case pipeline.
   - **Simulated Live Telemetry (`simulator_service.py`):** A single-process daemon thread (disabled at boot by default: `SIMULATOR_AUTOSTART=false`) creates `PENDING` simulated events (`data_source="simulator"`), resolves outcomes after 1–3 seconds, scores them via active ML models, pushes `{seq, event_type, row}` entries into a 500-event ring buffer, and auto-pauses at `SIMULATOR_MAX_DOCS` (`20,000`).

2. **Server-Side Analytics (`analytics_service.py` & `insights_service.py`)**
   - Every dashboard chart, KPI, delta, heatmap, table sort, and filter executes on the backend with `timezone: "Asia/Kolkata"` bucketing and equal-length previous-period deltas (`delta_pct = null` when previous period is `0`).
   - **Success / Failure Formula (`D-03`):**
     $$\text{Success Rate} = \frac{\text{SUCCESS}}{\text{SUCCESS} + \text{FAILED}}, \qquad \text{Failure Rate} = \frac{\text{FAILED}}{\text{SUCCESS} + \text{FAILED}}$$
     `PENDING` and `FLAGGED` are excluded from denominators (shown explicitly in scope captions and status counts).
   - **Rule-Based Insights Engine (`compute_failure_insights`):** Evaluates 4 rules (IST-band failure-reason uplift, provider failure rate $\ge 2\times$ baseline, merchant failure rate above category baseline + `delta_pp`, and day-level mean + $2\sigma$ spikes) with minimum volume guards.

3. **Machine Learning Pipeline (`app/ml/*`)**
   - **Leakage-Safe Feature Parity:** `compute_single_feature_row()` in `feature_engineering.py` computes 23 prior-only behavioral features shared identically by both offline `batch_features()` and online `online_features()` (no target/status/ID/raw-geo/future fields allowed; enforced by `FORBIDDEN_FEATURES`).
   - **Training Task A — Supervised Binary Classifiers:** `Logistic Regression`, `Decision Tree`, `Random Forest`, `XGBoost`, and `K-Nearest Neighbors` (when train rows $\le 100{,}000$; `RandomUnderSampler` inside train-only `imblearn` pipeline; class weights for other estimators). Default strategy is chronological `time_based` (`60% / 15% / 25%`); validation calibrates probabilities (isotonic if $\ge 100$ positives, else sigmoid via `FrozenEstimator`) and chooses F1-optimal `decision_threshold`; metrics (Precision, Recall, F1, ROC-AUC, PR-AUC, Brier, confusion matrix, ROC/PR curves, top features) are measured strictly on the held-out test split.
   - **Training Task B — Unsupervised Anomaly Detectors:** `Isolation Forest`, `Local Outlier Factor` (`novelty=True`), and `DBSCAN` (offline PCA clustering, marked `NOT_DEPLOYABLE`). Outputs normalized `anomaly_score` (`0..1`) and `anomaly_percentile`—never presented as a fraud probability.
   - **Explainability (`explain.py`):** Uses XGBoost native `pred_contribs` grouped back to source features for per-transaction top contributing factors (`top_factors`), falling back cleanly to global feature importance for non-XGBoost models.

4. **Scoring, Alerts, Flag Holds & Investigations (`fraud_service.py` & `investigation_service.py`)**
   - Every scoring run appends separate `supervised_fraud_probability` and `unsupervised_anomaly` rows to `fraud_predictions` and refreshes the derived `transactions.latest_prediction` cache (`D-32`).
   - When `risk_score >= risk.high_min` (default `70`, `CRITICAL` at `>= 90`) or `anomaly_percentile >= 99.5`, PayGuard creates or escalates a deduplicated alert (`1:1` unique on `transaction_id` in `fraud_alerts`).
   - New alerts place an automatic `FLAGGED` risk hold on `SUCCESS`/`PENDING` transactions (preserving `status_before_flag`; `FAILED` stays `FAILED`), open an `investigation_cases` record when `severity >= cases.auto_create_min_severity`, notify subscribed roles, and log audit records.
   - Analysts (`fraud_analyst` / `admin`) transition cases through the state machine (`OPEN -> UNDER_REVIEW -> CONFIRMED_FRAUD | FALSE_POSITIVE -> CLOSED`), attach notes (`<= 200`), and supply a `>= 10`-character reason for dispositions (`FALSE_POSITIVE` restores `status_before_flag`; both write back `transactions.is_fraud` with `label_source="analyst_confirmed"` without triggering automatic retraining).

---

## 2. Domain, ML & Security Rules (Invariants)

- **No Status-to-Fraud Derivation:** `is_fraud` is never derived from `transaction_status` or `failure_reason`.
- **No Auto-Confirmation:** Models score and flag; only humans with `cases:disposition` record `CONFIRMED_FRAUD` or `FALSE_POSITIVE`.
- **Separate Quantities:** Supervised `fraud_probability` / `risk_score` (`0–100`) and unsupervised `anomaly_score` (`0–1`) / `anomaly_percentile` remain strictly separate fields and UI visualizations.
- **No Sensitive Card/Auth Data:** Full card numbers, CVV, PIN, OTP, raw passwords, plaintext tokens, API secrets, and `MONGODB_URI` are never stored, logged, or returned. Audit logs and JSON logs scrub sensitive keys (`SecretRedactionFilter` and `FORBIDDEN_AUDIT_KEY_RE`).
- **Backend RBAC Everywhere:** Every `/api` route must declare an explicit `@require_permission`, `@require_any_permission`, `@require_authenticated`, or public dependency (`test_every_api_route_declares_access_policy` fails otherwise).
- **CSV Injection Safety:** All exported cells and generated error CSVs pass `sanitize_csv_cell()` (prefixing `' ` before leading `=`, `+`, `-`, `@`, `\t`, `\r`).

---

## 3. Roles, Permissions & Role-Based Dashboard Behaviour

The single permission authority is `ROLE_PERMISSIONS` in [backend/app/security/permissions.py](file:///d:/moin/PayGuard/backend/app/security/permissions.py) (`24` total permission strings across `4` roles).

### 3.1 Full Permission Matrix

| Permission | `admin` (Admin User) | `fraud_analyst` (Priya Nair) | `financial_analyst` (Alex Morgan) | `viewer` (Viewer User) |
|---|---|---|---|---|
| `transactions:read` | Yes | Yes | Yes | No (`403`) |
| `transactions:export` | Yes | Yes | Yes | No (`403`) |
| `transactions:import` | Yes | No (`403`) | No (`403`) | No (`403`) |
| `analytics:read` | Yes | Yes | Yes | Yes |
| `customers:read` | Yes | Yes | Yes | No (`403`) |
| `fraud:read` | Yes | Yes | Yes | No (`403`) |
| `fraud:predict` | Yes | Yes | No (`403`) | No (`403`) |
| `cases:read` | Yes | Yes | Yes | No (`403`) |
| `cases:write` | Yes | Yes | No (`403`) | No (`403`) |
| `cases:disposition` | Yes | Yes | No (`403`) | No (`403`) |
| `models:read` | Yes | Yes | Yes | No (`403`) |
| `models:train` | Yes | Yes | No (`403`) | No (`403`) |
| `models:deploy` | Yes | No (`403`) | No (`403`) | No (`403`) |
| `monitoring:read` | Yes | Yes | Yes | No (`403`) |
| `monitoring:control` | Yes | Yes | No (`403`) | No (`403`) |
| `reports:read` | Yes | Yes | Yes | Yes |
| `reports:generate` | Yes | Yes | Yes | No (`403`) |
| `settings:read` | Yes | Yes | Yes | Yes |
| `settings:write` | Yes | No (`403`) | No (`403`) | No (`403`) |
| `profile:write` | Yes | Yes | Yes | Yes |
| `users:manage` | Yes | No (`403`) | No (`403`) | No (`403`) |
| `audit:read_all` | Yes | No (own only) | No (own only) | No (own only) |
| `audit:read_own` | Yes | Yes | Yes | Yes |
| `notifications:own` | Yes | Yes | Yes | Yes |

### 3.2 How Each Role Sees the Dashboard & Workspace

- **`admin` (`admin@example.com`):**
  - Sees all **11 Sidebar nav items** + Notifications + Settings (**all 7 tabs**, including **User Management & Roles**, **API Configuration**, **Risk Thresholds & ML** editable, and workspace-wide **Audit Logs**).
  - Full control across `Overview` (incl. `Export Dashboard`, `View All Transactions`, `Recent Transactions`, `Latest Fraud Alerts`), `Transactions` (`Upload CSV`, `Columns`, `Export CSV`, `Open Investigation`), `Fraud Detection` (score transactions + open cases), `Investigation Center` (assign, notes, `Confirm Fraud`/`Mark False Positive`, close/reopen), `ML Model Lab` (`Train Models` + `Deploy Selected Model`), `Live Monitoring` (`Pause/Resume`, `1x/2x`), and `Reports` (`Generate Report`).

- **`fraud_analyst` (`priya.nair@example.com`):**
  - Sees all **11 Sidebar nav items** (`Settings` shows **5 tabs** — `User Management & Roles` and `API Configuration` are hidden/forbidden; `Risk Thresholds & ML` is **read-only**; `Audit Logs` shows own actions only).
  - Can upload? **No** (`Upload CSV` hidden on `Transactions`; `403` on `/transactions/upload`). Can export transactions & alerts (`transactions:export`, `fraud:read`).
  - Full operational powers on **Fraud & Investigations**: inline `Score` (`fraud:predict`), `Investigate` (`cases:write`), `Start Review`, `Release`, `Add Investigation Note`, `Mark False Positive`, `Confirm Fraud`, `Close Case`, `Reopen Case` (`cases:disposition`).
  - On **ML Lab**: can `Train Models` (`models:train`) and `Download Results`, **cannot deploy** (`Deploy Selected Model` hidden; `403` on `/models/{id}/deploy`).
  - On **Live Monitoring**: can `Pause/Resume Monitoring` and change speed (`monitoring:control`).

- **`financial_analyst` (`alex.morgan@example.com`):**
  - Sees all **11 Sidebar nav items**, Topbar global search, Live pill, Notifications, and **5 Settings tabs** (read-only global risk settings, own audit logs).
  - Can read & export analytics, transactions, customers, merchants, fraud alerts, ML comparisons, and can **generate & export Reports** (`reports:generate`).
  - **Strict Read-Only on Operational Controls:**
    - `Transactions`: `Upload CSV` hidden; Drawer `Open Investigation Case` hidden.
    - `Fraud Detection`: Inline `Score` bar hidden; `Investigate` action replaced with read-only `Inspect`.
    - `Investigation Center`: Analyst/Priority dropdowns, `Start Review`, `Release`, and `Add Note` are hidden (`!cases:write`); **`Mark False Positive` and `Confirm Fraud` are rendered disabled** with tooltip `"Requires Fraud Analyst or Admin role"` and explanatory lock notice.
    - `ML Lab`: `Train Models` button is disabled with role tooltip; `Deploy Selected Model` is hidden.
    - `Live Monitoring`: `Pause/Resume` & `Speed` controls hidden (views simulated stream + `Clear View` only).

- **`viewer` (`viewer@example.com`):**
  - Sees only **5 Sidebar nav items**: `Overview`, `Payment Analytics`, `Merchant Analytics`, `Reports & Insights`, `Settings` (+ Topbar `Notifications`). Topbar hides global TXN search input and live simulator pill.
  - **`Overview` Dashboard Trimming (Enforced Server-Side & UI):**
    - Both backend `get_overview_analytics` and frontend omit `recent_transactions` and `latest_alerts`, hide `Export Dashboard` (`!reports:generate`), and hide `View All Transactions` (`!transactions:read`). Top Merchants and aggregate KPIs/charts still render.
  - **`Payment Analytics` & `Reports`:** `Drill-down Failed TXNs`, `Export Failure Report`, and `Generate Report` buttons are hidden; can view existing reports and download existing report CSV/PDFs (`reports:read`).
  - **Direct URL Protection:** Visiting `/transactions`, `/fraud-detection`, `/investigations`, `/customers`, `/ml-lab`, or `/monitoring` hits `RoleGate`, rendering `Access Restricted (403)` with `"Return to Overview"`.

---

## 4. Global Navigation Shell

- **`AuthLayout` ([frontend/src/layouts/AuthLayout.jsx](file:///d:/moin/PayGuard/frontend/src/layouts/AuthLayout.jsx)):** Split-screen 12-column shell supporting both `{children}` and `<Outlet />`. Left 6 columns (`lg:flex`) show the PayGuard dark pine (`#243B3A`) branding panel with truthful `"Demo environment · Synthetic INR workspace"` pill and `"Fraud scores are risk indicators, not proof"` footer; right 6 columns center the Sign-In card.
- **`DashboardLayout` ([frontend/src/layouts/DashboardLayout.jsx](file:///d:/moin/PayGuard/frontend/src/layouts/DashboardLayout.jsx)):** Includes accessible `Skip to content` link, collapsible `Sidebar` (off-canvas mobile drawer below `lg`), sticky `Topbar`, `<main id="main-content">` wrapping `<Outlet />`, and global `ToastContainer`.
- **`Sidebar` ([frontend/src/components/Sidebar.jsx](file:///d:/moin/PayGuard/frontend/src/components/Sidebar.jsx)):** Filters `NAV_ITEMS` via `useAuth().can(permission)`, includes desktop collapse/expand toggle button (`Expand sidebar` / `Collapse sidebar`), and bottom `DemoBadge` (`SYNTHETIC DEMO` indicator).
- **`Topbar` ([frontend/src/components/Topbar.jsx](file:///d:/moin/PayGuard/frontend/src/components/Topbar.jsx)):**
  - Mobile menu button (`Open navigation`)
  - Breadcrumb (`PayGuard / <Page Title>`)
  - Global TXN/Customer Search form (`transactions:read`) -> submits to `/transactions?search=...`
  - Analytics Date Range selector (`today | 7d | 30d | 90d | custom` IST popover with `Cancel` / `Apply`, rendered on `/overview`, `/payment-analytics`, `/fraud-detection`, `/customers`, `/merchants`)
  - Simulator Pill (`monitoring:read`) linking to `/monitoring` showing `SIMULATED · {rate}/min` or `PAUSED`
  - Notifications Bell linking to `/notifications` with live unread counter (`99+` cap, polled every 30s)
  - User Profile Dropdown (`My Profile`, `Account Security`, `Sign out` -> calls `POST /api/auth/logout` and clears storage)

---

## 5. All 13 Pages — Detailed Flows, Buttons, Permissions & Data

| # | Page & File | Route(s) & Gate | Purpose, Interactive Controls & Every Button |
|---|---|---|---|
| 1 | **Sign In** ([SignIn.jsx](file:///d:/moin/PayGuard/frontend/src/pages/SignIn.jsx)) | `/login` (public) | Pre-auth screen (makes zero analytics API calls). Form (`Work Email`, `Password`, `Show/Hide Password` eye button, `Remember this device` checkbox (`localStorage` vs `sessionStorage`), `Forgot password?` modal button, `Sign In` submit calling `POST /api/auth/login`). Dev-only (`import.meta.env.DEV`): Demo quick-info hint and `Test Error State` preview button. Handles `429` `Retry-After` & generic `401` `"Invalid email or password."`. |
| 2 | **Overview** ([Overview.jsx](file:///d:/moin/PayGuard/frontend/src/pages/Overview.jsx)) | `/overview` (`ProtectedRoute`, `analytics:read`) | Calls `GET /api/analytics/overview`. Buttons: `Refresh Data (IST)` (triggers `reload()`), `Export Dashboard` (`reports:generate` -> generates `MONTHLY_PAYMENT_PERFORMANCE` + downloads CSV), `View All Transactions` (`transactions:read`), `View All` / `View All Alerts`, clickable table rows -> `/transactions?txn=...` & alerts -> `/investigations?case=...`. Displays 6 KPI cards (Total Value w/ settled & failed split, Success Rate bar excluding pending/flagged, Total TXNs, Successful, Failed, Potential Fraud Alerts), Volume Over Time Recharts `LineChart`, Status Donut `PieChart`, Failure Reasons breakdown, Risk Distribution bar + Hotspots, Method Performance, and permission-trimmed `Recent Transactions` (7-col) + `Latest Fraud Alerts` + `Top Merchants`. |
| 3 | **Transaction Explorer** ([TransactionExplorer.jsx](file:///d:/moin/PayGuard/frontend/src/pages/TransactionExplorer.jsx)) | `/transactions` (`transactions:read`) | Calls `GET /api/transactions`, `/meta/filter-options`, `/transactions/{id}`, `/transactions/imports`. Buttons: `Upload CSV` (`transactions:import` -> modal with drag/file input, `data_source` select, `score_after_import` checkbox, `Start Import`, polls batch status, `Download Errors CSV` link), `Columns` popover (persists column visibility in `localStorage`), `Export CSV (N)` (`transactions:export` -> `ConfirmDialog` if `> 100k` rows), 5 clickable Status Summary chips (`Total`, `SUCCESS`, `FAILED`, `PENDING`, `FLAGGED`), `FilterBar` (`search`, merchant, method, status, risk band, source, min/max ₹ amount, `Reset Filters`), sortable paginated `DataTable`, row click / `Inspect` -> `DetailDrawer` showing full metadata, stored-timestamp timeline, prediction history, alert & `Open Investigation Case` (`cases:write`) button. |
| 4 | **Payment Failure Intelligence** ([PaymentFailureIntelligence.jsx](file:///d:/moin/PayGuard/frontend/src/pages/PaymentFailureIntelligence.jsx)) | `/payment-analytics` (`analytics:read`) | Calls `GET /api/analytics/failures`. Buttons: `Drill-down Failed TXNs` (`transactions:read` -> `/transactions?status=FAILED&...`), `Export Failure Report` (`reports:generate` -> generates & downloads `PAYMENT_FAILURE_ANALYSIS` CSV), Heatmap view toggle (`Hourly (IST)` vs `Day × Hour`), `FilterBar` (method, category, reason incl. `Unspecified`, state, `Reset Filters`), plus clickable reason/provider drill-down links. Charts: Daily failure-rate `LineChart` (highlighting mean+$2\sigma$ spikes), rule-based `Data-Driven Insights` cards (`insights_service`), 12 two-hour IST CSS heatmap (`insufficient data` below `min_cell_volume`), Payment Provider Performance (`avg latency_ms`), Failed Merchants & Category `BarChart`. |
| 5 | **Fraud Detection Intelligence** ([FraudDetection.jsx](file:///d:/moin/PayGuard/frontend/src/pages/FraudDetection.jsx)) | `/fraud-detection` & `/fraud` (`fraud:read`) | Calls `GET /api/analytics/fraud` + `/fraud/alerts`. Shows `D-27` split provenance banner & live `risk_bands` captions (`Risk Score >= high_min`). Buttons: window date range select, `Export Alerts` (`ExportButton` -> CSV), inline `Score` form (`fraud:predict` -> calls `POST /fraud/predict`), alert filters (`search`, `severity`, `status` displaying `OPEN` as `Pending Review`, `alert_source`), row click/`Inspect` -> `DetailDrawer` with `top_factors` (*statistical associations*), and `Investigate` / `{case_id}` (`cases:write` -> opens/links `/investigations?case=...`). Charts: Recharts `ScatterChart` (risk vs amount, shape + color per risk band, live threshold `ReferenceLine`s), Breakdown cards (by method & category), and Anomaly Score 10-bin `BarChart`. |
| 6 | **Investigation Center** ([InvestigationCenter.jsx](file:///d:/moin/PayGuard/frontend/src/pages/InvestigationCenter.jsx)) | `/investigations` (`cases:read`) | Polls `GET /api/investigations` every `30s` (pauses when tab hidden) + loads `GET /api/investigations/{case_id}`. Two-pane layout: left Queue (`All Open`, `Under Review`, `Critical Priority`, `All Cases`; priority/assignee/search filters; pagination); right Case Detail (header, SLA breach status, anonymized Customer & Device/Geo summaries, ML supervised + anomaly explanations). Controls & Buttons: `Assigned Analyst` select, `Priority` select, `Start Review`, `Release`, `Add Investigation Note` (`NoteForm` -> `POST /notes`, `cases:write`), **`Mark False Positive`**, **`Confirm Fraud`**, **`Close Case`**, **`Reopen Case`** (`cases:disposition` required — rendered disabled with explanatory tooltip for `financial_analyst`). Dispositions/Reopen open `ConfirmDialog` enforcing `>= 10`-char reason and handle `409 STALE_CASE_UPDATE` by auto-refreshing. |
| 7 | **Customer Intelligence** ([CustomerIntelligence.jsx](file:///d:/moin/PayGuard/frontend/src/pages/CustomerIntelligence.jsx)) | `/customers` (`customers:read`) | Calls `GET /api/analytics/customers` & `/analytics/customers/{id}`. Zero PII (anonymized `CUST-####` & coarse state/city only). 4 KPIs (`Active Customers`, `Repeated Failure Customers >=3 in 7d`, `Unusual Behaviour Patterns` using live rules, `Avg Txns/Customer`), Customer Risk Segmentation bars, Device Usage Distribution, New vs Returning split, searchable/sortable `DataTable`, and right-side/drawer `Anonymized Profile` showing account age, primary region, linked devices (+ new count), open investigation links, and recent transactions. |
| 8 | **Merchant Performance Intelligence** ([MerchantAnalytics.jsx](file:///d:/moin/PayGuard/frontend/src/pages/MerchantAnalytics.jsx)) | `/merchants` (`analytics:read`) | Calls `GET /api/analytics/merchants` & `/analytics/merchants/{id}`. Controls: search, `MerchantCategory` select, `Show elevated-failure merchants only` checkbox (`Reset Filters`), clickable `Elevated Failure Rate` KPI card toggle. 5 KPIs (`Total`, `Active`, `Merchant Value`, `Pooled Success Rate`, `Elevated Failure Count`), Recharts Comparison & Category `BarChart`s, sortable paginated `Merchant Directory & Reliability` table showing `Fraud Alert Rate` (`alerted / scored`, tooltip explanation), and merchant drill-down drawer (daily trend, failure reasons, top methods). |
| 9 | **ML Model Intelligence Lab** ([MLModelLab.jsx](file:///d:/moin/PayGuard/frontend/src/pages/MLModelLab.jsx)) | `/ml-lab` (`models:read`) | Calls `GET /api/models`, `/models/datasets`, `POST /models/train`, `/models/experiments/{id}` (`2s` polling while `QUEUED`/`RUNNING`), `GET /models/compare`, `POST /models/{id}/deploy`. Buttons: `Download Results` (CSV), `Deploy Selected Model` (`models:deploy` -> `ConfirmDialog` requiring deployment note), `Train Models` (`models:train`), model checkboxes (`Logistic Regression`, `Decision Tree`, `Random Forest`, `XGBoost`, `K-Nearest Neighbors`, `Isolation Forest`, `Local Outlier Factor`, `DBSCAN`), `Include analyst-confirmed labels` toggle, Test Strategy select (shows random-split temporal leakage warning when `stratified_cv` selected), `Supervised` / `Anomaly (Benchmark)` comparison tabs, selectable model cards (`DBSCAN` marked `OFFLINE ONLY`), 2×2 Confusion Matrix + `decision_threshold` explanation, Top Feature Importance, and Recharts `ROC` / `PR` `LineChart` toggle. |
| 10 | **Live Transaction Monitoring** ([LiveMonitoring.jsx](file:///d:/moin/PayGuard/frontend/src/pages/LiveMonitoring.jsx)) | `/monitoring` (`monitoring:read`) | Always displays `"Simulated Stream"` disclaimer (`data_source="simulator"`, `cap_reached` notice). Polls `GET /api/monitoring/stream?after_seq=` + `/api/health` on selectable `2s` or `10s` intervals, upserting incoming `events` by `transaction_id` (`reset: true` resets cursor). Buttons: `Pause Monitoring` / `Resume Monitoring` (`monitoring:control`), `Speed: 1x / 2x` select (`monitoring:control`), `Poll: 2s / 10s` select, `Clear View` (clears client table only). Shows 5-tile system/rate/alert status bar, 10-second live throughput stacked `BarChart`, Flagged Stream Events card, and live stream `DataTable`. |
| 11 | **Reports & Intelligence** ([Reports.jsx](file:///d:/moin/PayGuard/frontend/src/pages/Reports.jsx)) | `/reports` (`reports:read`) | Calls `GET /api/reports`, `/reports/{id}`, `/meta/filter-options`, `POST /reports`, `/reports/{id}/download`. Supports all 7 `ReportType` builders. Buttons: `Export CSV`, `Export PDF`, `Generate Report` (`reports:generate`), plus per-row `CSV`/`PDF` links in `Report History`. Renders simulated-data disclosure banner, computed Summary KPIs, `Key Findings & Financial Impact` (showing exact formula + retry-recovery `assumption`), `Recommended Operational Actions` (from `insights_service`, marked `"Suggested · requires human review"`), `Assumptions` list, and structured tables. |
| 12 | **Notifications Center** ([Notifications.jsx](file:///d:/moin/PayGuard/frontend/src/pages/Notifications.jsx)) | `/notifications` (all roles) | Calls `GET /api/notifications`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all` (syncing `NotificationContext` global badge). Controls & Buttons: `Mark all as read` (scoped to active tab), Category tabs (`All`, `Critical Fraud`, `Failure Spikes`, `ML Models`, `Investigations`, `Data Imports`, `Monitoring`, `System` with per-category unread counts), `Unread only` checkbox, per-item `Mark as read` button & deep-link navigation action (`NotificationItem`), and `Pagination`. |
| 13 | **Settings** ([Settings.jsx](file:///d:/moin/PayGuard/frontend/src/pages/Settings.jsx)) | `/settings` (`settings:read`) | 7 vertical tabs (`D-13`): **(1) My Profile** (`Save Profile` -> updates `full_name`), **(2) Account Security** (`Change Password` >=8 chars; enforces warning if `must_change_password`), **(3) Notification Preferences** (7 category toggles, `Save Preferences`), **(4) User Management & Roles** *(admin only)* (`Create User` form w/ temp password + `must_change_password`, user `DataTable` w/ `Activate`/`Deactivate` button, last-admin guard), **(5) Risk Thresholds & ML** (live 4-band visual preview bar, `medium_min`/`high_min`/`critical_min`, SLA hours per priority, `retry_recovery_rate`, `default_range`, `Save Global Thresholds` `settings:write` for admin; read-only for others, shows field-level `422` validation messages), **(6) API Configuration** *(admin only)* (`Demo Ingestion API Key` masked prefix/last4 + **`Rotate Key`** -> `ConfirmDialog` -> one-time plaintext reveal modal with **`Copy Key`** & **`Done`**), **(7) Audit Logs** (paginated append-only trail; workspace-wide for `admin`, own-only for other roles). |

---

## 6. Complete Backend Reference

Every module, class, function, and method present in `backend/app/` and `backend/scripts/`:

### 6.1 Application Boot, Config & Middleware
- **`backend/app/config.py`**:
  - `Settings` (`BaseSettings`): Loads `backend/.env`; `_validate_jwt_secret()` enforces persistent `JWT_SECRET` outside `development` (with ephemeral fallback warning in `development`), `model_dir_path()`, `upload_dir_path()`.
  - `get_settings()`: `@lru_cache` settings singleton.
- **`backend/app/main.py`**:
  - `lifespan(_app)`: Configures logging, runs `verify_password_hashing_works()`, creates model/upload directories, pings MongoDB (running `ensure_collections_and_indexes()` in dev), starts `simulator_manager` background thread (outside `test`), and cleans up threads/executors/MongoClient on shutdown.
  - `create_app()`: Initializes FastAPI app, disables Swagger in `production`, sets `CORSMiddleware`, registers `request_context_and_security_headers` middleware (`X-Request-ID`, `MAX_REQUEST_BODY_BYTES` 413 check, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, JSON request timing log), attaches exception handlers, and mounts all 16 routers under `/api`.

### 6.2 Database Layer (`backend/app/database/`)
- **`mongodb.py`**: `set_db_override(db)` (for tests/offline runner), `get_client()`, `get_db()`, `ping_db(db)`, `close_client()`.
- **`validators.py`**: `_ev(enum_cls)` helper + `COLLECTION_VALIDATORS` JSON-Schema dict for all 16 collections (`validationLevel="moderate"`, `validationAction="error"`).
- **`indexes.py`**: `IndexSpec` dataclass + `COLLECTION_INDEXES` + `ensure_collections_and_indexes(db)` (idempotent `create_collection` / `collMod` + `create_indexes`).

### 6.3 Security & Background Jobs (`backend/app/security/`, `backend/app/jobs/`)
- **`security/auth.py`**: `hash_password()` (bcrypt), `verify_password()`, `verify_dummy_password()` (anti-timing-enumeration on login), `verify_password_hashing_works()` (startup self-check), `create_access_token()`, `decode_access_token()`, `get_current_user()` (rejects revoked `jti`, reloads user from DB on every request, enforces `must_change_password` route restriction), `hash_api_key()`, `verify_ingest_api_key()` (SHA-256 + `hmac.compare_digest`).
- **`security/permissions.py`**: `ROLE_PERMISSIONS`, `get_permissions_for_role()`, `has_permission()`, `require_permission()`, `require_any_permission()`, `require_authenticated()`.
- **`security/rate_limit.py`**: `SlidingWindowRateLimiter` (`__init__`, `check_and_record`, `reset`), `client_ip()`, `check_login_rate_limit()`, `limit_endpoint()`.
- **`jobs/runner.py`**: `get_io_executor()` (`ThreadPoolExecutor`), `get_ml_executor()` (`ProcessPoolExecutor(max_workers=1, mp_context=spawn)`), `submit_io_job()`, `submit_ml_job()`, `shutdown_executors()`.

### 6.4 Utilities (`backend/app/utils/`)
- **`errors.py`**: Exception hierarchy (`AppError`, `ValidationAppError` 422, `UnauthenticatedError` 401, `ForbiddenError` 403, `NotFoundError` 404, `ConflictError` 409, `RateLimitedError` 429, `PayloadTooLargeError` 413), `_request_id()`, `error_payload()`, `register_exception_handlers()`.
- **`filters.py`**: `reject_nosql_operators()` (blocks `$`-prefixed injection in JSON payloads), `CommonFilters` (`to_scope_dict()`), `_validate_enum_list()`, `get_common_filters()`, `get_date_range_filters()`, `build_risk_band_condition()`, `build_transaction_match()`.
- **`ids.py`**: `format_business_id()`, `_ensure_counter_base()`, `next_id()` (atomic `$inc`), `reserve_id_range()` (bulk seed batching).
- **`timeutils.py`**: `utc_now()`, `ist_now()`, `ensure_utc()`, `to_iso_z()`, `to_ist_display()`, `parse_ist_date_bounds()` (IST day bounds, max 366 days).
- **`pagination.py`**: `parse_sort()` (strict per-endpoint whitelist), `paginated_response()`.
- **`csv_safe.py`**: `sanitize_csv_cell()`.
- **`logging.py`**: `redact_value()`, `SecretRedactionFilter.filter()`, `JsonFormatter.format()`, `configure_logging()`.
- **`serialization.py`**: `serialize_value()`, `serialize_doc()` (ObjectId -> string, UTC ISO-8601 `Z`).

### 6.5 Routes (`backend/app/routes/`)
All route modules delegate strictly to services and enforce `@require_permission` / `@require_any_permission` / `@require_authenticated` (except `health_check` and `login` explicitly marked public):
- **`health.py`:** `health_check`
- **`auth.py`:** `login`, `get_me`, `logout`, `change_password`
- **`users.py`:** `list_users`, `create_user`, `update_user`
- **`meta.py`:** `get_filter_options`
- **`transactions.py`:** `list_transactions`, `export_transactions`, `upload_transactions`, `import_transactions_sync_route`, `list_imports`, `get_import_batch`, `download_import_errors`, `ingest_transaction`, `get_transaction`
- **`analytics.py`, `customers.py`, `merchants.py`:** `overview`, `failures`, `analytics_customers` / `customers`, `analytics_customer_profile` / `customer_profile`, `analytics_merchants` / `merchants`, `analytics_merchant_detail` / `merchant_detail`, `analytics_fraud`
- **`fraud.py`:** `predict_fraud`, `list_alerts`, `export_alerts`, `get_alert`, `list_predictions`
- **`investigations.py`:** `list_cases`, `create_case`, `get_case`, `update_case`, `add_note`
- **`models.py`:** `list_models`, `get_active_models`, `list_datasets`, `list_experiments`, `get_experiment`, `train_models`, `compare_models`, `deploy_model`
- **`monitoring.py`:** `monitoring_status`, `monitoring_stream`, `pause_monitoring`, `resume_monitoring`, `set_monitoring_speed`
- **`reports.py`:** `list_reports`, `generate_report`, `get_report`, `download_report`, `export_report_csv_alias`
- **`notifications.py`:** `list_notifications`, `mark_read`, `mark_all_read`
- **`settings.py`:** `get_settings_endpoint`, `patch_settings_endpoint`, `rotate_api_key_endpoint`
- **`audit.py`:** `get_audit_logs`

### 6.6 Core Services (`backend/app/services/`)
- **`analytics_service.py`:** `_kpi()`, `_scope_payload()`, `_combine_match()`, `_summarize_window()`, `_alert_count_in_window()`, `_risk_band_for_score()`, `get_overview_analytics()`, `get_failure_analytics()`, `get_customer_analytics()`, `get_customer_profile()`, `get_merchant_analytics()`, `get_merchant_detail()`, `get_fraud_analytics()`.
- **`insights_service.py`:** `compute_failure_insights()` (4 rule checks, min-volume guarded, evidence & drill-down links).
- **`transaction_service.py`:** `build_explorer_query()`, `list_transactions()`, `get_transaction_detail()` (stored-timestamp timeline only), `export_transactions_csv()` (cap 100k), `ingest_single_transaction()`, `import_transactions_csv_sync()`.
- **`import_service.py`:** `_normalize_header()`, `_sanitize_filename()`, `_parse_bool()`, `_parse_timestamp_to_utc()`, `validate_csv_headers()` (forbidden PII/card header check), `stage_csv_upload()` (streaming size limit), `process_staged_csv()`, `enqueue_csv_upload()`, `list_import_batches()`, `get_import_batch()`, `get_import_errors_csv()`.
- **`fraud_service.py`:** `_create_or_escalate_alert_and_case()` (unique alert dedupe + escalation + `FLAGGED` hold + auto-case), `persist_prediction_outputs()` (append-only predictions + `latest_prediction` cache), `score_transaction_by_id()`, `_build_alert_filter()`, `list_alerts()`, `get_alert_detail()`, `export_alerts_csv()`.
- **`investigation_service.py`:** `_priority_from_severity()`, `ensure_case_for_alert()`, `create_case()` (supports manual alert creation), `list_cases()`, `get_case_detail()`, `update_case()` (state machine + optimistic `expected_updated_at` 409 check + `cases:disposition` check + `FALSE_POSITIVE` restore + label write-back), `add_case_note()` (bounded <= 200).
- **`model_service.py`:** `list_models_overview()`, `get_active_models()`, `compare_models()`, `compare_models_csv()`, `list_experiments()`, `get_experiment()`, `list_selectable_datasets()`.
- **`simulator_service.py`:** `SimulatorManager` singleton (`__init__`, `get_state`, `start_background_thread`, `stop_background_thread`, `pause`, `resume`, `set_speed`, `_push_event`, `generate_tick`, `resolve_pending`, `get_stream`, `_run_loop`).
- **`notification_service.py`:** `notify()` (idempotent per-recipient `dedupe_key`, respects `notification_prefs`), `evaluate_failure_spike()` (60s scheduler + cooldown), `list_notifications()`, `mark_notification_read()` (404 on cross-user), `mark_all_notifications_read()`.
- **`report_service.py`:** `_resolve_report_filters()`, `_compute_common_findings()` (computed exposure, confirmed value, retry-recovery scenario assumption), `_build_report_payload()` (7 report types), `_render_csv_report()`, `_render_pdf_report()` (ReportLab w/ simulated banner & disclaimer footer), `generate_report()`, `list_reports()`, `get_report()`, `download_report_bytes()`.
- **`settings_service.py`:** `ensure_default_settings()`, `validate_settings_candidate()` (`0 < medium_min < high_min < critical_min <= 100`), `_strip_api_key_secret()`, `get_settings_for_user()`, `update_settings()`, `rotate_api_key()`.
- **`user_service.py`:** `_public_user()`, `authenticate_user()`, `logout_user()`, `change_password()`, `list_users()`, `create_user()`, `update_user()` (last-admin protection), `seed_default_users()`.
- **`audit_service.py`:** `mask_email()`, `sanitize_summary()`, `log_audit()` (append-only), `list_audit_logs()`.

### 6.7 Data Generator, ML Pipeline & CLI Scripts (`backend/app/data_gen/`, `backend/app/ml/`, `backend/scripts/`)
- **`data_gen/generator.py` & `profiles.py`:** `_pick_diurnal_ist_time()`, `_compute_status_and_reason()`, `_latency_ms()`, `generate_demo_transactions()`, `self_check_demo()` (includes no-shortcut PR-AUC < 0.10 test), `dataset_fingerprint()`.
- **`ml/feature_engineering.py`:** `_to_utc()`, `_extract_state()`, `compute_single_feature_row()`, `batch_features()`, `online_features()`, `assert_feature_bundle_safe()`.
- **`ml/preprocessing.py`:** `build_preprocessor()` (train-only `ColumnTransformer`: median imputation + scaling for LR/KNN + `OneHotEncoder(handle_unknown="ignore")`).
- **`ml/train.py`:** `load_training_dataframe()`, `_split_dataframe()` (`time_based`, `time_cv`, `stratified_cv`), `_build_supervised_estimator()`, `_train_single_supervised()`, `_train_single_anomaly()`, `execute_training_experiment()`, `train_logistic_regression()`, `start_experiment_async()`.
- **`ml/evaluate.py`:** `find_optimal_threshold()`, `_downsample_curve()`, `compute_supervised_metrics()`, `compute_anomaly_benchmark()`, `_group_transformed_importance()`, `extract_feature_importance()`.
- **`ml/explain.py`:** `explain_prediction()` (XGBoost `pred_contribs` + global fallback).
- **`ml/model_registry.py`:** `clear_bundle_cache()`, `_next_model_version()`, `register_model_artifact()`, `load_model_bundle()` (SHA-256 integrity verification), `deploy_model()`.
- **`ml/predict.py`:** `map_risk_level()`, `score_with_bundles()`, `predict_transaction()`.
- **CLI Scripts (`backend/scripts/*.py`):** `check_db.py`, `init_db.py`, `generate_demo_data.py`, `seed_all.py`, `train_model.py`, `purge_simulated.py`, `rebuild_latest_predictions.py`, `generate_secret.py`, `audit_hardcoded.py`.

---

## 7. Complete Frontend Reference

### 7.1 Contexts & Hooks
- **`AuthContext.jsx`:** `AuthProvider`, `useAuth()` (`login()`, `logout()`, `refreshUser`, `can`, `user`, `permissions`, `flags`, `loading`). Listens to `payguard:unauthenticated` window events.
- **`FilterContext.jsx`:** `FilterProvider`, `useFilters()` (URL-backed `range`, `dateFrom`, `dateTo`, `rangeQuery`, `filters`, `toQueryParams()`, `setDateRange()`, `setFilter()`, `jumpToDataRange()`, cached `/meta/filter-options`).
- **`NotificationContext.jsx`:** `NotificationProvider`, `useNotificationBadge()`, `useNotifications()` (30s background unread polling when tab is visible).
- **`ToastContext.jsx`:** `ToastProvider`, `useToast()` (`push()`, `addToast()`, `dismiss()`).
- **Hooks:** `useApi` (auto `AbortController` cleanup), `useDebounce` (`300ms` search debounce), `usePermissions` (`can`, `canAny`), `usePolling` (visibility-aware interval).

### 7.2 API Services & Utilities
- **12 Service Files (`frontend/src/services/`):** `api.js` (Axios instance, JWT header injection, `ERR_CANCELED` pass-through, normalized errors), `authService.js`, `transactionService.js`, `analyticsService.js`, `fraudService.js`, `investigationService.js`, `modelService.js`, `monitoringService.js`, `reportService.js`, `notificationService.js`, `settingsService.js`, `userService.js`.
- **Utilities (`frontend/src/utils/`):**
  - `format.js`: `formatINR`, `formatINRCompact` (`₹4.86 Cr`, `L`, `K`), `formatNumber`, `formatPercent`, `formatDelta`, `formatIST`, `formatISTTimeOnly`, `formatRelative`.
  - `risk.js`: `getRiskBand`, `getRiskBandLabels` (reads live `app_settings.risk`).
  - `constants.js`: 1:1 parity with `backend/app/schemas/enums.py` (tested by `test_enum_and_theme_parity.py`).
  - `chartColors.js`: `CHART_COLORS` + `RISK_COLOR_MAP`.
  - `csv.js`: `saveBlobDownload()`.
  - `icons.js`: `ICONS` centralized Lucide React map.

### 7.3 All 25 Shared Components (`frontend/src/components/`)
- Layout & Headers: `Sidebar`, `Topbar`, `PageHeader`, `Tabs`, `DemoBadge`, `ScopeNote`
- Data Display: `KpiCard`, `ChartCard`, `DataTable` (w/ `aria-sort` & shimmer loading rows), `Pagination`, `Money`, `IstTime`, `StatusBadge` (non-color-only icon + text), `RiskBadge`, `ProgressBar`, `NotificationItem`
- Feedback & Overlays: `LoadingState` (PayGuard animated radar-shield + shimmer skeletons), `EmptyState` (w/ optional `Jump to data range`), `ErrorState` (w/ `Retry`), `ToastContainer`, `ConfirmDialog` (w/ optional min-length required reason), `DetailDrawer` (`Esc` + focus return)
- Inputs & Actions: `FilterBar` (`Reset Filters`), `ExportButton`, `NoteForm`

---

## 8. MongoDB Collections, Indexes & Validators

16 collections provisioned by [backend/scripts/init_db.py](file:///d:/moin/PayGuard/backend/scripts/init_db.py) (`COLLECTION_VALIDATORS` + `COLLECTION_INDEXES`):
1. `users` (`email` UNIQUE, `role`)
2. `transactions` (`transaction_id` UNIQUE + 11 compound time/filter/score indexes including `(latest_prediction.risk_score, transaction_time)`)
3. `fraud_predictions` (append-only, `(transaction_id, predicted_at desc)`, `(model_id, predicted_at)`, `risk_score`)
4. `fraud_alerts` (`alert_id` UNIQUE, `transaction_id` UNIQUE, `(status, created_at desc)`, `(severity, created_at desc)`, `assigned_to`)
5. `investigation_cases` (`case_id` UNIQUE, `alert_id` UNIQUE, `(status, priority, created_at)`, `assigned_analyst_id`)
6. `model_metrics` (`(experiment_id, model_name)` UNIQUE, `(model_family, created_at desc)`)
7. `model_registry` (`model_id` UNIQUE, `(model_name, version)` UNIQUE, `status`)
8. `experiments` (`experiment_id` UNIQUE, `created_at desc`)
9. `notifications` (`notification_id` UNIQUE, `(recipient_user_id, is_read, created_at desc)`, `(recipient_user_id, dedupe_key)` UNIQUE)
10. `reports` (`report_id` UNIQUE, `generated_at desc`)
11. `audit_logs` (append-only, `created_at desc`, `(actor_user_id, created_at desc)`, `(entity_type, entity_id)`)
12. `app_settings` (singleton `_id: "global"`)
13. `merchants` (`merchant_id` UNIQUE, `category`)
14. `import_batches` (`batch_id` UNIQUE)
15. `revoked_tokens` (`jti` UNIQUE, `expires_at` TTL `expireAfterSeconds=0`)
16. `counters` (`_id`, atomic `seq`)

---

## 9. Operational Runbooks & Current Verification Status

- **Run Offline Seeded Demo (Immediate — No Atlas Fix Required):**
  - Terminal 1: `cd d:\moin\PayGuard\backend`, set `SEED_PASSWORD_*`, run `.\.venv\Scripts\python.exe tests\e2e_server.py` (in-memory database with fast $O(1)$ unique index lookups, seeded with 9,000 rows & 8 ML models).
  - Terminal 2: `cd d:\moin\PayGuard\frontend`, run `npm run dev`, open `http://localhost:5173`.
- **Run Against MongoDB Atlas:** Percent-encode any special characters in `backend/.env`'s `MONGODB_URI` password, then run `check_db`, `init_db`, `seed_all`, `uvicorn app.main:app --host 127.0.0.1 --port 8000`, and `npm run dev`.
- **Latest Verified Checks:**
  - Frontend: `eslint src` (`0` errors) and `vite build` (`dist/` compiled in `22.92s`) after layout, icon, cancel, and shimmer-loading updates; `vitest run` (`6 passed` across `format.test.js` & `components.test.jsx`).
  - Backend: `pytest tests/unit/test_phase1.py tests/unit/test_transactions.py tests/unit/test_fraud_investigations.py -q` (`13 passed in 38.85s` after `conftest.py` optimization); full 30-test unit suite previously passed (`30 passed`); `audit_hardcoded` passed (`0` hits).
  - **Open Remaining Items:** Full Playwright E2E/axe/responsive suite (`npm run test:e2e`), `ruff`/`black` formatting cleanup, `pip-audit`/`npm audit`, Jupyter notebooks (`01`–`06`), automated screenshot generation (`scripts/capture_screenshots.mjs`), Atlas `check_db`/`init_db`/`seed_all`/`explain` verification (blocked on `.env` URI encoding), and final `docs/FINAL_REPORT.md`.
