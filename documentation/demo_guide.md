# PayGuard Demonstration & Operations Guide

> **Note:** PayGuard is a synthetic-data analytics and ML workflow workbench (`synthetic_demo` and `simulator` streams). No real bank, payment gateway, or personal customer credentials are integrated.

## Quick start for new users

PayGuard opens in **Simple** view by default so any team member can finish everyday tasks in two clicks or fewer from **Overview**:

1. **Find a payment:** Click **Find a payment** on Overview (or open **Payments** in the left bar), type a payment, customer, or merchant ID, and click any row to see what happened and its risk indicator.
2. **Understand why payments fail:** Click **See why payments fail** on Overview (or **Why Payments Fail**) to check the top sorted reasons and automatic rule-based insights.
3. **See which payments look suspicious:** Click **Review suspicious payments** on Overview (or **Suspicious Payments**) to view flagged payments. Risk scores (0–100) and unusual-behaviour scores (0–1) are warning signs, not proof of fraud.
4. **Review a case and record a decision (analysts only):** Click any case under **Needs your attention** on Overview (or open **Review Cases**), follow **1. What happened → 2. Why it was flagged → 3. Your decision**, and enter a 10+ character reason to record **Not fraud (false alarm)** or **Confirm as fraud**.
5. **Download a report:** Click **Download report** in the Overview header, or open **Reports**, pick a report and time period, and click **Generate report** then **Download CSV** or **Download PDF**.

Want all extra technical charts, hidden table columns, ROC/PR curves, or ML training controls? Click **Detailed** in the top bar (or click **Show more details** on any page) — and click the **?** button beside any page title for a plain guide.

## 1. Starting the Application

### Option A — With MongoDB Atlas
1. Set a valid URL-encoded `MONGODB_URI`, `MONGODB_DATABASE=payguard_db`, and `MONGODB_TEST_DATABASE=payguard_db_test` in `backend/.env`.
2. Verify connectivity and initialize collections, validators, and indexes:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m scripts.check_db
   .\.venv\Scripts\python.exe -m scripts.init_db
   .\.venv\Scripts\python.exe -m scripts.seed_all
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
   *(If `SEED_PASSWORD_*` variables in `backend/.env` are unset, `seed_all` generates strong random passwords and prints them once to stdout.)*
3. Start the frontend:
   ```powershell
   cd frontend
   npm run dev
   ```
4. Open `http://localhost:5173`.

### Option B — Local In-Memory E2E Demo Server (No Atlas Required)
If running without network/Atlas access, start the deterministic in-memory seeded server (used by Playwright and screenshot capture):
```powershell
cd backend
$env:SEED_PASSWORD_ADMIN = "ChooseYourOwnPass!1"
$env:SEED_PASSWORD_FRAUD_ANALYST = "ChooseYourOwnPass!1"
$env:SEED_PASSWORD_FINANCIAL_ANALYST = "ChooseYourOwnPass!1"
$env:SEED_PASSWORD_VIEWER = "ChooseYourOwnPass!1"
.\.venv\Scripts\python.exe tests\e2e_server.py
```

## 2. Seeded Roles & Accounts (Appendix C)
- **Admin:** `admin@example.com` (full system access, model deploy, user management, API key rotation, global settings)
- **Fraud Analyst:** `priya.nair@example.com` (fraud scoring, case dispositions `CONFIRMED_FRAUD`/`FALSE_POSITIVE`, ML training, simulator control)
- **Financial Analyst:** `alex.morgan@example.com` (BI analytics, transaction export, read-only on fraud alerts & cases, report generation)
- **Viewer:** `viewer@example.com` (Overview aggregate KPIs, Failure Analytics, Merchant Analytics, read-only Reports, own Profile/Audit)

## 3. Walkthrough of the 14 Core Scenarios

1. **Sign In & Security Boundaries:** Verify `/overview` redirects unauthenticated requests to `/login`. Attempt invalid login -> generic `"Invalid email or password."` error without pre-auth data queries. Sign in as `admin@example.com`.
2. **Overview Dashboard:** Confirm live KPI cards, previous-period deltas, IST buckets, and the visible `SYNTHETIC DEMO` / `PAUSED` topbar pills. Switch ranges (`Today`, `7 Days`, `30 Days`) and watch URL state & charts update.
3. **Transaction Explorer & CSV Import:** Filter by status (`FAILED`) or search `TXN-`, click any row to view its stored-timestamp timeline and prediction history drawer. Test `Import CSV` with `dataset/sample/invalid_rows_demo.csv` and download the validation error report.
4. **Payment Failure Intelligence:** Inspect daily trend spike markers, rule-based `Data-Driven Insights`, 12 two-hour IST heatmap (`min_cell_volume` guarded), and `Demo NetBank Direct` outage visibility. Drill down from a failure reason into Transactions.
5. **On-Demand Fraud Scoring:** On `/fraud`, verify thresholds reflect Settings (`Risk Score >= 70`), inspect the sampled Risk-vs-Amount scatter & Anomaly histogram, and score a transaction inline.
6. **Alert -> Investigation Escalation:** Open an alert drawer to inspect `top_factors` (*statistical associations, not causes*) and click `Investigate`.
7. **Analyst Note & Disposition (`fraud_analyst`):** Switch to `priya.nair@example.com` (notice `alex.morgan@example.com` sees disposition buttons disabled). In `/investigations`, start review, post a note, click `Confirm Fraud`, enter a `>= 10`-character justification -> verify `CONFIRMED_FRAUD` persists and writes `is_fraud=true` (`analyst_confirmed`).
8. **Audit Trail Verification:** In `/settings -> Audit Logs`, confirm login, disposition, and configuration events appear append-only with no secrets.
9. **Customer & Merchant Intelligence:** Open `/customers` (anonymized IDs only) and `/merchants` (elevated-failure merchants & alert rates), opening detail drawers for each.
10. **ML Model Lab:** Inspect measured test-split metrics across Logistic Regression, Decision Tree, Random Forest, XGBoost, KNN, Isolation Forest, LOF, and DBSCAN (`OFFLINE ONLY`). Toggle `Stratified CV` to view the leakage warning, run an experiment, poll to completion, and deploy a `READY` model.
11. **Live Monitoring Simulator:** On `/monitoring`, note the `Simulated Stream` disclosure, resume monitoring, toggle `2x`, watch rows upsert live, then pause and `Clear View`.
12. **Reports & Exports:** On `/reports`, generate `PAYMENT_FAILURE_ANALYSIS`, verify the simulated-data banner, retry-recovery assumption, and human-review label on recommended actions; export both CSV and PDF.
13. **Notifications Center:** Filter notifications by category/unread, click `Mark as read`, and watch the topbar badge decrement immediately.
14. **Settings & Ingestion Key:** Update `high_min` with live band preview (testing invalid `high_min >= critical_min` triggers field-level 422 errors), rotate the `Demo Ingestion API Key` (`ConfirmDialog` + one-time reveal modal), and inspect the updated Audit Logs.
