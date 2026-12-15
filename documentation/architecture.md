# PayGuard System Architecture

PayGuard (**Payment Failure & Fraud Pattern Analytics Platform**) is a layered full-stack web application and machine-learning pipeline engineered for INR payment telemetry (UTC storage, `Asia/Kolkata` IST display).

## 1. High-Level Topology

```text
React 19 + Vite SPA (frontend/)
  ├── Tailwind CSS v3.4 (Stitch sage/slate palette) + Recharts + Lucide Icons
  ├── AuthContext (in-memory/sessionStorage JWT), FilterContext (URL-backed), NotificationContext, ToastContext
  └── Axios API layer (src/services/*) -> FastAPI Backend
         │
         ▼
FastAPI + Synchronous PyMongo API (backend/app/)
  ├── Middleware: X-Request-ID, JSON structured logging + secret redaction, CORS, security headers
  ├── Security: bcrypt cost>=12 auth, HS256 JWT + jti revocation, strict RBAC (permissions.py), sliding-window rate limits, SHA-256 ingestion API key
  ├── Routers (routes/*.py) -> Services (services/*.py) -> Database (database/*.py)
  ├── Background Jobs (jobs/runner.py): ProcessPoolExecutor (ML training against live Mongo) / ThreadPoolExecutor (I/O imports & in-memory fallback)
  ├── ML Pipeline (ml/*.py): Single-source feature engineering, time-based splits, calibration, XGBoost/RF/DT/LR/KNN + IF/LOF/DBSCAN
  └── Single-Process Simulator & Failure-Spike Scheduler (services/simulator_service.py)
         │
         ▼
MongoDB Atlas / PyMongo (`payguard_db` + `payguard_db_test` ending in `_test`)
```

## 2. Core Architectural Principles

1. **Strict Separation of Reliability vs Fraud (`D-03`, Rule 1):**
   - Payment reliability rates follow `SUCCESS / (SUCCESS + FAILED)` excluding `PENDING` and `FLAGGED`.
   - Fraud labels (`is_fraud`) are never derived from or predicted using `transaction_status` or `failure_reason`. `FORBIDDEN_FEATURES` enforces this at training and testing time.
2. **Append-Only Risk History & Derived Transaction Cache (`D-32`):**
   - `fraud_predictions` is append-only (rescoring creates a new prediction document, never overwrites history).
   - Supervised fraud probabilities (`fraud_probability`, `risk_score`, `risk_level`) and unsupervised anomaly scores (`anomaly_score`, `anomaly_percentile`) are stored separately and never conflated.
   - `transactions.latest_prediction` acts strictly as a derived read-cache for Explorer filtering/sorting and can be rebuilt from `fraud_predictions` via `backend/scripts/rebuild_latest_predictions.py`.
3. **Human-in-the-Loop Verdicts (`D-06`, `D-25`, `D-26`):**
   - Models produce risk indicators and alerts (`fraud_alerts`) and can place an automated `FLAGGED` risk hold (`status_before_flag` stored).
   - Only `fraud_analyst` and `admin` roles hold `cases:disposition` permission to mark `CONFIRMED_FRAUD` or `FALSE_POSITIVE` (`FALSE_POSITIVE` restores `status_before_flag`). Models never auto-confirm fraud or auto-trigger retraining.
4. **Authentication & Security Trade-Offs (`D-22`):**
   - Access JWTs are returned in the JSON login response and kept by the client in `sessionStorage` (or `localStorage` if "Remember this device" is selected). Server-side logout revokes the token's `jti` via a TTL-indexed `revoked_tokens` collection, and `get_current_user` reloads the user document from MongoDB on every request so deactivation/role changes apply immediately.
   - **XSS / Hardening Note:** Storing bearer tokens in web storage carries standard XSS trade-offs compared with `HttpOnly`, `Secure`, `SameSite=Strict` cookies + CSRF tokens; migrating token transport to `HttpOnly` cookies is documented as the recommended production hardening step.
5. **Single-Process Simulator & Rate Limiter Scope (`D-21`):**
   - Both the transaction simulator (`simulator_service.py`) and sliding-window rate limiter (`rate_limit.py`) run in-process. Running multiple Uvicorn worker processes would spawn independent simulator threads and unshared rate-limit windows; production multi-worker scaling requires externalizing stream generation and Redis-backed rate limiting.
