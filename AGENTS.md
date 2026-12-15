# PayGuard — standing rules for the coding agent

PayGuard is a full-stack payment-failure and fraud-pattern analytics platform:
React + Vite + Tailwind 3.4 + Recharts + Lucide (frontend) · FastAPI + PyMongo (backend) ·
MongoDB Atlas · pandas / scikit-learn / XGBoost (ML). Currency INR; store UTC, display IST.

## Read first, every session
1. `docs/PROGRESS.md` — where the build stands. Resume from the first incomplete phase.
2. `PayGuard_Antigravity_Master_Prompt.md` — the full build plan (table of contents at the top).
3. `documentation/PayGuard_Project_Requirements.md` — the functional spec (Phase 0 copies it there; before that, find it with a glob `**/*PayGuard*Requirements*.md`).
4. The matching Stitch screen in `design-reference/stitch/` (Phase 0 copies the 13 HTML files there; before that, glob `**/payguard_sign_in.html`) before building or changing any page.

In these files `§n` is a section of the master prompt; `spec §n` is a section of the requirements document.

## Precedence when sources disagree
1. Domain rules + security rules below (absolute).
2. "Resolved decisions" (D-xx) in the master prompt §2.
3. The requirements spec.
4. Stitch HTML — visual design only. Its numbers, names and claims are illustrative, not facts.
5. Anything unspecified: choose the simplest conventional option and add one line to `docs/DECISIONS.md`.

## Non-negotiable rules
- A failed payment is not fraud; a successful payment is not legitimate. Never derive `is_fraud` from `transaction_status` or `failure_reason`.
- Fraud scores are risk indicators. Only a human disposition (`admin` or `company` on own payments) can mark `CONFIRMED_FRAUD`.
- Supervised fraud probability and unsupervised anomaly score are different fields; never call an anomaly score a probability.
- No target leakage: features use only data available at the prediction time; preprocessing is fit on the training split only; resampling happens inside the training pipeline only; compare models on the same time-based split.
- Every number on screen comes from a MongoDB aggregation, a stored experiment result, or is clearly labelled demo/simulated. Never hard-code KPIs, chart values, model metrics, merchant rankings, or mockup literals.
- Fictional provider/merchant/bank names remain **only for the Demo company**. Real companies show their true source (`Your payment gateway`, `Uploaded file`, `Sent to PayGuard`) and are labelled `Your data`, never `SYNTHETIC DEMO` or `simulated` (`M-03`).
- Never store or log card numbers, CVV, PIN, OTP, passwords, or JWT/push-key plaintext (PayGuard push keys stay SHA-256 hash-only). Company gateway credentials are encrypted at rest with Fernet (`CREDENTIAL_ENCRYPTION_KEY`), never logged or returned in full (`M-02`).
- Authorization and tenant isolation are enforced by the backend on every protected route (`admin`, `company`, `M-01`); hiding a button is not security.
- Models are global, admin-trained and deployed on the Demo company's data only; real company data and labels are never used for training (`M-06`). Risk cut-offs and SLAs stay global and admin-controlled (`M-05`).
- Server-side pagination/filtering/aggregation; thresholds and limits are configuration, not magic numbers.
- Long jobs (training, big imports, gateway sync) run as background jobs with pollable status.

## Secrets and destructive actions
- `backend/.env` holds `MONGODB_URI` and other secrets. Never print, echo, log, commit or paste it. Only append missing non-secret defaults, a generated `JWT_SECRET`, or a missing `CREDENTIAL_ENCRYPTION_KEY` (`M-04`); never rewrite existing lines.
- Never commit `.env`, `uploads/`, raw datasets, or large model binaries.
- Tests run only against `MONGODB_TEST_DATABASE` (name must end in `_test`). Never drop a database. `--reset` flags touch only PayGuard collections in `MONGODB_DATABASE` and need `--yes-i-am-sure` when data exists.

## How to work
- Work phase by phase (P0–P9). A phase is done only when its gate passes — run it and record the evidence in `docs/PROGRESS.md`. Commit after each green gate. Never push unless asked.
- Build vertical slices: endpoint → test → page wiring.
- Do not claim anything works that you have not run. Report gaps honestly in `docs/FINAL_REPORT.md`.
- Pause and ask the human only for: missing/invalid `.env` or Atlas access after two diagnostics; destroying non-test data; third-party credentials or dataset-licence decisions; true requirement conflicts the precedence list cannot settle.

## Conventions
- Backend: layered (routers → services → database), Pydantic schemas for every endpoint, plain `def` handlers with sync PyMongo, one error shape `{"error":{code,message,details,request_id}}`, enums only in `app/schemas/enums.py`.
- Frontend: JavaScript (JSX), no inline data arrays in pages, data only through `src/services/*`, formatting only through `utils/format.js`, status/risk never colour-only, contrast-safe text tokens (see master prompt §8.2).
- Quality: `ruff` + `black`, `eslint` + `prettier`, `pytest`, `vitest`, Playwright.

## Commands (keep this section updated as the repo evolves)
- Backend: `cd backend && python -m scripts.check_db` · `python -m scripts.init_db` · `python -m scripts.seed_all` · `uvicorn app.main:app --reload` · `pytest -q`
- Frontend: `cd frontend && npm ci` · `npm run dev` · `npm run check` · `npm run test:e2e`

## Simplification
- PayGuard defaults to a **Simple** view (`ViewModeContext`, `Simple | Detailed` toggle in the topbar, `?view=detailed` URL override) with plain labels defined in `frontend/src/utils/labels.js` (`documentation/glossary.md`) and a fixed left sidebar shell (`DashboardLayout.jsx`). Detailed view restores every technical chart, column, and ML control without removing any backend rule or RBAC check. See `docs/SIMPLIFY_REPORT.md` and `docs/DECISIONS.md` (decisions `S-01`–`S-03`).
