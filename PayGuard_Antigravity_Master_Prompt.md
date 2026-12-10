# PayGuard — Master Build Prompt for Antigravity

> **Audience:** you, the autonomous coding agent (lead engineer + data/ML engineer + QA) working inside the Antigravity IDE.
> **Goal:** build the complete PayGuard application — backend, database, ML pipeline, frontend (all 13 screens), tests and documentation — from the two source artifacts already in this workspace.
> **Prompt version:** 1.0 · **Written for date:** 2026-12-09 · **Currency/locale:** INR, India (IST display, UTC storage)

---

## Kick-off message (the human pastes this into the agent chat)

```text
Read AGENTS.md, then read PayGuard_Antigravity_Master_Prompt.md completely, then read the
requirements file PayGuard_Project_Requirements.md completely. Do not write code until all three
are read. Then execute the master prompt phase by phase starting at Phase 0. Work autonomously;
stop only for the blockers listed in §0.5. Keep docs/PROGRESS.md current after every phase so you
can resume after a context reset. Report honestly: never claim something works that you have not run.
```

## Table of contents

| § | Topic |
|---|---|
| 0 | Mission, source-of-truth order, operating protocol |
| 1 | Non-negotiable rules |
| 2 | Resolved decisions (where spec, mockups and reality disagree) |
| 3 | Pre-flight, environment and `.env` handling |
| 4 | Repository structure |
| 5 | MongoDB design: collections, validators, indexes, IDs |
| 6 | Backend: conventions, auth/RBAC, endpoints, services, workflows |
| 7 | Data generator and ML pipeline |
| 8 | Frontend: design-system port, shell, shared components, 13 page specs |
| 9 | Phased execution plan with verification gates |
| 10 | Testing matrix |
| 11 | Security checklist |
| 12 | Documentation and demo deliverables |
| 13 | Definition of Done and the final report |
| A–D | Appendices: icon map, permission matrix, seed-data spec, mockup literals to purge |

---

## 0. Mission, source-of-truth order, operating protocol

### 0.1 Mission

Build **PayGuard — Intelligent Payment Failure & Fraud Pattern Analytics Platform**: a secure, data-driven, working application whose analytics and ML outputs can be explained and verified. Reproducing the screens is not the goal; a **working application behind them** is. Nothing on a screen may be a hardcoded stand-in for data that should come from MongoDB or a trained model (spec §24).

### 0.2 Inputs already in the workspace (locate them first)

| Artifact | Find it by | Role |
|---|---|---|
| Requirements spec | glob `**/*PayGuard*Requirements*.md` | **Functional source of truth**: behaviour, data, API, ML, security, tests, DoD |
| 13 Stitch HTML screens | glob `**/payguard_sign_in.html` (siblings are in the same folder; may be nested one level, e.g. `PayGuard/PayGuard/`) | **Visual source of truth**: layout, spacing, copy, colours, component look |
| This file | — | Execution plan + concrete decisions + gates |

The 13 screens: `payguard_sign_in`, `payment_intelligence_overview`, `transaction_explorer`, `payment_failure_intelligence`, `fraud_detection_intelligence`, `investigation_center`, `customer_intelligence`, `merchant_performance_intelligence`, `ml_model_intelligence_lab`, `live_transaction_monitoring`, `reports_intelligence`, `notifications_center`, `settings` (all `.html`).

**Reference convention:** `§n` means a section of **this file**; `spec §n` means a section of the requirements document.

### 0.3 Precedence when sources disagree (apply top-down)

1. **Spec §1.3 (Domain Rules) and spec §15 (Security & Privacy)** — absolute. Nothing overrides them.
2. **§2 Resolved decisions in this file** — override the raw spec text and the mockups for the items listed there.
3. **Requirements spec** — for behaviour, data model, API contract, ML method, tests.
4. **Stitch HTML** — for look, layout, copy and interaction feel only. Its numbers, names and claims are *illustrative* (spec §16) and are not facts.
5. Anything still unspecified: choose the simplest conventional option, and record it in `docs/DECISIONS.md` (one line: decision, reason, alternative rejected).

### 0.4 Operating protocol

1. **Read before you code.** Read this file, the spec and `AGENTS.md` in full. For each page you build, *open its actual Stitch HTML file* and read it; do not rely on the summaries below alone.
2. **Work in phases (§9).** Each phase ends with a **gate**: concrete commands/outcomes you must actually run and observe. A phase is not done until its gate passes. Do not start phase N+1 with a failing gate N, unless the failure is recorded under "Known issues" with a reason and a plan.
3. **Keep `docs/PROGRESS.md` current.** After each phase: phase status, what was verified (commands + one-line results), open issues, next step. This file is your memory across context resets. **At the start of any new session, read `AGENTS.md`, this file's TOC, and `docs/PROGRESS.md`, then resume from the first incomplete phase.**
4. **Commit after each green gate** (`git init` if needed; conventional messages like `feat(backend): auth and RBAC`; one commit per phase minimum). Never push unless the human configured a remote and asked for it. Never commit `.env`, model binaries that exceed 50 MB, raw datasets, or `uploads/`.
5. **Vertical slices.** Within a phase, deliver backend endpoint → test → frontend page wiring together, so every screen is connected to real data as soon as its API exists.
6. **Evidence over assertion.** "Done" means you ran the thing and saw it work (test output, a real HTTP response, a browser screenshot). In `PROGRESS.md` record the evidence, not just the claim.
7. **Don't fake it.** No placeholder metrics, no hardcoded KPIs, no "TODO: connect later" on a shipped screen. If something truly cannot be completed, say so in the final report (§13) and label the UI honestly.
8. **Use the available tools well.** Use a terminal for installs/tests/seeding. If a browser tool is available, use it to compare your React pages against the Stitch HTML at the viewports in §8.9; otherwise use Playwright screenshots. If the IDE produces plan/task/walkthrough artifacts, keep them consistent with `docs/PROGRESS.md`.

### 0.5 The only reasons to pause and ask the human

- `backend/.env` is missing, lacks `MONGODB_URI`, or Atlas authentication/network fails after two diagnostic attempts (§3.3).
- An action would **destroy existing data** in a non-test database (see §3.4 — requires explicit confirmation).
- A third-party credential, paid service, or dataset-licence decision is needed (e.g., downloading a Kaggle dataset).
- Two requirements genuinely contradict and §0.3 does not resolve it.

Everything else: decide, record in `docs/DECISIONS.md`, continue.

---

## 1. Non-negotiable rules

These restate spec §1.3 and spec §15 with the reasons, so you can apply them in situations the spec doesn't mention.

**Domain integrity**
1. **A failed payment is not fraud; a successful payment is not legitimate.** Reliability analytics and fraud analytics are separate pipelines. `is_fraud` is never computed from, copied from, or inferred from `transaction_status` or `failure_reason`. *(If it were, every "fraud model" would just learn the status column.)*
2. **Fraud scores are risk indicators, not verdicts.** A prediction can create an *alert*; only an authorized human can record `CONFIRMED_FRAUD`. A model never auto-confirms fraud.
3. **Supervised fraud probability and unsupervised anomaly score are different quantities.** Store them in separate fields, show them separately, never label an anomaly score as a probability.
4. **No leakage.** Features use only information available at the prediction timestamp. Preprocessing is fit on the training split only. Resampling (SMOTE etc.) happens inside the training pipeline only.
5. **Every number on screen has a provenance**: a MongoDB aggregation, a stored experiment result, or a clearly labelled demo/simulated value. Synthetic and simulated data must be **visibly labelled** (badge in the topbar/sidebar and in reports).
6. **Do not present simulation as integration.** The monitor is a simulator (or polling feed) and is labelled so. There is no real bank/UPI/gateway connection, and no real company is shown as a data source (§2 D-02).

**Security & privacy**
7. Never store or log: full card numbers, CVV, PIN, OTP, passwords, tokens, API secrets. Store only password **hashes**.
8. **Backend enforces authorization on every protected route.** Hiding a button is cosmetic.
9. Secrets live only in environment variables loaded by the backend. Nothing secret goes in the frontend (`VITE_*` is public). **Never print, log, echo or commit `MONGODB_URI`.**
10. Anonymized IDs only for customers/devices; coarse location only (state/city); no unnecessary personal data in customer views.
11. Audit-log every important action (§6.7). Audit entries are append-only.
12. Treat all uploads and query parameters as hostile: validate, whitelist, escape (§11).

**Engineering**
13. Server-side pagination, filtering and aggregation. Never ship the whole transactions collection to the browser.
14. All thresholds/limits are configuration (env or `app_settings`), not magic numbers in code.
15. Long jobs (model training, large imports) never block a request thread for long: run them as background jobs with pollable status.

---

## 2. Resolved decisions

The mockups and spec disagree with each other in places, and the mockups contain claims that would be false in a real build. These decisions settle them. If you disagree with one, record the reason in `docs/DECISIONS.md` and do not silently deviate.

| ID | Topic | Decision | Why |
|---|---|---|---|
| D-01 | ID formats | Canonical (mockup style): `TXN-######`, `CUST-####`, `MRC-###`, `DEV-XXXX-YY` (4 hex + 2–3 letter region), `CASE-####` (start 4001), `ALT-#####` (start 50001), `EXP-####`, `MDL-####`, `RPT-####`, `IMP-####`, `NTF-#####`. Generate sequential ones through the `counters` collection (§5.3). Validators accept these patterns. | Spec examples (`PG-TXN-100001`, `CUS-1001`, `MER-2001`) are samples; the visible screens must stay consistent across pages (spec §16). |
| D-02 | Provider / bank names | Use **fictional** names only: `DemoPay Core`, `Demo UPI Switch`, `Demo NetBank Direct`, `Demo Wallet Hub`, `Demo Card Network`; bank field `Demo Bank`. **Remove** every real brand from copy: RazorpayX, NPCI, HDFC, "Tier-1 UPI handles". | Showing real companies with fabricated failure rates is misleading and implies a real integration (spec §3.2). |
| D-03 | Success/failure rate | Use the **spec formula**: success = SUCCESS ÷ (SUCCESS + FAILED); PENDING and FLAGGED excluded; label the scope ("excludes pending & flagged"). The mockup's 94.24% divides by *all* transactions (134,620/142,850) — do not copy that arithmetic. | Spec §11.1. |
| D-04 | Risk bands | Bands come from `app_settings.risk` (never hardcode): `medium_min=40`, `high_min=70`, `critical_min=90`; Low = below medium. Settings labels map: **"High-Risk Flag Threshold" = `high_min`** (also the default alert-creation threshold), **"Critical Escalation Threshold" = `critical_min`**; add a third field "Medium band starts at". Validate `0 < medium_min < high_min < critical_min ≤ 100`. All text like "Risk Score ≥ 80", "High (70–89)" is rendered from the live settings. | Mockups show three inconsistent values (≥80, 70–89, 70→75). Spec: thresholds must be configurable. |
| D-05 | Test strategy | Default = **time-based split** (train earliest → validation → test latest). Keep the mockup option "Stratified 80/20 + 5-Fold CV" selectable but marked *"random split — may leak temporal patterns"*. Add "Time-based expanding-window CV". | Spec §12.4. |
| D-06 | Target / labels | DB field is `is_fraud` (+ `label_source`). The UI target label reads `is_fraud (binary)`. The mockup's "Confirmed Fraud Cases" KPI counts **analyst dispositions only** (`investigation_cases.disposition = CONFIRMED_FRAUD`), never generator labels. | Two different concepts: ground-truth training label vs. human case outcome. |
| D-07 | Icons | Mockups use Material Symbols; the spec says Lucide React. **Use Lucide** (Appendix A mapping). Do not load the Material Symbols font. | Spec §4. |
| D-08 | Styling | Tailwind CSS **v3.4.x** (+ `@tailwindcss/forms`, `@tailwindcss/container-queries`) so the mockups' `tailwind.config` ports verbatim. Language: **JavaScript (JSX)** to match the spec's file tree. | Avoids v4 config rewrite; the CDN call in the mockups is `plugins=forms,container-queries`. |
| D-09 | Sign-in claims | Remove: "SOC2 Type II · ISO 27001", "99.98% SLA", "Risk Models 8 Active", "p95 Latency 18 ms", the 94.24% hero stat. Replace the hero panel with truthful static copy plus a "Demo environment" note. The pre-login page calls **no** data API. "Test Error State" and the "Demo Analyst" hint exist only when `import.meta.env.DEV`. | False compliance claims; no pre-auth data leak. |
| D-10 | Report narratives | "₹1.12 Cr recoverable", "46% recoverable", "₹34.8 Lakh prevented", "19 intercepted" are mockup inventions. Compute every finding from data with a documented formula (§6.6). Scenario estimates show their **assumption** (e.g., retry recovery rate, configurable, default 30%, labelled "assumption, not a measurement"). Do not use the word "prevented" unless a stored field supports it. Recommended actions are **rule-generated suggestions with evidence**, marked "requires human review". | Spec §16 and spec §24. |
| D-11 | Live pill & system status | The topbar pill reads `SIMULATED · {n}/min` while the simulator runs, `PAUSED` when not. "System Status" comes from `GET /api/health` (DB ping, simulator state), not a hardcoded 99.98%. | Honest status. |
| D-12 | Nav vs titles | Sidebar labels (from the mockups): Overview, Transactions, Payment Analytics, Fraud Detection, Investigation Center, Customer Intelligence, Merchant Analytics, ML Model Lab, Real-Time Monitoring, Reports & Insights, Settings. Page H1s keep the longer titles. Notifications is the topbar bell (badge = unread count). Route table in §8.5. | Matches the HTML. |
| D-13 | Settings tabs | The mockup's left nav has 7 anchors but designs only 4 sections. Build the 4 designed sections **and** minimal versions (same visual language) of *Account Security* (change password), *Notification Preferences* (per-category toggles), *User Management & Roles* (admin-only list/create/edit/deactivate, set temp password with `must_change_password`). | Spec needs user management; avoids dead links. |
| D-14 | API key card | "FastAPI Production Webhook Key `pg_live_…`" becomes **"Demo Ingestion API Key"**: functional, stored only as a hash (+ prefix + last4), shown in full **once** on rotate, used for `POST /api/transactions/ingest`. Admin-only. Labelled "not connected to any real payment gateway". | Spec §5 Page 13 + §3.2; avoids a decorative control. |
| D-15 | Roles | Keys: `admin`, `fraud_analyst`, `financial_analyst`, `viewer`. Permission matrix in Appendix B. The mockup's user **Alex Morgan is a `financial_analyst`** (read-only on cases/ML deploy). Seed one user per role. | Spec §6; avoids a financial analyst confirming fraud. |
| D-16 | Status display labels | Alert `OPEN` → "Pending Review"; case `OPEN` with an assignee → shown as "Assigned" (derived, **not** a stored status). Case priorities: `P1 CRITICAL`, `P2 HIGH`, `P3 MEDIUM`, `P4 LOW`. | Mockup copy vs. spec statuses. |
| D-17 | Card details | The mockup shows `Credit Card · ••4812`. **Do not store or show card digits.** Show method + provider. | Spec §7.3 and spec §15. |
| D-18 | Merchants | Add a small `merchants` master collection (needed for "Total vs Active Merchants"). Categories exactly: `E-Commerce`, `Grocery`, `Travel`, `Food Delivery`, `Electronics`. Featured seeds: MRC-101 UrbanCart (E-Commerce), MRC-102 QuickMart (Grocery), MRC-104 TravelNest (Travel), MRC-106 FoodSquare (Food Delivery), MRC-108 TechHub (Electronics); the remaining merchants use **invented** names that don't resemble real brands. | Mockup + spec §16. |
| D-19 | Demo dataset size | Default seed = **30,000 transactions over 60 days** (`--size`, `--days`, `--seed 42`, `--end-date` default = today IST); `--size full` = 142,850. Warn that MongoDB Atlas free tier (M0) holds 512 MB. | Fast, repeatable, fits free tier. |
| D-20 | Anomaly alerts | Supervised alerts: `risk_score ≥ high_min`. Anomaly alerts (optional, on by default): anomaly score at/above the configured percentile (`anomaly_alert_percentile`, default 99.5) → `alert_source="anomaly"`, severity MEDIUM max, never shows a probability. One alert per transaction (unique index); a later higher-severity rescore *updates* it. | Spec §12.1/§8.3. |
| D-21 | Simulator | Off at start (`SIMULATOR_AUTOSTART=false`). Writes transactions with `data_source="simulator"`. Hard cap `SIMULATOR_MAX_DOCS` (default 20,000) — auto-pauses and notifies when reached. Single-process only (document it). | Protects the free-tier DB; honest labelling. |
| D-22 | Token storage | Short-lived access JWT in the JSON body; frontend keeps it in memory + `sessionStorage` (or `localStorage` if "Remember this device"). Logout revokes the token's `jti` server-side. Note the XSS trade-off in `docs/architecture.md` and list httpOnly-cookie hardening as a future step. | Simple, spec-compliant, documented. |
| D-23 | Time | Store UTC; display IST (`Asia/Kolkata`); bucket "day"/"hour" in IST in aggregations (`$dateToString` with `timezone`). | Spec §8.2; heatmap says IST. |
| D-24 | Explanations | Per-prediction "contributing factors" from XGBoost native `pred_contribs` (no SHAP dependency required); other models use global importance (permutation or `feature_importances_`/coefficients). UI wording: "Model contributing factors (associations, not causes)". | Spec §12.6. |
| D-25 | Label write-back | Confirming fraud / marking false positive sets `transactions.is_fraud` + `label_source="analyst_confirmed"` and is audited. **No automatic retraining.** Training can opt-in to these labels; document the selection-bias caveat (only alerted transactions get reviewed). | Mockup says "feeds ML retraining labels". |
| D-26 | FLAGGED status | `FLAGGED` = a risk hold PayGuard applies when a supervised alert is created on a `SUCCESS` or `PENDING` transaction (`status_before_flag` stored). False-positive disposition restores the previous status; confirmed fraud keeps FLAGGED. A `FAILED` transaction stays `FAILED` (it can still carry an alert). `transaction_status` is **never** a model feature. | Gives the 4-status model in the spec a defined meaning. |
| D-27 | Scored-history disclosure | The seed trains on the earliest part of history and then scores *all* seeded rows. Each prediction records `eval_split` (`train`/`validation`/`test`/`post_training`). Evaluation metrics come **only** from the held-out test split. The Fraud page shows an info note that history before the training cut-off is in-sample. | Honest metrics. |
| D-28 | Number formats | `Intl` `en-IN` grouping (₹1,18,400); compact helper → `₹48.62 Cr`, `₹34.8 L`, `₹2.5 K`; percentages 1–2 dp; `tabular-nums` in tables. Missing data renders `—`, never `0`, `NaN`, `Infinity` (previous-period 0 → delta `null`). | Matches mockup + robustness. |
| D-29 | Latency field | Provider "Latency 210ms" needs data: add optional synthetic `latency_ms` to transactions (generator-supplied, flagged synthetic). Show provider latency only if present. | Not in spec schema; shown in mockup. |
| D-30 | Heatmap | Failure heatmap = 12 two-hour IST buckets (as in the mockup) with a toggle to day-of-week × bucket. Cell = failure rate, tooltip shows failed/total; cells with total below `min_cell_volume` render as "insufficient data". | Spec §5 Page 4. |
| D-31 | Logging in failed | `auth.login_failed` audit entries store a masked email and no password. Generic error to the user: "Invalid email or password." Same message for inactive accounts. | Spec §5 Page 1. |
| D-32 | Risk on the transaction | Spec §8.3 keeps predictions separate from the transaction record — keep that: `fraud_predictions` is the append-only source of truth. Add only a small **derived cache** `transactions.latest_prediction` so the Explorer can filter/sort by risk and the tables can show a score without a join; it is rebuilt from `fraud_predictions` by a script and never edited by hand. | Query performance without violating the spec's intent. |


---

## 3. Pre-flight, environment and `.env` handling

### 3.1 What the human has already done / must do (verify, don't assume)

- Created `backend/.env` containing at least `MONGODB_URI` (MongoDB Atlas SRV string). If their `.env` is at the repo root instead, copy it to `backend/.env` (keep the original) and make sure **both** are git-ignored.
- In Atlas: the DB user has **readWrite on `payguard_db` and `payguard_db_test` only** (least privilege), and **Network Access** allows the developer's current IP. A password containing `@ : / ? # %` must be percent-encoded in the URI.
- Installed: Python 3.11+ (3.12 acceptable if every pinned package installs), Node.js LTS + npm, Git. Optional: MongoDB Compass, Postman.

### 3.2 Your pre-flight (Phase 0)

1. Locate the spec and the 13 HTML files (§0.2). **Copy** (don't edit) the HTML into `design-reference/stitch/` and the spec into `documentation/`. Never modify the originals' content.
2. Print tool versions (`python --version`, `node -v`, `npm -v`, `git --version`). Create `backend/.venv`.
3. Create `.gitignore` (`.env`, `.env.*` except `.env.example`, `.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `.pytest_cache/`, `uploads/*` except `.gitkeep`, `models/*.joblib`, `dataset/raw/`, `*.log`, `.ipynb_checkpoints/`).
4. Verify `backend/.env` exists and `MONGODB_URI` is non-empty **without printing it** (print only `present`/`missing`). If missing → pause (§0.5).
5. Create `backend/.env.example` and `frontend/.env.example` (§3.5).

### 3.3 Database connectivity check (`backend/scripts/check_db.py`)

Connect with a short `serverSelectionTimeoutMS` (5000), run `ping`, then print **only**: cluster host (masked to first label), database name, server version, and `OK`. Never print the URI or credentials. On failure, diagnose in this order and report which applies — (1) auth error → URI user/password or percent-encoding; (2) `ServerSelectionTimeoutError` → Atlas IP allow-list / network; (3) DNS/SRV error → connectivity or missing `dnspython`; (4) TLS error → system CA bundle. Try each fix once, re-run, then pause if still failing.

### 3.4 `.env` and destructive-operation rules

- You may **append** missing non-secret defaults to `backend/.env`, and generate a `JWT_SECRET` (`secrets.token_urlsafe(48)`) if absent. Never rewrite, reorder or delete existing lines, and never print the file or its values.
- `config.py` loads `backend/.env` through `python-dotenv` + Pydantic settings. In `APP_ENV=development` a missing `JWT_SECRET` yields an ephemeral secret with a loud warning; in any other env the app **refuses to start**.
- The test suite uses `MONGODB_TEST_DATABASE` (default `payguard_db_test`). A guard in `conftest.py` aborts the run if the database name does not end with `_test`. Tests create/drop collections only inside that database.
- `seed_all.py --reset` and `init_db.py --reset` drop **only the PayGuard collections in `MONGODB_DATABASE`**, and only when the flag `--yes-i-am-sure` is also given if the database already contains documents. Never drop a database; never touch other databases on the cluster.

### 3.5 Environment variables

`backend/.env.example` (values blank or safe defaults; the real `.env` is the human's):

```env
APP_NAME=PayGuard
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
MONGODB_URI=
MONGODB_DATABASE=payguard_db
MONGODB_TEST_DATABASE=payguard_db_test
JWT_SECRET=
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
ACCESS_TOKEN_REMEMBER_MINUTES=720
FRONTEND_ORIGIN=http://localhost:5173
MODEL_DIRECTORY=./models
UPLOAD_DIRECTORY=./uploads
MAX_UPLOAD_MB=25
MAX_UPLOAD_ROWS=200000
DISPLAY_TIMEZONE=Asia/Kolkata
LOG_LEVEL=INFO
LOGIN_RATE_LIMIT_ATTEMPTS=5
LOGIN_RATE_LIMIT_WINDOW_MINUTES=15
SIMULATOR_AUTOSTART=false
SIMULATOR_BASE_RATE_PER_MIN=60
SIMULATOR_MAX_DOCS=20000
SEED_PASSWORD_ADMIN=
SEED_PASSWORD_FRAUD_ANALYST=
SEED_PASSWORD_FINANCIAL_ANALYST=
SEED_PASSWORD_VIEWER=
```

`frontend/.env.example`: `VITE_API_BASE_URL=http://127.0.0.1:8000/api` (the only variable; nothing secret).

### 3.6 Dependencies

Start from spec §4.2: `fastapi, uvicorn[standard], pymongo, python-dotenv, pydantic, pandas, numpy, scikit-learn, xgboost, imbalanced-learn, joblib, python-multipart, python-jose[cryptography], passlib[bcrypt], email-validator, reportlab, pytest, httpx`. Adjustments: add `pydantic-settings`; `dnspython` (for `mongodb+srv://`, normally pulled in by PyMongo); a `bcrypt` release compatible with `passlib` (§6.2); dev-only (`requirements-dev.txt`): `pytest-cov`, `pip-audit`, `pypdf` (PDF assertions), `jupyter`, `nbconvert`, `ipykernel`, `ruff`, `black`. `PyJWT` may replace `python-jose`. Procedure: install, run `pip check`, run an import smoke test (`import sklearn, xgboost, imblearn, pandas, numpy, joblib`), then freeze **exact pins** into `requirements.txt`. `imbalanced-learn` must match the installed scikit-learn — if the resolver conflicts, pin a compatible pair rather than dropping the package. Frontend packages: §8.1. Add a package only when the implementation needs it.

Seed passwords: if a `SEED_PASSWORD_*` variable is empty, `seed_all.py` generates a random password and prints each **once** to the console (and nowhere else). Minimum password length enforced by the API: 8. No default/hardcoded passwords anywhere in the repo.

---

## 4. Repository structure

Create exactly this layout (spec §9, spec §10 and spec §19 plus the additions this plan needs). Python scripts run from `backend/` (`python -m scripts.<name>`).

```text
PayGuard/
├── AGENTS.md                         # always-on agent rules (small) — provided by the human; keep in sync
├── README.md                         # setup, run, dataset, API, demo (§12)
├── .gitignore
├── design-reference/
│   └── stitch/                       # the 13 original HTML screens, untouched
├── documentation/
│   ├── PayGuard_Project_Requirements.md
│   ├── architecture.md
│   ├── database_schema.md
│   ├── api_documentation.md
│   ├── ml_methodology.md
│   ├── testing.md
│   └── demo_guide.md
├── docs/
│   ├── PROGRESS.md                   # phase log (your memory)
│   └── DECISIONS.md                  # one line per decision beyond §2
├── dataset/
│   ├── README.md                     # source, licence, columns, label definition, limitations
│   ├── raw/                          # git-ignored
│   └── sample/                       # small synthetic CSV for upload demos (≤ 2,000 rows)
├── notebooks/
│   ├── 01_data_understanding.ipynb
│   ├── 02_data_cleaning_eda.ipynb
│   ├── 03_feature_engineering.ipynb
│   ├── 04_fraud_classification.ipynb
│   ├── 05_anomaly_detection.ipynb
│   └── 06_model_comparison.ipynb
├── screenshots/                      # 13 pages × desktop/tablet/mobile (§12)
├── scripts/
│   └── capture_screenshots.mjs       # Playwright
├── backend/
│   ├── app/
│   │   ├── main.py                   # app factory, CORS, middleware, routers, lifespan (simulator thread)
│   │   ├── config.py
│   │   ├── database/{mongodb.py, indexes.py, validators.py}
│   │   ├── routes/{auth,users,transactions,analytics,fraud,investigations,customers,merchants,
│   │   │          models,monitoring,reports,notifications,settings,audit,health,meta}.py
│   │   ├── schemas/                  # Pydantic request/response models + enums.py
│   │   ├── services/{transaction,import,analytics,insights,fraud,investigation,model,simulator,
│   │   │            notification,report,settings,audit,user}_service.py
│   │   ├── ml/{preprocessing,feature_engineering,train,evaluate,predict,model_registry,explain}.py
│   │   ├── data_gen/{generator.py, profiles.py}     # deterministic synthetic data (§7.1)
│   │   ├── jobs/runner.py            # background job executor for training/reports
│   │   ├── security/{auth.py, permissions.py, rate_limit.py}
│   │   └── utils/{ids,timeutils,csv_safe,pagination,errors,logging}.py
│   ├── scripts/{check_db,init_db,generate_demo_data,seed_all,generate_secret,import_paysim,
│   │            purge_simulated,rebuild_latest_predictions}.py
│   ├── models/                       # joblib bundles (git-ignored except .gitkeep)
│   ├── uploads/                      # imports, validation-error reports, generated reports
│   ├── tests/{unit,integration,e2e_api}/
│   ├── requirements.txt              # pinned (§0 note in §3)
│   └── .env.example
└── frontend/
    ├── index.html
    ├── package.json  vite.config.js  tailwind.config.js  postcss.config.js  .env.example
    ├── e2e/                          # Playwright specs for the 14 acceptance scenarios
    └── src/
        ├── main.jsx  App.jsx
        ├── routes/{index.jsx, ProtectedRoute.jsx, RoleGate.jsx}
        ├── layouts/{AuthLayout.jsx, DashboardLayout.jsx}
        ├── components/               # §8.6 list
        ├── pages/                    # 13 pages (§8.8)
        ├── services/{api.js, authService.js, transactionService.js, analyticsService.js,
        │            fraudService.js, investigationService.js, modelService.js, monitoringService.js,
        │            reportService.js, notificationService.js, settingsService.js, userService.js}
        ├── context/{AuthContext, FilterContext, ToastContext, NotificationContext}.jsx
        ├── hooks/{useApi, useDebounce, usePolling, usePermissions}.js
        ├── utils/{format.js, constants.js, risk.js, csv.js, icons.js}
        └── styles/index.css
```

`documentation/` holds the deliverable docs required by spec §19; `docs/` holds your working files. `scripts/capture_screenshots.mjs` lives at the root because it drives the running frontend.

---

## 5. MongoDB design

### 5.1 Conventions

- Database name from `MONGODB_DATABASE` (default `payguard_db`). Collections are created and **validated** by `backend/scripts/init_db.py` (idempotent: create if missing, `collMod` the validator if present, `create_index` for every index below). The same function runs at app start in development and from the test fixtures.
- Timestamps: BSON `date`, UTC. API serializes ISO-8601 with `Z`. Frontend formats to IST.
- Business IDs are strings with unique indexes (D-01). `_id` stays an ObjectId.
- Money: `double` INR rounded to 2 dp (analytics, not a ledger — say so in `database_schema.md`).
- JSON-Schema validators: `validationLevel="moderate"`, `validationAction="error"`; validate required fields, types, enums, `transaction_amount >= 0`. Extra fields are allowed.
- Enums live once in `app/schemas/enums.py` and are mirrored in `frontend/src/utils/constants.js` (a unit test compares the two).
- Embedded arrays are bounded (case notes ≤ 200). Anything unbounded is its own collection.
- Never persist: passwords, tokens, API-key plaintext, card digits, CVV/OTP/PIN.

### 5.2 Enumerations

| Enum | Values |
|---|---|
| role | `admin`, `fraud_analyst`, `financial_analyst`, `viewer` |
| payment_method | `UPI`, `CREDIT_CARD`, `DEBIT_CARD`, `WALLET`, `NET_BANKING` (display: "Credit Card", "Net Banking"…; importer accepts aliases like "credit card", "cc", "netbanking") |
| transaction_status | `SUCCESS`, `FAILED`, `PENDING`, `FLAGGED` |
| failure_reason | `NETWORK_ERROR`, `TIMEOUT`, `INSUFFICIENT_FUNDS`, `BANK_SERVER_ERROR`, `LIMIT_EXCEEDED`, `INVALID_DETAILS`, or `null` (other source-provided reasons are kept as upper-snake strings; never invent one) |
| merchant_category | `E-Commerce`, `Grocery`, `Travel`, `Food Delivery`, `Electronics` |
| device_type | `ANDROID`, `IOS`, `DESKTOP_WEB` |
| data_source | `original`, `synthetic_demo`, `imported`, `simulator` |
| label_source | `synthetic_generator`, `analyst_confirmed`, `imported_dataset`, `null` |
| risk_level | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| prediction_type | `supervised_fraud_probability`, `unsupervised_anomaly` |
| alert_source | `supervised`, `anomaly`, `manual` (analyst opened a case from the Explorer) |
| alert_status / case_status | `OPEN`, `UNDER_REVIEW`, `CONFIRMED_FRAUD`, `FALSE_POSITIVE`, `CLOSED` |
| priority | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` (display `P1 CRITICAL` … `P4 LOW`) |
| disposition | `CONFIRMED_FRAUD`, `FALSE_POSITIVE`, `null` |
| notification_category | `CRITICAL_FRAUD`, `FAILURE_SPIKE`, `ML_MODEL`, `INVESTIGATION`, `DATA_IMPORT`, `MONITORING`, `SYSTEM` |
| severity | `CRITICAL`, `HIGH`, `MEDIUM`, `INFO` |
| experiment_status | `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED` |
| model_status | `READY`, `DEPLOYED`, `ARCHIVED`, `NOT_DEPLOYABLE`, `FAILED` |
| report_type | `DAILY_TRANSACTION_SUMMARY`, `MONTHLY_PAYMENT_PERFORMANCE`, `PAYMENT_FAILURE_ANALYSIS`, `FRAUD_INVESTIGATION_SUMMARY`, `MERCHANT_PERFORMANCE`, `CUSTOMER_BEHAVIOUR`, `ML_MODEL_EVALUATION` |

### 5.3 Collections

The first ten are the spec's (§8.1–8.10); the last seven are **supporting collections** this plan adds, each justified.

```text
users                                   (spec 8.1)
  _id, full_name, email (lowercased+trimmed, UNIQUE), password_hash, role, is_active,
  must_change_password:bool, notification_prefs:{<category>:bool}, last_login_at,
  created_by, created_at, updated_at

transactions                            (spec 8.2)
  transaction_id UNIQUE · customer_id · merchant_id   (generator/simulator IDs follow D-01:
    TXN-###### / CUST-#### / MRC-###; imported IDs may be any ^[A-Za-z0-9._:-]{1,64}$)
  merchant_name · merchant_category(enum) · device_id (generated: DEV-XXXX-YY) · device_type(enum)
  transaction_amount double>=0 · currency "INR" · transaction_time date(UTC)
  payment_method(enum) · provider_name|null · transaction_status(enum)
  failure_reason|null (only when FAILED; null allowed even then) · latency_ms int|null (synthetic, D-29)
  transaction_location {state, city|null} (coarse) · account_age_days int|null · previous_transaction_count int|null
  is_fraud bool|null · label_source(enum|null) · status_before_flag|null
  latest_prediction {prediction_id, model_id, model_name, model_version, risk_score, risk_level,
                     anomaly_score, predicted_at}|null
      ↑ DERIVED CACHE (D-32): lets the Explorer filter/sort by risk without a join. The source of
        truth is fraud_predictions (append-only); rebuild with scripts/rebuild_latest_predictions.py.
  data_source(enum) · import_batch_id|null · created_at · updated_at

fraud_predictions                       (spec 8.3) — append-only; never overwritten
  transaction_id · model_id · model_name · model_version · prediction_type(enum)
  fraud_probability double[0,1]|null  (supervised only)
  risk_score int[0,100]|null          (= round(100*fraud_probability); null for anomaly)
  risk_level(enum)|null · anomaly_score double[0,1]|null · anomaly_percentile|null
  calibrated:bool · threshold_snapshot {medium_min,high_min,critical_min}
  top_factors [{feature, contribution, direction}] (≤5) · feature_snapshot {model inputs only}
  eval_split(train|validation|test|post_training|live) · inference_ms · predicted_at

fraud_alerts                            (spec 8.4)
  alert_id UNIQUE · transaction_id UNIQUE · prediction_id(ObjectId) · alert_source(enum)
  severity(MEDIUM|HIGH|CRITICAL) · risk_score|null · anomaly_score|null · model_name · model_version
  status(enum) · assigned_to(ObjectId|null) · case_id|null · created_at · updated_at

investigation_cases                     (spec 8.5)
  case_id UNIQUE · alert_id UNIQUE · transaction_id · assigned_analyst_id|null
  priority(enum) · status(enum) · disposition(enum|null) · disposition_at|null · disposition_by|null
  notes [{note_id, author_id, author_name, type: note|disposition|system, note, created_at}] (≤200)
  sla_due_at · created_by · created_at · updated_at · closed_at|null

model_metrics                           (spec 8.6) — one document per model per experiment; measured values only
  experiment_id · model_id · model_name · model_family(supervised|anomaly) · model_version
  dataset_name · dataset_fingerprint · data_sources[] · rows {total,train,validation,test}
  class_balance {train_positive_rate, test_positive_rate} · target_variable "is_fraud"
  test_strategy · primary_metric · random_state · hyperparameters{} · imbalance_strategy
  precision · recall · f1_score · roc_auc · pr_auc · brier_score|null · decision_threshold
  confusion_matrix {tn,fp,fn,tp} · false_positive_count · false_negative_count
  training_seconds · inference_ms_per_1k · feature_importance[{feature,importance}] (top 20)
  curves {roc:[[fpr,tpr]…≤200], pr:[[recall,precision]…≤200]}
  benchmark_only:bool (true for anomaly detectors) · synthetic_data_warning:bool
  status · error|null · created_by · created_at · completed_at

notifications                           (spec 8.7)
  notification_id UNIQUE · recipient_user_id · category · severity · title · message
  related_entity_type · related_entity_id · deep_link(relative route+query) · dedupe_key
  is_read · read_at · created_at

reports                                 (spec 8.8)
  report_id UNIQUE · report_type · title · generated_by · generated_by_name
  date_range{from,to} · filters{} · data_sources_summary{<source>:count} · contains_simulated_data:bool
  payload (bounded summary used to render + export) · file_references{csv,pdf}|null
  status(PENDING|COMPLETED|FAILED) · error|null · generated_at

audit_logs                              (spec 8.9) — append-only (no update/delete route exists)
  actor_user_id|null(system) · actor_name · actor_role · action · entity_type · entity_id
  before_summary · after_summary · ip · user_agent(truncated) · request_id · created_at

app_settings                            (spec 8.10) — single document _id:"global" (defaults in §6.8)

merchants            [added: needed for "Total vs Active Merchants", category baselines]
  merchant_id UNIQUE · merchant_name · category(enum) · is_active · onboarded_at · data_source · created_at

import_batches       [added: spec §14 needs an import summary + downloadable error report]
  batch_id UNIQUE · filename(sanitized) · uploaded_by · status · rows_total · rows_accepted
  rows_rejected · rows_duplicate · errors_sample[≤50] · errors_file(relative path)|null
  data_source · started_at · finished_at

model_registry       [added: spec §12.5 versions, active model, rollback]
  model_id UNIQUE · model_name · model_family · version "1.0.<n>" · artifact_path(relative) · artifact_sha256
  feature_list[] · experiment_id · status(enum) · deployable:bool · deployed_at|null · deployed_by|null
  previous_deployed_model_id|null · created_at

experiments          [added: pollable training job state]
  experiment_id UNIQUE · status · progress 0–100 · current_step · config{dataset,target,test_strategy,
  primary_metric,models[],use_analyst_labels} · results[{model_name,model_id|null,status,error|null}]
  created_by · created_at · started_at · finished_at

revoked_tokens       [added: real logout]   jti UNIQUE · expires_at (TTL, expireAfterSeconds=0) · revoked_at
counters             [added: sequential IDs] _id:"TXN"|"CASE"|… · seq   (atomic find_one_and_update $inc)
```

### 5.4 Indexes (create all in `init_db.py`; assert them in a test)

```text
users:               email UNIQUE; role
transactions:        transaction_id UNIQUE; transaction_time; (customer_id, transaction_time);
                     (merchant_id, transaction_time); (transaction_status, transaction_time);
                     (payment_method, transaction_time); (provider_name, transaction_time);
                     (merchant_category, transaction_time); (data_source, transaction_time);
                     (transaction_location.state, transaction_time); device_id; import_batch_id;
                     (latest_prediction.risk_score, transaction_time)
fraud_predictions:   (transaction_id, predicted_at desc); (model_id, predicted_at); risk_score
fraud_alerts:        alert_id UNIQUE; transaction_id UNIQUE; (status, created_at desc);
                     (severity, created_at desc); assigned_to
investigation_cases: case_id UNIQUE; alert_id UNIQUE; (status, priority, created_at); assigned_analyst_id
model_metrics:       (experiment_id, model_name) UNIQUE; (model_family, created_at desc)
model_registry:      model_id UNIQUE; (model_name, version) UNIQUE; status
experiments:         experiment_id UNIQUE; created_at desc
notifications:       (recipient_user_id, is_read, created_at desc); (recipient_user_id, dedupe_key) UNIQUE;
                     notification_id UNIQUE
reports:             report_id UNIQUE; generated_at desc
audit_logs:          created_at desc; (actor_user_id, created_at desc); (entity_type, entity_id)
merchants:           merchant_id UNIQUE; category
import_batches:      batch_id UNIQUE
revoked_tokens:      jti UNIQUE; expires_at TTL(0)
```

Verify with `explain("executionStats")` in Phase 4 that the Transaction Explorer's main filter/sort combinations and the Overview aggregations use an index (no `COLLSCAN` on `transactions` for a date-ranged query). Record the findings in `documentation/database_schema.md`.

### 5.5 ID generation

`utils/ids.py: next_id(prefix) -> str` uses `counters.find_one_and_update({_id: prefix}, {$inc:{seq:1}}, upsert=True, return_document=AFTER)` and zero-pads (`CASE` starts 4001, `ALT` 50001, `EXP` 1001, `TXN` per generator start 984001 → matches the mockup's look; others start at 1). Bulk seeding pre-allocates ranges (one counter bump per batch) instead of one call per row.

---

## 6. Backend

### 6.1 Conventions

- **FastAPI**, `/api` prefix, one router file per area (§4). Use plain `def` route handlers with **synchronous PyMongo** (FastAPI runs them in a threadpool; never call blocking Mongo from `async def`). One shared `MongoClient` created in the lifespan handler (`serverSelectionTimeoutMS=5000`, `appName="PayGuard"`).
- **Layers:** routers parse/validate and call a **service**; services own business rules and DB access; no Mongo calls in routers; no HTTP types in services.
- **Pydantic** request/response models for every endpoint (`response_model=`), with examples in OpenAPI. Swagger at `/docs` (disabled when `APP_ENV=production`).
- **Success shapes:** single resource → the object itself. Lists → `{"items":[…], "page":1, "page_size":25, "total":N, "total_pages":M}`. Analytics → a plain object per endpoint (§6.5).
- **Error shape (always):** `{"error":{"code":"VALIDATION_ERROR","message":"…","details":[…],"request_id":"…"}}`. Codes: `VALIDATION_ERROR` 422, `UNAUTHENTICATED` 401, `FORBIDDEN` 403, `NOT_FOUND` 404, `CONFLICT` 409, `RATE_LIMITED` 429, `PAYLOAD_TOO_LARGE` 413, `INTERNAL_ERROR` 500 (generic message; stack trace only in logs). Register handlers for `RequestValidationError`, `HTTPException` and unhandled exceptions so **every** error uses this shape.
- **Pagination/sorting:** `page ≥ 1`, `page_size` 1–100 (default 25). `sort=field:asc|desc` against a per-endpoint **whitelist**; anything else → 422.
- **Common filters** (a shared dependency used by every analytics/list endpoint): `range` (`today|7d|30d|90d|custom`), `date_from`, `date_to` (ISO dates, **interpreted as IST day boundaries**, `from ≤ to`, max span 366 days), `payment_method[]`, `status[]`, `merchant_id`, `merchant_category`, `provider`, `state`, `risk_level[]`, `data_source[]`, `model`. Relative ranges end at *now* (IST). Unknown filter values → 422, never silently ignored.
- **Previous-period comparison:** KPI endpoints return `{value, previous, delta_pct}` where `previous` is the equal-length window immediately before; if `previous == 0` → `delta_pct: null`.
- **Observability:** `X-Request-ID` middleware (UUID) echoed in responses/errors/logs; structured JSON logs; a redaction filter drops keys matching `password|token|secret|authorization|api_key|mongodb_uri`. Request timing logged. `GET /api/health` is public and returns `{status, db, simulator, version, server_time}` — no secrets, no counts.
- **Security middleware:** CORS limited to `FRONTEND_ORIGIN`; headers `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`; request body size limit; rate limiting (§6.2).
- **Serialization:** ObjectId → string, datetimes → ISO-8601 `Z`; response models never include `password_hash`, token material or API-key hashes.

### 6.2 Authentication and authorization

- **Login** (`POST /api/auth/login`): normalise email (trim, lowercase); look up user; **always** run a password verification (against a dummy hash for unknown users) to avoid user-enumeration timing differences; inactive/unknown/wrong password → the same `401 "Invalid email or password."`. On success update `last_login_at`, audit, return JWT.
- **Hashing:** bcrypt (cost ≥ 12). *Known issue:* `passlib` 1.7.x is unmaintained and breaks with `bcrypt ≥ 5` on import — pin a compatible `bcrypt` (e.g. `<5`) **or** call `bcrypt` directly. Add a startup/self-test that hashes and verifies one password so a broken combination fails loudly in Phase 1, not at first login.
- **JWT:** HS256, claims `sub` (user id), `role`, `jti`, `iat`, `exp` (`ACCESS_TOKEN_EXPIRE_MINUTES`, or `ACCESS_TOKEN_REMEMBER_MINUTES` when `remember_me`). Use a currently patched JWT library (`python-jose` ≥ latest patched release, or `PyJWT`); run `pip-audit` once in Phase 8.
- **`get_current_user` dependency:** verify signature/expiry, reject revoked `jti`, **reload the user from the DB on every request** (so deactivation and role changes apply immediately), reject `is_active=false`. `must_change_password=true` limits the token to `change-password` and `me`.
- **Logout:** insert `jti` into `revoked_tokens` with `expires_at = token exp` (TTL index cleans it up).
- **Rate limiting** (`security/rate_limit.py`, in-memory sliding window, per-process — document this): login by IP+email (`LOGIN_RATE_LIMIT_*`), plus modest limits on upload, ingest, API-key rotate and model-train. `429` with `Retry-After`.
- **RBAC:** `permissions.py` holds the single role → permission map (Appendix B). Routes declare `Depends(require_permission("cases:disposition"))`. Deny by default: a route without a declared permission fails a unit test that walks the router table.
- **API-key auth** (only `POST /api/transactions/ingest`): header `X-API-Key`; compare the SHA-256 of the presented key with the stored hash using `hmac.compare_digest`; audit as actor `system:ingest`.

### 6.3 Endpoint contract

All paths are under `/api`. "Perm" uses Appendix B names. **The 33 spec endpoints are mandatory; the supporting endpoints are what the screens need that the spec table omits.**

**Spec endpoints**

| Method & path | Perm | Behaviour notes |
|---|---|---|
| POST `/auth/login` | public (rate-limited) | body `{email,password,remember_me?}` → `{access_token, token_type:"bearer", expires_in, user}` |
| GET `/auth/me` | any | user + `permissions[]` + `{data_sources_present[], simulator_state}` (drives the Demo badge) |
| POST `/auth/logout` | any | revoke `jti`; 204 |
| POST `/transactions/upload` | `transactions:import` | multipart CSV (+ `data_source` ∈ `imported\|original`, `score_after_import`); returns **202** `{batch_id}`; runs §6.4.1 as a background job |
| GET `/transactions` | `transactions:read` | filters (common + `search`, `min_amount`, `max_amount`, `customer_id`), sort whitelist `transaction_time, transaction_amount, risk_score`, pagination; each item carries `latest_prediction` summary |
| GET `/transactions/{transaction_id}` | `transactions:read` | transaction + `timeline[]` + `predictions[]` (history) + `alert` + `case` (§6.4.5) |
| GET `/analytics/overview` | `analytics:read` | §6.5.1 |
| GET `/analytics/failures` | `analytics:read` | §6.5.2 |
| GET `/analytics/customers` | `customers:read` | §6.5.3 |
| GET `/analytics/merchants` | `analytics:read` | §6.5.4 |
| POST `/fraud/predict` | `fraud:predict` | `{transaction_id, model_id?="active", force?=false, create_alert?=true}`; without `force`, returns the latest prediction of that model instead of duplicating |
| GET `/fraud/alerts` | `fraud:read` | filters: `severity`, `model`, `status`, `alert_source`, date range, `search`; embeds a transaction summary |
| GET `/fraud/alerts/{alert_id}` | `fraud:read` | alert + prediction(s) + `top_factors` + transaction + case |
| POST `/investigations` | `cases:write` | `{alert_id}` **or** `{transaction_id}` (creates an alert with `alert_source="manual"`, severity from current score or `MEDIUM`); optional `priority`, `assigned_analyst_id`; idempotent per alert |
| GET `/investigations` | `cases:read` | `view=all_open\|under_review\|critical`, `status`, `priority`, `assignee=me\|<id>\|unassigned`, `search`; returns `open_count` |
| GET `/investigations/{case_id}` | `cases:read` | case + transaction + customer summary + device summary + model explanation + timeline + notes |
| PATCH `/investigations/{case_id}` | `cases:write` (disposition → `cases:disposition`) | `{assigned_analyst_id?, priority?, status?, disposition?, reason?, expected_updated_at}`; state machine §6.4.3; stale `expected_updated_at` → 409 |
| POST `/investigations/{case_id}/notes` | `cases:write` | `{note}` 1–2000 chars; max 200 notes per case |
| GET `/models` | `models:read` | registry grouped `supervised[]`, `anomaly[]` with status, version, active flags, latest metrics summary |
| POST `/models/train` | `models:train` | body `{dataset, target:"is_fraud", test_strategy, primary_metric, models[], use_analyst_labels?}` → **202** `{experiment_id}`; one running experiment at a time (409 otherwise) |
| GET `/models/compare` | `models:read` | `family`, optional `experiment_id`, `format=json\|csv` (CSV powers "Download Results") |
| POST `/models/{model_id}/deploy` | `models:deploy` | `{note}`; only `READY` + deployable; swaps the active pointer atomically; audit + notification; previous active → `READY` (rollback = deploy it again) |
| GET `/monitoring/stream` | `monitoring:read` | `?after_seq=&limit=` → `{events[], last_seq, server_time, state}` (§6.4.7) |
| POST `/monitoring/pause` · `/resume` | `monitoring:control` | idempotent; audit |
| GET `/reports` | `reports:read` | paginated list of report metadata |
| POST `/reports` | `reports:generate` | `{report_type, date_range, filters}` → report with `payload`; large ones 202 + poll |
| GET `/notifications` | any (own) | `category`, `unread_only`, pagination; response also has `unread_count` and per-category counts |
| PATCH `/notifications/{id}/read` | any (own) | 404 for another user's notification |
| POST `/notifications/read-all` | any (own) | optional `category` |
| GET `/settings` | `settings:read` | role-filtered (non-admins: profile + read-only risk config; **never** key material) |
| PATCH `/settings` | profile → `profile:write`; global sections → `settings:write` | validated per §6.8; audit with before/after of changed keys only |
| GET `/audit-logs` | `audit:read_all` or `audit:read_own` | non-admins see only their own actions |

**Supporting endpoints** (added; document them in OpenAPI too)

| Method & path | Perm | Purpose |
|---|---|---|
| GET `/health` | public | status, DB ping, simulator state |
| GET `/meta/filter-options` | any | distinct merchants/categories/methods/providers/states/data sources/risk bands (from live settings) + `data_range {min,max}` so the UI can offer "jump to data range" when a window is empty |
| GET `/transactions/export` | `transactions:export` | streamed CSV of the **current filters** (cap 100,000 rows; CSV-injection-safe) |
| GET `/transactions/imports` · `/transactions/imports/{batch_id}` · `/transactions/imports/{batch_id}/errors.csv` | `transactions:import` | import history, status polling, downloadable validation-error report |
| POST `/transactions/ingest` | API key | ingest **one** transaction JSON through the same validation → store → score → alert pipeline |
| GET `/analytics/fraud` | `fraud:read` | KPIs, sampled scatter, breakdowns, anomaly histogram (§6.5.5) |
| GET `/analytics/customers/{customer_id}` | `customers:read` | anonymized profile drawer |
| GET `/analytics/merchants/{merchant_id}` | `analytics:read` | merchant drill-down |
| GET `/fraud/alerts/export` | `fraud:read` | CSV of current alert filters |
| GET `/models/active` · `/models/experiments` · `/models/experiments/{experiment_id}` | `models:read` | active pointers; job list; progress polling |
| GET `/models/datasets` | `models:read` | selectable training datasets with row/positive counts (§7.6) |
| GET `/monitoring/status` · POST `/monitoring/speed` | `monitoring:read` / `monitoring:control` | simulator state; `{multiplier: 1\|2}` |
| GET `/reports/{report_id}` · `/reports/{report_id}/download?format=csv\|pdf` | `reports:read` | view / export |
| POST `/auth/change-password` | any | current + new password (≥ 8, not equal to old); clears `must_change_password`; audit |
| GET/POST `/users`, PATCH `/users/{id}` | `users:manage` | list/create/update role/active/temp password; an admin cannot deactivate or demote themselves if they are the last active admin |
| POST `/settings/api-key/rotate` | `settings:write` | generates a new key, stores hash+prefix+last4, returns the plaintext **once** |

### 6.4 Services and workflows

#### 6.4.1 CSV import (spec §14)
1. Validate extension `.csv`, size ≤ `MAX_UPLOAD_MB` (stream to a temp file and count bytes; never trust `Content-Length`), rows ≤ `MAX_UPLOAD_ROWS`. Sanitise the filename; store under a random UUID name in `uploads/`.
2. Read with `utf-8-sig`; normalise headers (trim, lowercase, spaces→`_`, alias map such as `amount→transaction_amount`, `txn_id→transaction_id`, `time→transaction_time`, `status→transaction_status`, `method→payment_method`).
3. Required: `transaction_id, customer_id, transaction_amount, transaction_time, payment_method, transaction_status`; `merchant_id` (or `merchant_name`) is required when merchant analytics are wanted — otherwise rows import with a null merchant and the report says so. Missing required columns → fail the batch with a clear message.
4. Per row: amount numeric, `0 ≤ amount ≤ 10,000,000`; timestamps parsed tz-aware → UTC (naive timestamps are interpreted as IST and the batch summary says so); not more than 1 day in the future; status/method normalised via alias maps; `failure_reason` kept only if provided (upper-snake) — **never inferred**; imported IDs accept `^[A-Za-z0-9._:-]{1,64}$`; **never accept columns named like card number/CVV/PIN/OTP** — reject the file with an explanation.
5. Duplicates (in-file and vs DB via chunked `$in` lookups) are **skipped and counted**, never overwritten.
6. Insert in chunks of 2,000 with `ordered=False`. Rejected rows are written to `uploads/import_errors/<batch_id>.csv` (`row_number, field, error, original_value` truncated, CSV-safe); 50 samples go into the batch doc. **Do not silently discard bad rows.**
7. Upsert unseen merchants into `merchants`; set `import_batch_id`, `data_source`; optionally enqueue scoring; audit `transactions.import`; notification `DATA_IMPORT` (success/failure).

#### 6.4.2 Scoring and alert creation (`fraud_service`)
1. Build features **strictly from history before the transaction's own timestamp** (§7.3); never from its status, failure reason, label or investigation data.
2. Run the active supervised bundle → `fraud_probability` (calibrated) → `risk_score = round(100·p)`; run the active anomaly bundle (if any) → `anomaly_score`, `anomaly_percentile`. Persist **separate** prediction documents (`prediction_type` differs); never overwrite earlier predictions. Update the `transactions.latest_prediction` cache (§5.3 note) in the same step.
3. Alert rules (live thresholds from `app_settings.risk`): supervised `risk_score ≥ high_min` → alert (`HIGH`, or `CRITICAL` if `≥ critical_min`); anomaly percentile ≥ `anomaly_alert_percentile` → `MEDIUM` anomaly alert. One alert per transaction (unique index; handle `DuplicateKeyError` as "already alerted" and escalate severity if higher).
4. On a **new** alert: if status is `SUCCESS`/`PENDING` → set `FLAGGED` and store `status_before_flag`; auto-create a case when severity ≥ `cases.auto_create_min_severity` (default `HIGH`); notify (`CRITICAL_FRAUD`, dedupe key `alert:<alert_id>`); audit with actor `system`. Use a Mongo session/transaction for alert+status+case where available.
5. Language: "risk score", "potential fraud alert", "flagged for review" — never "fraudster", never "confirmed" unless a human disposition says so.

#### 6.4.3 Investigation state machine
Allowed transitions (anything else → 409 with the allowed set in `details`):
`OPEN → UNDER_REVIEW` · `UNDER_REVIEW → OPEN` (release) · `UNDER_REVIEW → CONFIRMED_FRAUD | FALSE_POSITIVE` (**disposition**) · `CONFIRMED_FRAUD | FALSE_POSITIVE → CLOSED` · `CLOSED → UNDER_REVIEW` (reopen: admin/fraud analyst, note required). Assigning an analyst on an `OPEN` case keeps it `OPEN` (UI shows "Assigned", D-16); the first status change to `UNDER_REVIEW` requires an assignee (auto-assign the actor if none).
**Disposition** requires `reason` (≥ 10 chars) → stored as a note of `type="disposition"`. It runs as one unit: update case + mirror to alert status; set `transactions.is_fraud` (`true` for confirmed, `false` for false-positive) with `label_source="analyst_confirmed"` (D-25); on `FALSE_POSITIVE` restore `status_before_flag`; write audit entries with before/after; notify the assignee. `sla_due_at = created_at + sla_hours[priority]`. Priority mapping at auto-creation: severity `CRITICAL→CRITICAL`, `HIGH→HIGH`, `MEDIUM→MEDIUM`.

#### 6.4.4 Notifications (`notification_service.notify`)
`notify(category, severity, title, message, entity_type, entity_id, deep_link, dedupe_key, audience)` → one document per recipient (role-based audience filtered by each user's `notification_prefs`); unique `(recipient_user_id, dedupe_key)` makes it idempotent. Required triggers (spec Page 12): high/critical alert created; failure-rate threshold crossed (`FAILURE_SPIKE`, §6.8 `failure_spike`, evaluated by a 60-second scheduler thread started in the lifespan and after simulator batches, with cooldown); investigation assigned/updated; model training completed/failed; dataset import succeeded/failed; monitoring paused/disconnected/cap reached. Deep links: `/investigations?case=<id>`, `/payment-analytics?provider=…&date_from=…&date_to=…`, `/ml-lab?experiment=<id>`, `/transactions?search=<id>`.

#### 6.4.5 Transaction detail timeline
Build only from **stored timestamps**: transaction initiated (`transaction_time`), outcome (status + reason when present), risk evaluation (`predicted_at`, model/version, score), alert created, case opened/assigned/disposition (from case + audit). **Do not reproduce** the mockup's gateway steps ("3DS2 Verified", "Approved (ISO 00)", millisecond stamps) — no field backs them.

#### 6.4.6 Insights engine (`insights_service`) — "Data-Driven Insights"
Rule-based, each insight = `{rule_id, title, statement, evidence{numbers…}, severity, drill_down{route,query}}`. Rules (thresholds in `app_settings`, minimum volumes enforced): (R1) failure-rate uplift of a reason within an IST time band vs the same window's baseline; (R2) provider failure rate ≥ 2× overall with min volume; (R3) merchant failure rate vs category baseline (`elevated_failure.delta_pp`); (R4) day-level failure-rate spike > mean + 2σ. Wording is associative ("coincided with", "is above baseline"), never causal. Fewer than N qualifying rules → show "No significant patterns in this period", not filler.

#### 6.4.7 Simulator (`simulator_service`)
- Singleton with state `{running, speed, started_at, last_event_at, events_generated, cap_reached, last_error}`; a daemon thread started in the lifespan; `SIMULATOR_AUTOSTART=false` by default (D-21). Base rate `SIMULATOR_BASE_RATE_PER_MIN` (default 60) × speed (1 or 2), Poisson-distributed per tick.
- Each event goes through the **same** pipeline as production: create transaction (`data_source="simulator"`, `transaction_time=now`, counter-based ID so IDs never repeat) as `PENDING` → after 1–3 s set the outcome (`SUCCESS`/`FAILED`+reason by the generator's failure model) → score → alert/flag if rules fire. Events come from the same generator profiles (§7.1) using existing customers/merchants.
- Event feed: in-memory ring buffer (500) with a monotonically increasing `seq`; `created` and `updated` events carry the full row so the client can upsert by `transaction_id`. If the server restarts and `last_seq < after_seq`, the response flags `reset:true`.
- Cap `SIMULATOR_MAX_DOCS`: when reached → auto-pause, notification `MONITORING`, audit. Provide `backend/scripts/purge_simulated.py --yes-i-am-sure` to remove simulator-sourced transactions and their predictions/alerts/cases.
- Single-worker only (document: running multiple Uvicorn workers would start multiple simulators).

### 6.5 Analytics definitions (aggregations run **server-side**, IST buckets)

Shared rules: counts/sums respect the common filters; "success rate" = SUCCESS ÷ (SUCCESS+FAILED) (D-03); statuses PENDING/FLAGGED are excluded from rates but shown in counts; values `null` when the denominator is 0; every KPI carries `{value, previous, delta_pct}`; every response includes `scope` (`{date_from, date_to, filters, data_sources_present[], contains_simulated_data}`) so the UI can label demo/simulated data. Use `$dateToString`/`$dateTrunc` with `timezone:"Asia/Kolkata"`.

**6.5.1 Overview** returns: KPIs — Total transactions; Successful payments; Failed payments; Success rate; Failure rate; Total transaction value (label the status scope: *all statuses*, with `value_success` and `value_failed` alongside); Failed-payment value; Potential fraud alerts (alert count in window — **not** confirmed fraud); `volume_over_time` (daily; hourly when `range=today`; successful vs failed series); `status_distribution`; `failure_reasons` (count, share; "Unspecified" bucket for null reasons); `fraud_risk_distribution` (Low/Medium/High/Critical shares over **scored** transactions, with `scored_count`/`unscored_count`); `failed_hotspots` (top 2–3 of method×IST-time-band and method×provider by failure rate, min-volume guarded); `payment_method_performance` (count, success rate); `recent_transactions` (5, only if `transactions:read`); `latest_alerts` (3, only if `fraud:read`); `top_merchants` (3 by success rate among merchants with ≥ min volume, plus value). Sections the caller lacks permission for are **omitted** (viewer).

**6.5.2 Failures** returns: KPIs — total failed (+delta), failure rate (+delta in pp), estimated failed value (sum of failed amounts; "avg per failed txn"), top failure reason (share of failures), average daily failures + peak day; `trend` (daily failure rate and count, `is_spike` flag via mean+2σ); `insights[]` (§6.4.6); `heatmap` (`by=hour|day_hour`, 12 two-hour IST buckets, `{failed,total,rate,insufficient}` per cell, `min_cell_volume`); `provider_performance` (provider, volume, failure rate, avg `latency_ms` if present); `reason_breakdown`, `by_method`, `by_category`. Extra filters: `failure_reason`, `state`. A drill-down link opens `/transactions?status=FAILED&…`.

**6.5.3 Customers** returns: KPIs — active customers (distinct `customer_id` in window); repeated-failure customers (≥ 3 FAILED in the 7 days ending at window end); unusual-behaviour customers (any of: ≥ 3 distinct devices in window, ≥ 5 transactions within any 10-minute span, amount > 4× the customer's own median — thresholds in settings, shown in the card caption); average transactions per customer; average ticket. `risk_segmentation` = customer's **max** supervised risk score in the window mapped through live bands, plus an `Unscored` bucket; `device_distribution` (by `device_type`, labelled "share of transactions"); `new_vs_returning` (new = first-ever transaction falls inside the window); `customers` table (sortable: total txns, total value, failed, devices, avg amount, risk; search by `customer_id`). Profile endpoint: counts, account age, primary region (coarse), linked devices (count + "new in window"), open cases, recent transactions (limited fields). **No names, emails, phone numbers, or card data exist in the schema, so none can leak.**

**6.5.4 Merchants** returns: KPIs — total merchants (master), active (≥ 1 txn in window), merchant value, pooled success rate (label "pooled"), elevated-failure merchants (`failure_rate ≥ category_baseline + delta_pp` and volume ≥ `min_volume`); directory (merchant id, name, category, volume, success rate, failure rate, **fraud alert rate** = alerted transactions ÷ scored transactions for that merchant in window — denominator shown in a tooltip — and average ticket); comparison/ranking series; category summary. Drill-down: trend, failure-reason distribution, alert rate, top payment methods.

**6.5.5 Fraud analytics** returns: KPIs — flagged/alerted transactions (+ % of window volume); high-risk transactions (`risk_score ≥ high_min`, caption rendered from live settings); average supervised risk score (scored transactions only); confirmed fraud cases (**dispositions only**, D-06); pending investigations (OPEN/UNDER_REVIEW cases, with `breaching_sla` count and the SLA caption from settings); `scatter` (≤ 1,500 points: **all** HIGH/CRITICAL + a seeded random sample of the rest; `sampled:true, shown, total`); `risk_breakdown` (alerts by payment method; by merchant category); `anomaly_histogram` (10 bins of anomaly score, separate from risk scores); `split_disclosure` (D-27 note data).

### 6.6 Report service
Seven report types (one builder each) → `{summary_kpis[], tables[], key_findings[], recommended_actions[], assumptions[]}` plus metadata. Every report records: generated at (UTC + IST), generated by, date range, filters, **data-source composition** and a `contains_simulated_data` flag that renders a visible banner in the page, PDF and CSV. `Key findings` are computed: failed-payment value (sum of FAILED amounts); **recoverable-failure scenario** = failed value for reasons in `{NETWORK_ERROR, TIMEOUT, BANK_SERVER_ERROR}` × `reports.retry_recovery_rate` (default 0.30; always printed as an *assumption*); alert exposure = sum of amounts on open alerts ("value under review"); analyst-confirmed fraud value = sum of amounts on `CONFIRMED_FRAUD` cases. `Recommended actions` are generated from insight rules (§6.4.6) with their evidence and the label "Suggested · requires human review"; if no rule fires, say so.
**CSV:** a metadata block (`# key: value` lines) followed by one table per file section; all cells pass `csv_safe` (prefix `'` to any value starting with `= + - @ \t \r`). **PDF** (`reportlab`): header (title, generated at, range, filters, data sources), demo/simulated banner when applicable, KPI table, findings, actions, top-N tables, page numbers, footer *"Fraud scores are risk indicators, not proof."* Files go to `uploads/reports/` (random names); `file_references` store relative paths only.

### 6.7 Audit log catalogue (append-only; no update/delete route)
`auth.login_success` · `auth.login_failed` (masked email, D-31) · `auth.logout` · `auth.password_changed` · `user.created|updated|deactivated|role_changed` · `profile.updated` · `settings.updated` (changed keys only, **never** secrets) · `api_key.rotated` (prefix/last4 only) · `transactions.import` · `transactions.export` · `fraud.predicted` (manual only) · `alert.created` (actor `system`) · `case.created|assigned|status_changed|note_added|disposition_set|priority_changed` · `model.train_started|train_completed|train_failed|deployed` · `report.generated|exported` · `monitoring.paused|resumed|speed_changed|cap_reached` · `data.seeded`. Each entry: actor id/name/role (or `system`), action, entity type/id, `before_summary`/`after_summary` (small dicts, no secrets), IP, truncated user-agent, request id, timestamp. A unit test fails if a log payload contains a key named like a secret.

### 6.8 `app_settings` defaults (document `_id:"global"`; all editable by admin with validation)

```json
{
  "risk": {"medium_min": 40, "high_min": 70, "critical_min": 90,
           "anomaly_alerts_enabled": true, "anomaly_alert_percentile": 99.5},
  "cases": {"auto_create_min_severity": "HIGH", "auto_close_after_disposition": false},
  "sla_hours": {"CRITICAL": 1, "HIGH": 4, "MEDIUM": 24, "LOW": 72},
  "models": {"active_supervised_model_id": null, "active_anomaly_model_id": null},
  "failure_spike": {"window_minutes": 30, "rate_threshold_pct": 10.0, "min_volume": 50, "cooldown_minutes": 30},
  "elevated_failure": {"min_volume": 200, "delta_pp": 2.0},
  "unusual_behaviour": {"max_devices": 3, "velocity_count": 5, "velocity_window_min": 10, "amount_multiple": 4.0},
  "heatmap": {"min_cell_volume": 20},
  "monitoring": {"autostart": false, "speed": 1},
  "reports": {"retry_recovery_rate": 0.30, "recoverable_reasons": ["NETWORK_ERROR","TIMEOUT","BANK_SERVER_ERROR"]},
  "display": {"default_range": "30d", "timezone": "Asia/Kolkata"},
  "kpi_targets": {"success_rate_pct": null},
  "api_key": {"hash": null, "prefix": null, "last4": null, "rotated_at": null, "rotated_by": null},
  "updated_at": null, "updated_by": null
}
```
Validation: `0 < medium_min < high_min < critical_min ≤ 100`; percentiles 50–100; rates 0–1 or 0–100 as named; SLA hours ≥ 1; `retry_recovery_rate` 0–1. Reject with field-level 422 messages the UI can render beside the input. The mockup's "High-Risk Flag Threshold (0–100)" input maps to `risk.high_min` (D-04). The **API key is never returned** by `GET /settings` (only prefix/last4/rotated_at).

---

## 7. Data generator and ML pipeline

### 7.1 Synthetic demo dataset (`app/data_gen/`, `scripts/generate_demo_data.py`)

The spec's public datasets (PaySim, Credit Card Fraud) lack merchants, UPI/card methods, providers, devices and failure reasons, and you cannot download Kaggle data without the human's credentials and a licence decision. So the demo dataset is **generated, deterministic and loudly labelled synthetic**. Every row: `data_source="synthetic_demo"`, `label_source="synthetic_generator"`.

**CLI:** `python -m scripts.generate_demo_data --size 30000 --days 60 --seed 42 --end-date <today IST> [--fraud-rate 0.018] [--failure-rate 0.048] [--to-csv path | --to-db]`. Same `--seed` + `--end-date` ⇒ byte-identical output (test it). `--size full` ⇒ 142,850.

**Entities**
- **Merchants:** 40 total — the five featured (D-18, with the mockup's rough average tickets: UrbanCart ≈ ₹4.4k, QuickMart ≈ ₹1.9k, TravelNest ≈ ₹16.4k, FoodSquare ≈ ₹640, TechHub ≈ ₹29k) + 35 invented names spread over the five categories. No real brands.
- **Providers (fictional, D-02):** `DemoPay Core` (cards/wallet), `Demo UPI Switch` (UPI), `Demo NetBank Direct` (net banking), `Demo Wallet Hub`, `Demo Card Network`; bank `Demo Bank`.
- **Customers:** ≈ size ÷ 2.9 (mockup: 2.92 txns/customer), account age log-normal with ~5% under 30 days, a home state (Maharashtra, Karnataka, Delhi NCR, Tamil Nadu, Telangana, West Bengal, Gujarat, Uttar Pradesh, Rajasthan, Kerala), 1–3 devices (device types ≈ 62% Android / 22% iOS / 16% desktop web), a preferred payment method, and a personal amount scale.
- **Time:** IST diurnal curve (peaks ≈ 11:00–14:00 and 19:00–22:00), weekend effect; stored as UTC.
- **Amounts:** log-normal by merchant/category, capped at ₹5,00,000 and by method limits.

**Generation order per transaction — this order is a rule, not a suggestion**
1. Choose customer, merchant, method, device, amount, time.
2. **Fraud process** decides `is_fraud` and, if fraudulent, a pattern.
3. **Status process** decides `SUCCESS/FAILED/PENDING`. It may depend on the fraud *pattern* (e.g., card-testing attempts fail more often) but `is_fraud` is **never** derived from the status.
4. Failure reason; 5. latency.
The generator never emits `FLAGGED` (that arises from alerts, D-26).

**Fraud process (target positive rate ≈ 1.8%)** — patterns that change *behavioural* features legitimately: (a) velocity burst (5–12 transactions in ≤ 10 min, escalating amounts); (b) new device + amount 3–6× the customer's norm; (c) geo-jump (different state within ~2 h of the previous transaction); (d) card-testing (many tiny ₹1–₹50 attempts, mostly failures, then a large one); (e) new account (< 14 days) with a high-value Electronics/Travel purchase. **Noise on purpose:** ~6% of fraud rows show no signature ("hard fraud"); ~1.5% of legit rows mimic a pattern (new phone, a traveller) so the task is not trivially separable.

**Failure process (target failure rate ≈ 4.8%, PENDING ≈ 0.7%)** — mixture of causes: INSUFFICIENT_FUNDS dominant (~⅓ of failures, higher for UPI/cards), NETWORK_ERROR uplifted for UPI 19:00–22:00 IST, BANK_SERVER_ERROR/TIMEOUT concentrated in `Demo NetBank Direct` (base failure ≈ 8–10%) with **one deterministic outage window** (≈ 10–12% for a few hours on a fixed day), LIMIT_EXCEEDED for high amounts, INVALID_DETAILS small for cards. **~3% of FAILED rows get `failure_reason = null`** (source did not supply one) so the UI's "Unspecified" path is exercised (spec Page 4 business rule).

**Self-checks the script must run and enforce (fail loudly):** unique IDs; amounts ≥ 0; fraud and failure rates within tolerance (±0.5 pp / ±0.7 pp); `failure_reason` only on FAILED; both `P(fraud | FAILED)` and `P(fraud | SUCCESS)` between 0.5% and 5%; and a **no-shortcut check** — a model trained on `transaction_status` alone must score PR-AUC < 0.10 (status is not a proxy for fraud).

### 7.2 Optional adapter (stretch — only after Phase 9, only if the human supplies a file and confirms the licence)
`scripts/import_paysim.py` maps a PaySim CSV into the schema (`isFraud → is_fraud`, `label_source="imported_dataset"`). PaySim has no merchants/UPI/devices: any enriched field must be listed in `dataset/README.md` as synthetic and must not be described as coming from the source. Do **not** spend effort on this earlier.

### 7.3 Feature engineering (`ml/feature_engineering.py`) — leakage-safe

**One implementation, two callers.** Define each feature as a pure function over *a customer's history before time t*. The **batch** path (training/seeding: pandas `groupby` + `rolling(..., closed="left")` / shifted `expanding`) and the **online** path (scoring one transaction: fetch that customer's recent history from MongoDB via the `(customer_id, transaction_time)` index) must call the same functions. A **parity test** compares batch vs online features for ≥ 200 random transactions (tolerance 1e-6) — this is your training/serving-skew guard.

| Group | Features |
|---|---|
| Amount | `amount`, `log_amount`, `amount_ratio_to_cust_mean` and `amount_zscore` (expanding mean/std of the customer's **earlier** transactions, shifted by one; fall back to the merchant-category mean when < 3 prior) |
| Time (IST) | `hour_ist`, `dow_ist`, `is_night` (00–05), `is_weekend` |
| Account | `account_age_days`, `previous_transaction_count` |
| Velocity | `cust_txn_count_10m`, `cust_txn_count_1h`, `cust_txn_count_24h`, `cust_amount_sum_1h`, `cust_failed_count_24h`, `secs_since_prev_txn` (log-capped) |
| Device | `is_new_device` (never seen for this customer), `cust_distinct_devices_7d`, `device_txn_count_prior` |
| Location (relative only) | `state_is_home`, `state_changed_vs_prev`, `geo_jump_flag` (different state within 120 min). **Do not use raw state/city as model inputs** (proxy-bias risk). |
| Merchant | `merchant_fail_rate_30d_prior`, `merchant_txn_count_30d_prior` (prior window only) |
| Categorical | `payment_method`, `merchant_category`, `device_type` |

**`FORBIDDEN_FEATURES`** (a constant + a test that fails if any appears in a bundle's `feature_list`): `transaction_status`, `failure_reason`, `status_before_flag`, `is_fraud`, `label_source`, `latest_prediction*`, `data_source`, `import_batch_id`, `latency_ms` (known only after processing), any alert/case field, and raw `transaction_id/customer_id/merchant_id/device_id` (memorisation). Also excluded: merchant "alert rate" or "fraud rate" (derived from model outputs / later labels → circular).

### 7.4 Supervised training (`ml/train.py`, `ml/evaluate.py`) — Task A

- **Splits (compare every model on the *same* split):**
  `time_based` (**default**): sort by time → train 60% / validation 15% / test 25% (ratios configurable). `time_cv`: expanding-window, 4 folds, reported as mean ± std in addition to the final test. `stratified_cv`: random 80/20 + 5-fold CV, flagged `leakage_warning=true` and shown with a warning in the UI (D-05). Each split must contain ≥ 30 positives or the experiment fails with an actionable message.
- **Preprocessing:** `ColumnTransformer` — numeric: `SimpleImputer(median)` (+ `StandardScaler` for LR/KNN only); categorical: `OneHotEncoder(handle_unknown="ignore")`. **Fit on the training split only**; the fitted pipeline is saved with the model.
- **Imbalance:** `class_weight="balanced"` (LR, DT), `"balanced_subsample"` (RF), `scale_pos_weight = neg/pos` (XGBoost). KNN has no class weights → `RandomUnderSampler` (negatives:positives ≈ 10:1) **inside an `imblearn` pipeline, training split only**. SMOTE is explored only in notebook 04, inside a pipeline. Never judge by accuracy.
- **Models and defaults** (`random_state=42`): **Logistic Regression** `LogisticRegression(max_iter=1000, C=1.0)`; **Decision Tree** `DecisionTreeClassifier(max_depth=8, min_samples_leaf=20)`; **Random Forest** `RandomForestClassifier(n_estimators=300, max_depth=12, min_samples_leaf=5, n_jobs=-1)`; **XGBoost** `XGBClassifier(n_estimators=400, max_depth=5, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, tree_method="hist", eval_metric="aucpr", early_stopping_rounds=30)` using the validation split; **K-Nearest Neighbors** `KNeighborsClassifier(n_neighbors=25, weights="distance")` — "where suitable": only when training rows ≤ 100,000, otherwise skip with a recorded reason.
- **Calibration:** after fitting, calibrate probabilities on the validation split (isotonic if ≥ 100 validation positives, else sigmoid). Use the calibration API of the **installed** scikit-learn (`FrozenEstimator` in ≥ 1.6; `cv="prefit"` in older) and verify by test. Record the Brier score. The **test split is never used for fitting, early stopping, calibration or threshold selection.** If calibration cannot be done, set `calibrated=false` and the UI says "risk score", not "probability".
- **Decision threshold:** pick on validation to maximise F1; store it as `decision_threshold`. Precision/recall/F1/confusion matrix are reported at that threshold **on the test split**; ROC-AUC and PR-AUC are threshold-free. *The alert/risk bands in settings are separate from this threshold* — explain this in the UI tooltip.
- **Metrics stored per model** (`model_metrics`): precision, recall, F1, ROC-AUC, PR-AUC, Brier, confusion matrix + FP/FN counts, `training_seconds`, `inference_ms_per_1k`, top-20 feature importance (RF/DT `feature_importances_`; XGBoost gain; LR |coef| on standardised inputs; KNN permutation importance on ≤ 5,000 rows), ROC and PR curves downsampled to ≤ 200 points. **Every number is measured; none is typed in.** Rows where the data is synthetic carry `synthetic_data_warning=true`.
- **Sanity gate:** if any model's test ROC-AUC > 0.99 on the synthetic data, treat it as a leakage alarm — inspect features before accepting results, and note the finding in `ml_methodology.md`.

### 7.5 Anomaly detection (`ml/train.py`) — Task B (kept separate)

- Fit on the training split **without using labels**; same numeric features, robust-scaled; categoricals one-hot.
- **Isolation Forest** (`n_estimators=300`, `contamination=0.02` configurable, `random_state=42`): anomaly score = `-score_samples`, mapped to **0–1** with a min-max/percentile map fitted on *training* scores and stored in the bundle; `anomaly_percentile` = percentile rank vs the training distribution.
- **Local Outlier Factor** (`n_neighbors=20`, `novelty=True` so unseen rows can be scored; fit on ≤ 20,000 sampled training rows); same normalisation.
- **DBSCAN** has no `predict`: run it on a sample (≤ 15,000 rows, PCA to ≤ 10 dims, `eps` from a k-distance heuristic, record `eps/min_samples`) as an **offline analysis**; noise points = "anomalous". Registry status `NOT_DEPLOYABLE`; the UI shows "Offline analysis only" and disables Deploy.
- **Evaluation:** because the dataset has labels, benchmark the anomaly score against `is_fraud` on the test split (PR-AUC, ROC-AUC, precision@k with k = number flagged at contamination, share flagged) and mark `benchmark_only=true`. **Never** present or store this score as a fraud probability (rule 3).

### 7.6 Training jobs, artifacts and the registry

- `POST /models/train` writes an `experiments` doc (`QUEUED`) and submits it to a **single-worker background executor** (`ProcessPoolExecutor(max_workers=1)` with the `spawn` start method — works on Windows; the entry function must be a picklable top-level function, and the child opens its own Mongo connection). The API stays responsive; the child updates `progress/current_step` in the `experiments` doc. Per-model failures are isolated (record the error, continue). The experiment is `COMPLETED` if ≥ 1 model succeeded, else `FAILED`. Notify (`ML_MODEL`) and audit on completion/failure.
- **Artifacts:** `MODEL_DIRECTORY/<model_id>.joblib` = `{pipeline, calibrator, feature_list, decision_threshold, normalizer (anomaly), metadata{model_name, version, experiment_id, dataset_fingerprint, library_versions, trained_at}}`. Store `artifact_sha256` in `model_registry`; **verify the hash before loading** and only ever load from `MODEL_DIRECTORY` (joblib is pickle — never load user-supplied files). Warn if library versions differ from the bundle's.
- **Versioning:** `1.0.<n>` per `model_name`; `model_id` from the `MDL` counter. Registry `status`: `READY`, `DEPLOYED`, `ARCHIVED`, `NOT_DEPLOYABLE`, `FAILED`.
- **Deploy:** swaps `app_settings.models.active_supervised_model_id` / `active_anomaly_model_id`, warms the in-process cache (LRU 2), sets the previous model to `READY` (so **rollback = deploy the previous version**), audits and notifies. Training never auto-deploys. **Exception:** `seed_all.py` deploys the best-PR-AUC supervised model and Isolation Forest so the demo works out of the box (documented).
- Extra supporting endpoint: `GET /models/datasets` → selectable datasets `[{name, rows, positives, time_range, label_sources[], data_sources[]}]` (e.g., `synthetic_demo`, each import batch, `all_labelled`). Positive-label counts shown beside each so the UI can disable unusable choices. `use_analyst_labels` adds rows with `label_source="analyst_confirmed"` (D-25) — note the selection-bias caveat next to the toggle.

### 7.7 Inference (`ml/predict.py`, `ml/explain.py`)
`score(txn)` → `{fraud_probability, risk_score, risk_level, anomaly_score, anomaly_percentile, top_factors, inference_ms, calibrated}`. XGBoost per-prediction **contributing factors** via `Booster.predict(..., pred_contribs=True)` on the preprocessed matrix, one-hot columns grouped back to their source feature, top 5 by |contribution| with sign (D-24); other models → `top_factors=null` and the UI shows global importance instead. No active model ⇒ scoring endpoints return `409 NO_ACTIVE_MODEL`, the UI shows an admin-targeted prompt, and simulator/import rows stay "Unscored" (never `0`).

### 7.8 Seed pipeline (`scripts/seed_all.py`) — order matters
1. `init_db` (collections, validators, indexes) → 2. seed users (one per role; passwords per §3.5) and `app_settings` defaults → 3. merchants → 4. generate transactions (§7.1) → 5. run the **real** training service on the earliest 60/15/25 split for all supervised models + Isolation Forest + LOF + DBSCAN (writes `model_metrics`, registry, artifacts) → 6. deploy best supervised + Isolation Forest → 7. **score all seeded transactions chronologically** with `eval_split` recorded (D-27), creating alerts, FLAGGED holds and cases per §6.4.2 → 8. seed a small, clearly synthetic set of notifications derived from real events (not typed-in text) → 9. print a summary (counts, measured metrics, the one-time passwords). Flags: `--size`, `--days`, `--seed`, `--end-date`, `--skip-ml` (fast UI-only seed; the ML Lab then shows the honest empty state), `--reset --yes-i-am-sure`. Idempotent without `--reset`: refuses to duplicate (checks counters/IDs). Training on 30k rows must finish in a few minutes on a laptop CPU; if not, reduce `n_estimators` and record it.

### 7.9 Notebooks (`notebooks/01…06`)
They **import the backend modules** (`app.ml`, `app.data_gen`) — no duplicated logic — and run top-to-bottom from a clean kernel using the seeded database or a CSV export, with small stored outputs.
01 data understanding (schema, distributions, label rate, missingness, **status × is_fraud cross-tab demonstrating independence**) · 02 cleaning/EDA (duplicates, outliers, diurnal and failure patterns) · 03 feature engineering (leak-safe construction, **batch-vs-online parity check**) · 04 fraud classification (5 models, time split, imbalance strategies incl. an in-pipeline SMOTE experiment, calibration, threshold choice, PR/ROC curves) · 05 anomaly detection (IF/LOF/DBSCAN, contamination sensitivity, label benchmark with caveats) · 06 model comparison (reads `model_metrics`, final comparison + limitations). Numbers in notebook 06 must match `model_metrics` for the same experiment (a gate check).

### 7.10 `documentation/ml_methodology.md` must state
Dataset provenance and that metrics reflect the **generator, not real-world fraud**; label definition; split design and why; leakage controls (`FORBIDDEN_FEATURES`, parity test); imbalance handling; calibration and its limits; threshold vs risk bands; analyst-label selection bias (D-25); explainability caveats (association ≠ cause); drift and retraining as manual, audited steps; fairness note (no protected attributes; relative-location features only); reproducibility (seeds, pinned versions, dataset fingerprint).

---

## 8. Frontend (React + Vite)

### 8.1 Setup
- `npm create vite@latest frontend -- --template react` (JavaScript/JSX, D-08). Install runtime: `react-router-dom axios recharts lucide-react`. Styling: `tailwindcss@3.4 postcss autoprefixer @tailwindcss/forms @tailwindcss/container-queries`. Dev/test: `vitest @testing-library/react @testing-library/jest-dom @testing-library/user-event jsdom msw eslint prettier @playwright/test @axe-core/playwright`. Pin exact versions in `package.json` after the first successful install; add `npm run lint`, `test`, `test:e2e`, `build`, `check` (= lint + test + build).
- `VITE_API_BASE_URL` is the **only** env var. Never reference any secret from the frontend.
- Dev proxy is optional; CORS is already configured on the backend for `FRONTEND_ORIGIN`.

### 8.2 Design-system port (do this first; everything depends on it)
1. Open `design-reference/stitch/payment_intelligence_overview.html`; copy the `tailwind.config = { … }` object from its `<script id="tailwind-config">` **verbatim** into `tailwind.config.js` (`module.exports`; set `content` to `./index.html` + `./src/**/*.{js,jsx}`; plugins: forms + container-queries; leave `darkMode:'class'` but build **light theme only**). Diff the config block across all 13 files; if any differ, use the union and note it in `docs/DECISIONS.md`.
2. Tokens you will see: colours (`primary #78A69A`, `primary-deep/sidebar #243B3A`, `surface #F4F6F3`, `card #FFFFFF`, `card-elevated #F9FAF8`, `text-primary #34413F`, `text-secondary #5B6762`, `text-muted #7D8984`, `border-subtle #E5EAE5`, `info #A9C4D0`, `warning #E6C99A`, `danger #D98E89`, `ml-purple #5E6B8A`, plus `*-tint` / `on-*` pairs), radii (`sm 6, DEFAULT 10, md 12, lg 14`), spacing aliases (`gutter-xs…xl`, `page-margin 28px`), type scale (`display-lg, headline-lg/md/sm, metric-lg/md, body-md/sm, label-lg/md/sm, mono-sm`), motion (`state-change 160ms ease-out`, `surface-enter 240ms`).
3. Fonts in `index.html` (as in the mockups): Inter 400–700, Plus Jakarta Sans 600–800, JetBrains Mono 400/500. IDs/timestamps use `font-mono`; numbers use `tabular-nums`.
4. Standard card = `bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)]`. Sidebar: 250 px, collapsed 68 px (React state replaces the mockup's `.sidebar-collapsed` CSS hack), hidden below `lg` and shown as an off-canvas drawer.
5. **Contrast corrections (computed from the tokens — WCAG AA needs 4.5:1 for small text):** `text-muted #7D8984` is only **3.63:1** on white and **3.34:1** on `surface` → use it only for ≥ 18 px/decorative text; use `text-secondary` (5.9:1) for small secondary text. Sage `#78A69A` as *text*, or white text on sage, is **2.72:1** → never; text on sage fills is `on-primary #1C2E2D` (5.22:1). Coral `#D98E89` as *text* is **2.57:1** → status pills use `danger-tint` + `on-danger-tint` (6.52:1). The tint/on-tint badge pairs and the sidebar text pairs all pass. Focus rings use `primary-deep` (visible on both light surfaces and sage fills).

### 8.3 Shell (`DashboardLayout`)
- **Sidebar** brand block (copy the shield SVG from the mockup) "PayGuard / Payment Intelligence"; nav items in order: Overview, Transactions, Payment Analytics, Fraud Detection, Investigation Center, Customer Intelligence, Merchant Analytics, ML Model Lab, Real-Time Monitoring, Reports & Insights, Settings. Active item: `bg-white/10 border-l-2 border-primary`, icon in `primary`. Items the role cannot access are hidden. Footer pill: **"Demo Environment · INR"** when the data includes `synthetic_demo`/`simulator` sources (from `/auth/me` flags), otherwise "INR".
- **Topbar** (h-16): hamburger (< lg), breadcrumb `PayGuard / <Page>`, global search "Search TXN ID, Customer…" (Enter → `/transactions?search=`), **date-range select** (Today, Last 7 days, Last 30 days, Last 90 days, Custom range) shown on analytics pages only and stored in `FilterContext` **and the URL**, simulator pill (D-11), notification bell with unread badge (poll 30 s), user chip (initials, name, role) with menu (Profile → `/settings?tab=profile`, Sign out).
- **Global behaviours:** `ProtectedRoute` (redirect to `/login?returnTo=…`), `RoleGate` (403 page), 404 page, error boundary, toasts (`aria-live`), loading skeletons, empty states (with **"Jump to data range"** using `meta/filter-options.data_range`), ErrorState with Retry, an API-unreachable banner, 401 → clear token and redirect, forced `/settings?tab=security` when `must_change_password`.

### 8.4 Formatting utilities (`utils/format.js`, unit-tested)
`formatINR(n)` → `₹1,18,400` (en-IN grouping), with decimals option; `formatINRCompact(n)` → `₹48.62 Cr`, `₹34.8 L`, `₹2.5 K`; `formatPercent(n, dp)`; `formatDelta(pct)` (±, arrow icon + text; **inverted tone** for "bad when up" metrics: failures, alerts); `formatIST(date)` → `09 Dec 2026, 14:28 IST`; `formatRelative(date)`. Null/undefined/NaN/Infinity → `—`. Never render `0` for "no data".

### 8.5 Routes

| Route | Page file | Source HTML | Sidebar label | Permission |
|---|---|---|---|---|
| `/login` | `SignIn.jsx` | `payguard_sign_in.html` | — | public |
| `/` | redirect → `/overview` | | | |
| `/overview` | `Overview.jsx` | `payment_intelligence_overview.html` | Overview | `analytics:read` |
| `/transactions` | `TransactionExplorer.jsx` | `transaction_explorer.html` | Transactions | `transactions:read` |
| `/payment-analytics` | `PaymentFailureIntelligence.jsx` | `payment_failure_intelligence.html` | Payment Analytics | `analytics:read` |
| `/fraud-detection` | `FraudDetection.jsx` | `fraud_detection_intelligence.html` | Fraud Detection | `fraud:read` |
| `/investigations` | `InvestigationCenter.jsx` | `investigation_center.html` | Investigation Center | `cases:read` |
| `/customers` | `CustomerIntelligence.jsx` | `customer_intelligence.html` | Customer Intelligence | `customers:read` |
| `/merchants` | `MerchantAnalytics.jsx` | `merchant_performance_intelligence.html` | Merchant Analytics | `analytics:read` |
| `/ml-lab` | `MLModelLab.jsx` | `ml_model_intelligence_lab.html` | ML Model Lab | `models:read` |
| `/monitoring` | `LiveMonitoring.jsx` | `live_transaction_monitoring.html` | Real-Time Monitoring | `monitoring:read` |
| `/reports` | `Reports.jsx` | `reports_intelligence.html` | Reports & Insights | `reports:read` |
| `/notifications` | `Notifications.jsx` | `notifications_center.html` | (bell) | authenticated |
| `/settings` | `Settings.jsx` | `settings.html` | Settings | authenticated (tabs gated) |

Ignore the mockups' relative `href`s (`../02-overview/…`); they are leftovers of the export folder layout. Use React Router `<NavLink>`. Page state that should be shareable lives in the URL (filters, page, sort, selected case/transaction, tab).

### 8.6 Shared components (`src/components/`, one file each, with tests for the stateful ones)
`Sidebar`, `Topbar`, `PageHeader`, `KpiCard`, `ChartCard` (title, subtitle, badge, loading/empty/error + retry), `DataTable` (sortable headers with `aria-sort`, column visibility, row click, loading skeleton rows, empty state, optional compact-card mode on mobile), `Pagination` (+ page-size), `FilterBar`, `StatusBadge`, `RiskBadge` (score + band label + icon), `DetailDrawer` (focus trap, Esc, returns focus), `ConfirmDialog` (optional required-reason textarea), `Toast`, `LoadingState`, `EmptyState`, `ErrorState`, `ExportButton` (busy/disabled), `DemoBadge`, `ScopeNote` (renders the API `scope`: date range, filters, data sources), `NoteForm`, `NotificationItem`, `ProgressBar`, `Tabs`, `Money`/`IstTime` helpers. **Status and risk are never colour-only**: always text + icon + tint.

### 8.7 Data layer
`services/api.js`: axios instance (`baseURL=VITE_API_BASE_URL`), attaches `Authorization: Bearer`, normalises the backend error shape into `{code,message,details,requestId}`, handles 401/403/network. One service module per backend area (§4). `hooks/useApi` → `{data, loading, error, reload}` with `AbortController` cancellation on unmount/param change; `useDebounce` (search 300 ms); `usePolling(fn, ms, {pauseWhenHidden})`; `usePermissions()`. **No page contains literal data arrays for display** — only services. Downloads (CSV/PDF) fetch as `blob` with the auth header and save via an object URL.

### 8.8 The 13 pages

Open each page's Stitch HTML while building it. Copy layout, spacing, copy and component look from it; wire every data element to the API in §6; apply the "traps to fix" (D-xx).

**P1 · Sign In** — `AuthLayout` split: dark-forest brand panel (tagline "Clarity across every payment rail and risk signal.", short supporting copy) + form card "Welcome back / Sign in to your payment intelligence workspace.". Fields: Work Email, Password (Eye/EyeOff toggle), Remember this device, "Forgot password?" (opens a modal: *"Password resets are handled by your administrator"* — no email service exists), Sign In. Client validation: valid email, password ≥ 8 chars (mockup copy: "Please enter a valid corporate email and password (min 8 characters)."). Server `401` → inline alert **"Authentication failed — Invalid email or password."** (never reveal which). `429` → show retry time. Loading/disabled button; `autocomplete="username|current-password"`; Enter submits; success → `returnTo` or `/overview`. **Traps:** D-09 (remove SOC2/ISO/SLA/"8 Active"/latency/94.24% claims; no pre-auth API calls; "Test Error State" and "Demo Analyst" hint only under `import.meta.env.DEV`).

**P2 · Overview** (`/analytics/overview`) — Header "Payment Intelligence Overview" (+ subtitle), actions **Refresh Data** (refetch + "Last updated hh:mm IST"), **Export Dashboard** (creates a `MONTHLY_PAYMENT_PERFORMANCE` report for the current filters → CSV download), **View All Transactions**. Two large cards: *Total Transaction Value* (with previous-period line) and *Payment Success Rate* (scope caption "excludes pending & flagged"; target line shown only if `kpi_targets.success_rate_pct` is configured — otherwise hidden); four small cards: Total Transactions, Successful, Failed Payments, **Potential** Fraud Alerts (deltas; inverted tone for failed/alerts). Panels: Transaction Volume Over Time (successful vs failed, daily IST), Payment Status Distribution (donut + 4-status legend with counts), Payment Failure Reasons (bars with count and %, "Unspecified" bucket), Fraud Risk Distribution (Low/Medium/High/Critical over **scored** transactions, with scored/unscored counts), Failed Payment Hotspots (callouts, min-volume guarded), Payment Method Performance, Recent Transactions (5, links to the drawer), Latest Fraud Alerts (3), Top-Performing Merchants (3). KPI cards and chart segments **link into** filtered views (e.g., Failed → `/transactions?status=FAILED&…`). Viewer role: Recent Transactions and Latest Alerts are omitted. **Traps:** D-03 (success-rate math), D-02, D-11, D-28.

**P3 · Transaction Explorer** (`/transactions`) — Header "Transaction Explorer" + subtitle; actions **Columns** (popover; persisted per user in `localStorage` with try/catch) and **Export CSV** (current filters; shows row count; confirm when > 100,000). Count strip: Total / Successful / Failed / Pending / Flagged for the current filters (clickable status chips). Filter bar: search (TXN ID / customer / merchant), Transaction ID, Customer ID, Merchant, Method, Status, Risk level (labels built from live bands), Amount min/max, date range, data source, **Reset Filters**. Table: TXN ID (mono), Customer, Merchant, Amount (right-aligned), Method, Status badge, Risk (`RiskBadge` or `—` when unscored), Actions (**Inspect**/Details). Sort by time, amount, risk; pagination "Showing 1–25 of N" + page size; all state in the URL. **Detail drawer:** id, amount with decimals, IST timestamp, status; Merchant (name + id), Method + Provider, Customer ref, Device ref + type, State; **Transaction Timeline** (§6.4.5 — stored timestamps only); **ML Risk Evaluation** card (model + version, risk score, "Fraud probability" only if calibrated, top contributing factors, anomaly score shown **separately**); **Open Investigation** (needs `cases:write`; if a case exists it reads "Open CASE-xxxx"). **Traps:** D-17 (no card digits), D-04, §6.4.5 (no invented gateway steps).

**P4 · Payment Failure Intelligence** (`/payment-analytics`; `/analytics/failures`) — Actions: **Drill-down Failed TXNs** (→ Explorer with equivalent filters), **Export Failure Report** (`PAYMENT_FAILURE_ANALYSIS` → CSV). Filters: date range, payment method, merchant category, failure reason, **region** (options from the data, not a fixed three). KPIs: Total Failed Payments, Failure Rate (Δ in pp), Est. Failed Value (+ average per failed txn), Top Failure Reason (share), Avg Daily Failures (+ peak day). Panels: Failure Trends Over Time (daily failure-rate line with spike markers), **Data-Driven Insights** (rule-based cards, §6.4.6, each with evidence and a drill-down link; badge "RULE-BASED", not "TELEMETRY"), **Hourly Failure Heatmap (IST)** (12 two-hour cells, caption "Peak: …" computed, toggle for day×hour, "insufficient data" cells, a text/pattern cue besides colour), Payment Provider Performance (provider, latency if present, failure rate). Add (per spec §5 Page 4 dimensions) compact bar charts: failure reasons, failure rate by method, top merchants by failed value. Failure reason is shown only when supplied. **Traps:** D-02 (no HDFC/RazorpayX/NPCI), D-30.

**P5 · Fraud Detection Intelligence** (`/fraud-detection`; `/analytics/fraud`, `/fraud/alerts`) — Subtitle keeps *"Flagged items require analyst review."* Action **Export Alerts**. KPI strip: Flagged Transactions (+ % of volume), High-Risk Transactions (caption `Risk Score ≥ {high_min}` from settings), Avg Fraud Risk Score, Confirmed Fraud Cases (**"Analyst-verified only"**), Pending Investigations (SLA caption from settings + breaching count). Panels: **Transaction Amount vs Risk Score** (Recharts `ScatterChart`, x risk 0–100, y amount; band reference lines; **shape + colour** by band; "n of N shown" when sampled; point click → drawer; badge "ML SCORING"); **Risk Level & Anomaly Breakdown** (by payment method, by merchant category, anomaly-score histogram captioned *"Anomaly score (0–1) — not a fraud probability"*); **Active Fraud Alerts Queue** (subtitle "Flagged for review — not auto-confirmed"): filters risk level/model/status/source/date + search "Search TXN ID, Customer…"; columns TXN ID, Customer, Amount, Risk Score (supervised; `—` for anomaly/manual alerts, which show an "Anomaly"/"Manual" tag and a separate anomaly-score cell), Model (name + version), Risk Level, Status (Pending Review / Under Review / Confirmed Fraud / False Positive / Closed), Action **Investigate** (fraud analyst/admin: opens or creates the case and navigates to `/investigations?case=…`; others see **View**). Info note for D-27 (in-sample history). **Traps:** D-04, D-06, D-20.

**P6 · Investigation Center** (`/investigations`; `/investigations*`) — Two-pane: **queue** (title "Investigation Queue (N Open)", view select All Open Cases / Under Review / Critical Priority, plus "My cases") with columns Case ID, TXN ID, Risk, Amount, Analyst (name or Unassigned), Priority (`P1 CRITICAL`…), Status; **case detail** for the selected row (`?case=`): header `CASE-… · TXN-…`, amount · merchant, status badge, SLA chip (time left / breached); *Customer Summary* (id, "n txns (30d) · m prior failed"), *Device Summary* (id, new-device flag, geo-jump text **only when the data supports it**), *ML Model Explanation* (model/version, score, top contributing factors with the caution "associations, not causes"), mini timeline, **notes** list (author, time, type) + **Add Investigation Note** form. Actions: assign (select analyst / "Assign to me"), priority, status transitions per §6.4.3, **Mark False Positive** and **Confirm Fraud** (enabled only for `cases:disposition`, otherwise disabled with an explanatory tooltip). Both open the `ConfirmDialog` — *"Confirm Fraud Disposition: Confirming fraud on CASE-xxxx will update the permanent audit log and record an analyst-confirmed label for this transaction. It does not trigger automatic retraining. Proceed only if verified by evidence."* — with a **required reason** (≥ 10 chars), Cancel, Confirm. Handle `409` (stale) by refetching with a toast. Poll the queue every 30 s (pause when the tab is hidden). **Traps:** D-25 (the mockup's "feeds ML retraining labels" is reworded), D-15 (Alex Morgan is not a fraud analyst).

**P7 · Customer Intelligence** (`/customers`; `/analytics/customers`) — KPIs: Total Active Customers (+Δ), Repeated Failure Customers (caption "≥ 3 failed txns in 7d"), Unusual Behaviour Patterns (caption from the configured rule set), Avg Transactions / Customer (+ avg ticket). Panels: Customer Risk Segmentation (Low/Medium/High + Unscored), Device Usage Distribution ("by transaction share"), New vs Returning Customers (definition in a tooltip). Table "Customer Profiles (Anonymized)" with the note "No PII or banking credentials are stored" and columns Customer ID, Total TXNs, Total Value, Failed, Devices, Avg Amount, Risk; search by ID; sortable; paginated. Row click → "Anonymized Profile" panel: risk badge, Account Age, Primary Region (state/city), Linked Devices (count + "new"), Open Cases (links). Show only what the schema holds.

**P8 · Merchant Performance Intelligence** (`/merchants`; `/analytics/merchants`) — KPIs: Total Merchants, Active Merchants, Merchant Value, Avg Success Rate ("pooled"), Elevated Failure Rate (count; clicking filters the table). Filters: category select (All Categories + the five) and "Search merchant…". Charts (spec §11): success vs failure comparison (top merchants), volume ranking, fraud alert rate. **Merchant Directory & Reliability** table: Merchant ID, Name, Category, Volume, Success Rate, Failure Rate, **Fraud Alert Rate** (tooltip shows the denominator; labelled "alerts, not confirmed fraud"), Avg Ticket; sortable, **paginated over all merchants** (the mockup shows only "Top 5 featured"); row → drill-down drawer (trend, failure-reason distribution, alert rate, top methods).

**P9 · ML Model Intelligence Lab** (`/ml-lab`; `/models*`) — Actions **Download Results** (CSV) and **Deploy Selected Model** (admin only). Replace the "DEMO MODE · SAMPLE METRICS" chip with a truthful dynamic chip: *"Measured on synthetic demo data"* (or *"No experiments yet"*). **Experiment & Training Controls:** state chip (READY / TRAINING n% / FAILED), Dataset (from `/models/datasets`, with rows/positives), Target Variable (`is_fraud`, read-only), Test Strategy (time-based default; time-CV; stratified 80/20 + 5-fold with a "may leak temporal patterns" warning), Primary Metric (PR-AUC / F1-Score / ROC-AUC), model checkboxes, "Include analyst-confirmed labels" toggle (with the selection-bias note), **Train Models** → `202` then poll `/models/experiments/{id}` every 2 s; the progress bar shows the real `current_step`. **Supervised Classifiers (Fraud Probability)**: rows for the 5 models (Logistic Regression, Decision Tree, Random Forest, XGBoost, K-Nearest Neighbors) with status (DEPLOYED/READY/FAILED/skipped + reason), version, measured PR-AUC; radio to select for deploy. **Unsupervised Detectors (Anomaly Score)**: IF/LOF/DBSCAN with stored hyper-parameters, status (ACTIVE/READY/"Offline analysis only"), caption *"Outputs anomaly score (0–1), not fraud probability"*. **Supervised Model Comparison** table (Model, Precision, Recall, F1, ROC-AUC, PR-AUC, Time = train s · inference ms/1k): all models incl. KNN or its skip reason; best-per-column marked with a ▲ + bold (not colour alone); the heading states dataset, test-split size and positives, and shows the synthetic warning chip. Below: **ROC and PR curves** (LineChart), **Confusion Matrix** for the selected model (TN/FP/FN/TP with counts and rates, decision threshold), **Top Features** (importance bars; caption "Importance ≠ causation"). A separate **Anomaly detector benchmark** table (vs labels, `benchmark_only`). Deploy flow: `ConfirmDialog` showing candidate vs current metrics/versions and the immediate effect ("new scoring only; existing predictions are kept") + note. Honest empty state when nothing has been trained. **Traps:** D-05, D-06, D-24; no literal metrics, versions (`v2.4.x`), dataset names or progress numbers.

**P10 · Live Transaction Monitoring** (`/monitoring`; `/monitoring/*`) — Banner/label: **"Simulated stream — not a real bank or payment-gateway feed."** Controls: **Pause/Resume Monitoring** (label toggles; `monitoring:control`, others see state only), Speed select (1x Normal / 2x Fast), **Clear View** (client-side only; the stream keeps its `seq`). Status cards: System Status (from `/health`), Monitoring Status (`ACTIVE · STREAMING` / `PAUSED` / `CAP REACHED` / `ERROR`), Last Updated (IST), Transactions / Min (events in the last 60 s), Open Alerts. **Live Transaction Stream** table (label "SIMULATED TELEMETRY"): Transaction ID, Amount, Merchant, Method, Status, Risk Score, Timestamp (HH:MM:SS IST); newest first, capped at 200 rows; **upsert by `transaction_id`** (no duplicates; status/risk updates change the existing row); new/updated rows highlight briefly (respect `prefers-reduced-motion`); high-risk rows carry a badge. Poll `/monitoring/stream?after_seq=` every 2 s (every 10 s while paused; pause polling when the tab is hidden); handle `reset:true`; after 3 consecutive failures show "Disconnected — retrying" and keep the last good rows. Add a small volume-trend chart (events per 10 s, from received events) and a "Recent risk alerts" list (spec §11). **Traps:** D-11, D-21.

**P11 · Reports & Intelligence** (`/reports`; `/reports*`) — Config card: Report type (the 7 types), Date range ("Last 30 days (Nov 10 – Dec 09)" rendered from real dates, Last 7 days, Custom), Merchant, Payment method; **Generate Report** (`reports:generate`; progress/disabled state); **Export CSV** / **Export PDF** (enabled once a report exists; blob download). Output: report header (title, generated at IST, range, filters, **data-source composition**, a visible banner when simulated/synthetic data is included), KPI summary, **Key Findings & Financial Impact** (computed, each with a formula tooltip and any assumption printed — D-10), **Recommended Operational Actions** (numbered; evidence; "Suggested · requires human review"), tables. A "Previous reports" list (re-open / download). **Traps:** D-10, D-02.

**P12 · Notifications Center** (`/notifications`; `/notifications*`) — Subtitle: *"Fraud alerts, failure spikes, ML training updates and system notices."* (it is polled, not real-time). Tabs: All (n), Critical Fraud, Failure Spikes, ML Models (counts from the API); **Mark all as read** (applies to the current tab's category); items: category icon, severity badge (text), title, message, relative time (absolute IST on hover), unread indicator (dot + bold + visually-hidden "Unread"), action link (Open Case / Inspect Spike / View Metrics → `deep_link`); clicking marks read (optimistic, rolls back on error); "Load more"; empty states; the topbar badge updates immediately via `NotificationContext`.

**P13 · Settings** (`/settings?tab=…`) — Left tab list (7, D-13). **My Profile:** Full Name editable; email read-only; Role read-only (admins change roles in User Management); **Save Profile** / **Cancel** (resets to server values), dirty-state tracking. **Risk Threshold & Model Configuration** (admin edits; others read-only with a note): High-Risk Flag Threshold (0–100) → `risk.high_min`, Critical Escalation Threshold → `risk.critical_min`, Medium band start, **live band preview** while typing, field-level server validation messages; anomaly alerts toggle + percentile; SLA hours; failure-spike thresholds; report assumption (retry recovery rate, labelled "assumption"); *active models are shown read-only with a link to the ML Lab* (deploy happens in exactly one place). **API Configuration** (admin): "Demo Ingestion API Key" shown as prefix + last4, rotated-at/by, **Rotate Key** → confirm → one-time reveal modal with copy button and "will not be shown again", curl example for `POST /api/transactions/ingest`, label "not a payment-gateway credential" (D-14). **Recent Audit Logs:** latest 10 as sentences built from action + entity (e.g., "Alex Morgan updated risk thresholds · 08 Dec 2026, 18:45 IST") with "View all" (paginated, filterable; admin all, others own). **Account Security:** change password. **Notification Preferences:** per-category toggles. **User Management & Roles** (admin): list, create/edit drawer (name, email, role, active, temporary password + `must_change_password`), last-admin protection.

### 8.9 Chart standards (Recharts)
Wrap every chart in `ChartCard` with title, optional subtitle, loading skeleton, empty state, error + retry. Always: `ResponsiveContainer`, axis labels/units, tooltips formatted with §8.4 utilities, legend when there is more than one series. Colours from a single `utils/chartColors.js` mirroring the tokens: success → sage, failed → coral, pending → dusty blue, flagged → champagne, ML/anomaly → `ml-purple`. **Colour is never the only encoding** (labels, shapes, patterns, values). Each chart has an `aria-label` and a visually-hidden one-line summary; wide tables for data-heavy charts offer "View as table". Heatmap = CSS grid (as in the mockup), not a chart lib.

### 8.10 Responsive, accessibility and fidelity QA
- **Viewports:** 1920, 1440, 1280, 768, 430, 375. Below `lg` the sidebar becomes an off-canvas drawer; KPI grids stack (`1 → sm:2 → lg:3–4`); tables scroll horizontally (or compact cards `< md`); touch targets ≥ 40 px; **no horizontal page scroll at 375 px**.
- **A11y:** landmarks (`header/nav/main`), skip-to-content link, visible focus, labelled inputs, `scope="col"`, `aria-sort`, drawer/dialog focus trap + `Esc` + focus return, `aria-live` toasts, `prefers-reduced-motion`. **Gate:** `@axe-core/playwright` run on all 13 pages → **zero serious/critical violations**.
- **Fidelity procedure per page:** screenshot the Stitch HTML and your React page at 1440×900 (browser tool or Playwright → `screenshots/compare/<page>-{stitch,react}.png`) and check grid, spacing, type tokens, colours, radii, badge styles and copy. Deliberate deviations are exactly those in §2 and must be listed in `docs/DECISIONS.md`.

---

## 9. Phased execution plan with verification gates

**Reading guide.** Read the whole file once at the start. After that, at the start of each phase re-read only the sections listed here (plus the Stitch HTML for the pages involved):

| Phase | Re-read |
|---|---|
| P0 | §0, §3, §4 |
| P1 | §1, §5, §6.1–6.3, §6.7–6.8, Appendix B |
| P2 | §5, §6.3 (transactions rows), §6.4.1, §7.1, Appendix C |
| P3 | §8.1–8.7, §8.10, Appendix A |
| P4 | §6.5, §8.8 (P2, P3, P4, P7, P8), §8.9 |
| P5 | §7 (all), §8.8 (P9) |
| P6 | §6.4.2–6.4.5, §8.8 (P5, P6) |
| P7 | §6.4.4, §6.4.7, §6.6, §8.8 (P10–P13) |
| P8 | §10, §11, Appendix D |
| P9 | §12, §13 |

Run phases in order. A phase ends only when its **gate** passes; record evidence in `docs/PROGRESS.md` and commit (`git commit -m "<phase>: <summary>"`). If a gate cannot pass, stop, write the blocker and your diagnosis in PROGRESS.md under *Known issues*, and either fix it or apply §0.5.

**`docs/PROGRESS.md` template (create in Phase 0, update after every phase)**

```markdown
# PayGuard build progress
Last updated: <IST timestamp>
| Phase | Status (todo/doing/done/blocked) | Gate evidence (commands → result) | Commit |
|---|---|---|---|
## Known issues
## Deviations from spec/mockups (reference D-xx)
## Resume here (next concrete step)
```

### Phase 0 — Discovery and scaffolding
**Do:** §3.2 in full (locate inputs, copy design files and spec, tool versions, venv, `.gitignore`, `.env` verification, `.env.example` files, `check_db`, PROGRESS/DECISIONS files). Read every Stitch HTML file once to confirm the §8.8 summaries match; note any difference in DECISIONS.md.
**Gate:** `python -m scripts.check_db` prints `OK` and **no URI**; `git check-ignore backend/.env` returns the path; all 13 HTML files exist in `design-reference/stitch/`; PROGRESS.md exists.

### Phase 1 — Backend foundation, auth, RBAC, audit
**Do:** `config.py`, Mongo module, validators + indexes + `init_db` (§5), counters/ID helper, error handlers, request-ID/logging/security middleware, health, `users` + auth (login/me/logout/change-password), permissions map (Appendix B) + `require_permission`, login rate limit, audit service, settings service with defaults/validation (§6.8), user-management endpoints, seed-users script, pytest scaffolding with the **test-database guard** (§3.4).
**Gate:** `pytest -q` green, including: login success/failure (same message for unknown/inactive/wrong password), token revocation after logout, deactivated user rejected immediately, **RBAC denial matrix** (every protected route × every role → expected 200/403), "every route declares a permission" test, error-shape test (422/401/403/404/409/500), audit entry for login/logout/user changes, hashing self-test, indexes-exist test, `init_db` run twice with no error. `uvicorn app.main:app` starts; Swagger lists the Phase-1 endpoints; `curl /api/health` → `ok`.

### Phase 2 — Data layer: generator, import, transactions API
**Do:** `data_gen` + `generate_demo_data` (§7.1) with self-checks; merchants + settings seed; `seed_all.py --skip-ml` path; import service/endpoints (§6.4.1) incl. error report; transactions list/detail/export/filter-options/ingest (API-key auth may stay a stub until Phase 7, but the route and auth dependency exist); `dataset/README.md`; `dataset/sample/` CSVs — one valid, one `invalid_rows_demo.csv` with deliberate errors (bad amount, bad timestamp, duplicate ID, unknown status, a `card_number` column variant tested separately).
**Gate:** same seed → identical output (checksum test); generator self-checks pass; seed into Atlas completes (30,000 rows); filters/search/sort/pagination tests (incl. IST date boundaries and anchored-regex search by `TXN-`/`CUST-`/merchant name); import tests (accepted/rejected/duplicate counts, error CSV downloadable, oversize and wrong-type rejected, **card-data column rejected**, CSV-injection cells neutralised); `explain("executionStats")` on a date-ranged `transactions` query shows `IXSCAN` (paste the winning-plan summary into `database_schema.md`); **no-shortcut check** (status-only model PR-AUC < 0.10).

### Phase 3 — Frontend foundation and Sign In
**Do:** Vite app; design-system port (§8.2); shell/layout/routes/guards for **all 13 routes** (pages not yet built render a clearly marked `PagePlaceholder` that lists in PROGRESS.md which phase will replace it); shared components (§8.6); data layer (§8.7); formatting utils with unit tests; Sign In page; auth context; `/auth/me` flags → Demo badge.
**Gate:** `npm run check` green; Sign In works against the running API (Playwright: success, wrong password, validation errors, redirect with `returnTo`, logout); protected routes redirect when unauthenticated; role-gated nav hides items per role; a unit test asserts the Tailwind colour keys equal those in the Stitch config; `formatINR/Compact/Percent/Delta` tests (incl. `null`/`NaN`/0 handling).

### Phase 4 — Analytics APIs + Explorer, Overview, Failures, Merchants, Customers
**Do (build in this order, each as a vertical slice):** Transaction Explorer (+ drawer, export) → Overview → Payment Failure Intelligence (+ insights engine) → Merchant Analytics → Customer Intelligence. Risk fields show "Unscored" until Phase 6 — that is correct, not a bug.
**Gate:** analytics tests compare each endpoint against an **independent pandas computation** on the seeded sample (KPIs, success/failure rate excluding PENDING/FLAGGED, IST day/hour bucketing, previous-period deltas with `null` on zero, merchant elevated-failure rule, new-vs-returning definition); permission-trimmed responses (viewer gets no `recent_transactions`/`latest_alerts`); a screenshot comparison against the Stitch HTML at 1440×900 for each of the five pages recorded under `screenshots/compare/`; all filters update every chart/table on the page consistently (Playwright); empty/loading/error states exercised; index use verified for the main aggregations.

### Phase 5 — Machine learning
**Do:** feature engineering (batch + online from one implementation), preprocessing, supervised + anomaly training, calibration, evaluation, registry/artifacts/deploy, job runner, model endpoints, ML Lab page, `seed_all.py` ML steps, notebooks 01–06, `ml_methodology.md`.
**Gate:** **parity test** (batch vs online features), `FORBIDDEN_FEATURES` test, split-ordering test (`max(train_t) ≤ min(val_t) ≤ min(test_t)`), "preprocessing fitted on train only" test (e.g., scaler mean equals the train-split mean), calibration API test on the installed scikit-learn; end-to-end training via the API on the seeded data → `model_metrics` rows with **measured** values for all five supervised models (or a recorded skip reason for KNN) and the anomaly detectors; artifact SHA-256 verified on load; deploy + rollback tested (previous model returns to `READY`); training does not block other requests (poll `/health` during a run); DBSCAN is `NOT_DEPLOYABLE`; the sanity gate in §7.4 passes or is documented; notebooks run clean with `jupyter nbconvert --execute` and notebook 06 numbers equal `model_metrics`; ML Lab page renders real results and an honest empty state when none exist.

### Phase 6 — Fraud workflow
**Do:** scoring service, alert creation/dedupe/escalation, FLAGGED hold and restore, auto-case policy, investigation service (state machine, notes, dispositions, label write-back), Fraud Detection page, Investigation Center, `POST /fraud/predict`, `analytics/fraud`, alert export, notifications for critical alerts, remaining ML seed steps (score all seeded rows with `eval_split`).
**Gate:** predictions are **append-only** (rescoring adds a document, never edits one); supervised and anomaly predictions are separate documents with the other quantity `null`; concurrent scoring of the same transaction yields **one** alert; FLAGGED set on SUCCESS/PENDING, never on FAILED, restored on false-positive; state-machine tests (every valid and invalid transition); disposition requires `reason`, needs `cases:disposition` (financial analyst → 403), sets `is_fraud` + `label_source`, writes audit entries; stale `expected_updated_at` → 409; a model score alone **never** produces `CONFIRMED_FRAUD`; spec acceptance scenarios 5–8 pass as API tests and in the browser.

### Phase 7 — Operations: monitoring, notifications, reports, settings, ingestion key
**Do:** simulator + stream + pause/resume/speed/cap; notification service/triggers/preferences + failure-spike scheduler; report builders + CSV/PDF + Reports page; Settings page (all 7 tabs) incl. user management, risk-threshold editor with live preview, API-key rotate + working `/transactions/ingest`; replace every `PagePlaceholder`.
**Gate:** simulator tests (start/pause/resume/speed, **no duplicate IDs**, `seq` monotonic, `reset` flag, cap auto-pause + notification, rows go through the production scoring pipeline); notification dedupe/read/read-all/ownership (404 on another user's); each report type generates, CSV passes the CSV-injection test, PDF text (via `pypdf`) contains the data-source banner/disclaimer; settings validation rejects `medium ≥ high ≥ critical` and out-of-range values with field-level errors; changing thresholds changes band labels everywhere without a deploy; the ingestion key works once rotated, the old key stops working, plaintext never appears in `GET /settings` or logs; **zero `PagePlaceholder` usages remain**; spec acceptance scenarios 9–14 pass.

### Phase 8 — Hardening and quality
**Do:** run the security checklist (§11); `pip-audit` and `npm audit` (triage, don't blindly upgrade); complete the test matrix (§10); Playwright E2E for all 14 scenarios; axe on all 13 pages; responsive pass at the six viewports; **hard-coded-literal audit** (Appendix D); performance pass (record request timings on the 30k seed: Overview, Explorer list, Failures; investigate anything over ~1 s with `explain`); lint/format (`ruff`, `black`, `eslint`, `prettier`).
**Gate:** `pytest` green (record coverage for `app/services` and `app/security`; target ≥ 75%, report the real number); `npm run check` green; Playwright suite green; axe → zero serious/critical; `scripts/audit_hardcoded` → zero hits; no secret in the git history (`git log -p | grep` for the Mongo host/JWT secret → none); `.env` not tracked.

### Phase 9 — Documentation, screenshots, final verification
**Do:** §12 deliverables; capture screenshots for all 13 pages at desktop (1440), tablet (768) and mobile (430); write `demo_guide.md`; do a **fresh-clone smoke test** (new clone → new venv → `pip install -r requirements.txt` → `npm ci` → `init_db` → `seed_all` → start both servers → run the E2E suite) and fix whatever breaks; write the final report (§13).
**Gate:** the fresh-clone smoke test passes from the README alone; every Definition-of-Done item has evidence; the final report is written and honest.

---

## 10. Testing matrix

Backend: `pytest` + FastAPI `TestClient`/`httpx`, against `MONGODB_TEST_DATABASE` (guard in `conftest.py`; each test module creates its own data and cleans up). Frontend: Vitest + React Testing Library + MSW. E2E: Playwright against the real stack with a seeded test database. Spec §17 is the baseline; the rows marked **★** are cross-cutting **domain-rule tests** that must exist.

| Area | Must cover |
|---|---|
| Auth & RBAC | success/failure, generic error, rate limit, logout revocation, inactive user, **every route × every role** matrix, deny-by-default walk of the router table |
| Upload/import | validation, duplicates, size/type limits, bad rows reported (not dropped), card-column rejection, CSV-injection |
| Transactions | filters, search, sort whitelist, pagination limits, IST boundaries, export respects filters |
| Analytics | KPI formulas vs independent pandas reference, previous-period null on zero, permission trimming, scope/demo flags |
| Fraud | prediction response schema, alert creation + dedupe (concurrent), escalation, FLAGGED hold/restore |
| Investigations | transitions, disposition rules, label write-back, 409 on stale update, notes limit, audit trail |
| Notifications | triggers, dedupe, prefs, read/unread/read-all, ownership |
| Reports | each type, CSV/PDF export, banner for simulated data, assumptions printed |
| Settings | validation, role restrictions, audit entry with changed keys only, API key lifecycle, key never returned |
| ML | parity, forbidden features, split order, fit-on-train-only, calibration, artifact hash, deploy/rollback, job progress |
| Frontend | all 13 routes load, nav, protected redirect, search/filter→results, sort/paginate, drawer shows the selected record, chart empty/loading/populated, forms validate, advertised buttons act, formatting utils, enum parity with backend |
| E2E | the 14 acceptance scenarios (§13.3) |
| ★ Domain | (1) `is_fraud` independent of status: generator order + shortcut test; (2) no code path sets `is_fraud` from `transaction_status`/`failure_reason` (static test over the source); (3) PENDING/FLAGGED excluded from success rate; (4) predictions append-only; (5) anomaly prediction has `fraud_probability = null`; (6) a model never sets `CONFIRMED_FRAUD`; (7) risk bands follow settings; (8) FAILED import rows without a reason keep `failure_reason = null`; (9) responses and logs never contain `password_hash`, tokens, API-key hashes, or the Mongo URI; (10) NoSQL-injection strings in search/params are treated literally or rejected; (11) responses carry `contains_simulated_data` when applicable |

---

## 11. Security checklist (spec §15 → implementation → proof)

| Requirement | Implementation | Proof |
|---|---|---|
| Modern password hashing | bcrypt cost ≥ 12; self-test at startup | unit test |
| HTTPS in deployment | documented; app sets no insecure cookies (none used) | docs |
| Secrets only in env | `config.py`; `.env` ignored; `.env.example` placeholders | `git check-ignore`, history grep |
| Backend RBAC | `require_permission` everywhere, deny-by-default | matrix test |
| Validate/sanitise uploads | size/type/row caps, header whitelist, no card columns, CSV-injection-safe output | import + export tests |
| No card number/CVV/PIN/OTP/credentials | schema has no such fields; importer rejects them | test |
| Anonymised IDs; limited personal data | no names/emails/phones for customers; coarse location | schema review |
| No secrets in logs | redaction filter | log-scan test |
| Audit important actions | §6.7 catalogue; append-only | audit tests |
| CORS restricted | `FRONTEND_ORIGIN` only | test with a foreign origin |
| Token practice | short-lived JWT, `jti` revocation, DB user reload per request | tests; D-22 documented |
| Rotate exposed credentials | docs + rotate endpoint for the ingestion key | test |
| Least-privilege DB user | human checklist (§3.1); README | docs |
| Rate limits | login, upload, ingest, rotate, train | tests |
| NoSQL injection | typed params only; `re.escape` on text search; reject keys containing `$`/`.` in any JSON body field names that reach Mongo | test (★10) |
| Pickle safety | models loaded only from `MODEL_DIRECTORY` after SHA-256 check | test |
| Security headers | nosniff, frame deny, referrer policy | test |

---

## 12. Documentation and demo deliverables

- **`README.md`**: what PayGuard is (and that data is synthetic); prerequisites; **setup** (venv, `pip install`, `.env` from `.env.example`, `npm ci`); **run** (init, seed, start backend/frontend, URLs); seed options; credentials (printed once by the seed; or the `SEED_PASSWORD_*` the human set); tests (`pytest`, `npm run check`, Playwright); dataset notes; API overview + link to `/docs`; demo walkthrough pointer; troubleshooting (Atlas IP allow-list, URI encoding, bcrypt/passlib, Windows `spawn` note); Atlas free-tier size note; limitations (simulated stream, synthetic labels, single-process simulator/rate limiter).
- **`documentation/`** — `architecture.md` (layers, data flow, scoring pipeline, token model + XSS trade-off, simulator), `database_schema.md` (every collection, field table, validators, indexes, `explain` evidence, the `latest_prediction` cache), `api_documentation.md` (every endpoint with permission, params, example request/response, error shape — generated from OpenAPI then curated), `ml_methodology.md` (§7.10), `testing.md` (strategy, how to run, **actual results**), `demo_guide.md` (the 14 scenarios as click-by-click steps with expected results and which role to use).
- **`dataset/README.md`**: source (synthetic generator + version/seed), licence statement (own work; no third-party data), column dictionary incl. which fields are synthetic, label definition and `label_source`, class balance, limitations (patterns are injected by the generator; metrics are not real-world).
- **Screenshots:** `scripts/capture_screenshots.mjs` logs in and saves 13 pages × (1440, 768, 430) into `screenshots/`.
- **Commit hygiene:** conventional messages, one commit per phase minimum, no secrets, no `dist/`/`node_modules/`/`.venv`.

---

## 13. Definition of Done and the final report

### 13.1 Checklist (spec §22) — each item needs **evidence** (test name, command output or screenshot) in the final report

- [ ] All 13 screens implemented as navigable React pages (no placeholders).
- [ ] Approved PayGuard design system used consistently (tokens ported; contrast corrections applied).
- [ ] FastAPI runs and exposes documented endpoints (33 spec + supporting).
- [ ] MongoDB Atlas connection works.
- [ ] Required collections, validators and indexes created.
- [ ] Authentication and backend role checks work.
- [ ] Transaction CSV import validates and stores records.
- [ ] Transaction Explorer supports search, filters, sorting, pagination, drawer, CSV export.
- [ ] Overview and all analytics use backend/database data.
- [ ] Payment failures analysed independently from fraud.
- [ ] A properly labelled dataset is used for supervised fraud training (label provenance documented).
- [ ] At least two supervised models trained and compared on the same split (target: all five).
- [ ] At least one anomaly detector evaluated separately.
- [ ] Model metrics are measured and stored, not hard-coded.
- [ ] Fraud predictions can create reviewable alerts.
- [ ] Investigation notes and dispositions persist.
- [ ] Customer and merchant analytics available.
- [ ] Live monitoring clearly identified as simulated.
- [ ] CSV/PDF report export works.
- [ ] Notifications and settings persist.
- [ ] Important actions are audit-logged.
- [ ] No real payment secrets or sensitive card data stored.
- [ ] README includes setup, run, dataset, API and demo instructions.
- [ ] Tests cover core workflows.

### 13.2 Final report (write to `docs/FINAL_REPORT.md` and print the summary)

1. **Summary** — what was built, in five lines.
2. **How to run** — the exact commands (verified in the fresh-clone test).
3. **Verification evidence** — per phase gate and per DoD item: ✅ verified (how) / ⚠️ partial (what's missing) / ❌ not done (why). Include test counts and results, E2E results, axe results, audit-script result.
4. **Measured ML results** — the real numbers from `model_metrics` (dataset, split sizes, positives, every metric, training times), the leakage sanity check outcome, and the explicit statement that results are on **synthetic** data.
5. **Deviations** — every departure from the spec or mockups, referencing D-xx.
6. **Known issues and limitations** — honest list (single-process simulator/rate-limiter, token-storage trade-off, synthetic labels, anything unfinished).
7. **Suggested next steps** — e.g., httpOnly-cookie auth, real feed integration, scheduled retraining with review.

**Honesty rules:** never write "all tests pass" without having run them in this session and quoted the result; never state a metric you did not read from the database; never mark an item ✅ because the code exists — mark it ✅ because you ran it.

### 13.3 The 14 acceptance scenarios (spec §17.3) — each becomes a Playwright spec and a `demo_guide.md` section

1. Sign in as an authorised user. 2. Open Overview; KPIs match the selected period. 3. Search a transaction and inspect its details. 4. Filter failed transactions and open Failure Intelligence. 5. Generate/view a fraud prediction for an eligible transaction. 6. Open the corresponding alert in the Investigation Center. 7. Add a note and update the case disposition (as `fraud_analyst`). 8. Verify the action appears in audit logs. 9. Open Customer and Merchant Intelligence; aggregates match the API. 10. Run a model experiment and see **actual** metrics. 11. Pause and resume the simulator. 12. Generate a report; export CSV and PDF. 13. Mark a notification as read. 14. Update an authorised setting and verify it persists after reload.

---

## Appendix A — Icon map (Material Symbols in the mockups → Lucide, D-07)

Pick the closest Lucide icon and **verify each name exists in the installed `lucide-react`** (names have changed across versions; centralise them in `utils/icons.js` so one file absorbs renames).

| Material name | Where | Lucide suggestion |
|---|---|---|
| dashboard | Overview nav | `LayoutDashboard` |
| receipt_long | Transactions nav | `ReceiptText` |
| analytics | Payment Analytics nav | `ChartColumn` / `BarChart3` |
| security | Fraud Detection nav | `ShieldAlert` |
| fact_check | Investigation Center nav | `ClipboardCheck` |
| group | Customer Intelligence nav | `Users` |
| storefront | Merchant Analytics nav | `Store` |
| model_training | ML Model Lab nav | `BrainCircuit` |
| sensors | Real-Time Monitoring nav | `Radio` / `Activity` |
| summarize | Reports & Insights nav | `FileText` |
| settings | Settings nav | `Settings` |
| notifications | topbar bell | `Bell` |
| dock_to_right | sidebar collapse | `PanelLeftClose` / `PanelLeft` |
| menu | mobile hamburger | `Menu` |
| search | search inputs | `Search` |
| refresh | Refresh Data | `RefreshCw` |
| download | exports | `Download` |
| view_column | Columns | `Columns3` |
| visibility | password toggle | `Eye` / `EyeOff` |
| error | auth error | `CircleAlert` |
| warning | failure-spike item | `TriangleAlert` |
| gpp_maybe | critical-fraud item | `ShieldQuestion` (or `ShieldAlert`) |

## Appendix B — Permission matrix (single source: `security/permissions.py`)

| Permission | admin | fraud_analyst | financial_analyst | viewer |
|---|:-:|:-:|:-:|:-:|
| transactions:read / :export | ✓ | ✓ | ✓ | – |
| transactions:import | ✓ | – | – | – |
| analytics:read | ✓ | ✓ | ✓ | ✓ |
| customers:read | ✓ | ✓ | ✓ | – |
| fraud:read | ✓ | ✓ | ✓ | – |
| fraud:predict | ✓ | ✓ | – | – |
| cases:read | ✓ | ✓ | ✓ | – |
| cases:write | ✓ | ✓ | – | – |
| cases:disposition | ✓ | ✓ | – | – |
| models:read | ✓ | ✓ | ✓ | – |
| models:train | ✓ | ✓ | – | – |
| models:deploy | ✓ | – | – | – |
| monitoring:read | ✓ | ✓ | ✓ | – |
| monitoring:control | ✓ | ✓ | – | – |
| reports:read | ✓ | ✓ | ✓ | ✓ |
| reports:generate | ✓ | ✓ | ✓ | – |
| settings:read | ✓ | ✓ | ✓ | ✓ |
| settings:write (global) | ✓ | – | – | – |
| profile:write (self) | ✓ | ✓ | ✓ | ✓ |
| users:manage | ✓ | – | – | – |
| audit:read_all | ✓ | – | – | – |
| audit:read_own | ✓ | ✓ | ✓ | ✓ |
| notifications (own) | ✓ | ✓ | ✓ | ✓ |

UI consequences: the viewer sees Overview, Payment Analytics, Merchant Analytics, Reports (read), Notifications, Settings (own profile) and no "Export Dashboard" button; the financial analyst sees fraud alerts and cases read-only and sees the disposition buttons **disabled with a tooltip**. Keep the map in one file so the human can adjust roles without touching routes.

## Appendix C — Seed accounts and merchants

| Role | Name (fictional) | Email (RFC 2606 domain; validate with `check_deliverability=False`) |
|---|---|---|
| admin | Admin User | `admin@example.com` |
| fraud_analyst | Priya Nair | `priya.nair@example.com` |
| financial_analyst | Alex Morgan | `alex.morgan@example.com` |
| viewer | Viewer User | `viewer@example.com` |

Passwords: per §3.5. Featured merchants: MRC-101 UrbanCart (E-Commerce), MRC-102 QuickMart (Grocery), MRC-104 TravelNest (Travel), MRC-106 FoodSquare (Food Delivery), MRC-108 TechHub (Electronics); the other 35 are invented (IDs MRC-103, 105, 107, 109 … sequentially).

## Appendix D — Mockup literals to purge (hard-coded-literal audit)

`scripts/audit_hardcoded.py` scans `frontend/src/**` and `backend/app/**` (excluding `tests/`, fixtures and `design-reference/`) and **fails on any match** of: `1,42,850`, `142850`, `142.8k`, `94.24`, `48.62`, `1,34,620`, `134620`, `6,890`, `TXN-9842`, `CASE-409`, `CUST-4821`, `CUST-1904`, `CUST-3091`, `0.942`, `0.931`, `0.974`, `v2.4`, `pg_txns_nov_dec_2026`, `is_confirmed_fraud`, `RazorpayX`, `NPCI`, `HDFC`, `SOC2`, `ISO 27001`, `99.98`, `142/m`, `pg_live_`, `1.12 Cr`, `34.8 Lakh`, `46%`, `••4812`, `Tier-1`. Add any other literal you notice copied from a mockup. Legitimate prose in `docs/` or `documentation/` that *describes* the mockup is exempt.
