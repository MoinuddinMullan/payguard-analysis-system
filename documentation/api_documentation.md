# PayGuard API Documentation

All API endpoints are served under `/api`. When running in `APP_ENV=development`, interactive OpenAPI/Swagger documentation is available at `/docs` and `/redoc` (disabled in `production`).

## 1. Global Conventions

- **Authentication:** `Authorization: Bearer <access_token>` (HS256 JWT) for user routes; `X-API-Key: <key>` (SHA-256 constant-time hash verification) exclusively for `POST /api/transactions/ingest`.
- **Unified Error Format:**
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR | UNAUTHENTICATED | FORBIDDEN | NOT_FOUND | CONFLICT | RATE_LIMITED | PAYLOAD_TOO_LARGE | INTERNAL_ERROR",
      "message": "Human-readable description",
      "details": [],
      "request_id": "uuid"
    }
  }
  ```
- **Common Filter Query Params:** `range` (`today|7d|30d|90d|custom`), `date_from`, `date_to` (interpreted on IST day boundaries), `payment_method`, `status`, `merchant_id`, `merchant_category`, `provider`, `state`, `risk_level`, `data_source`, `model`. Unknown filter enum values return `422`.
- **Pagination & Sorting:** `page >= 1`, `page_size` 1–100 (default 25), `sort=<whitelisted_field>:<asc|desc>`.

## 2. Endpoint Catalogue

### Health, Meta, Auth & Users
- `GET /api/health` *(public)* — DB ping, simulator state, version, UTC server time.
- `GET /api/meta/filter-options` *(any authenticated)* — Live distinct merchants, categories, methods, statuses, failure reasons, providers, states, data sources, live risk thresholds, `data_range {min, max}`.
- `POST /api/auth/login` *(public, rate-limited)* — Returns JWT (`access_token`), `user`, `expires_in`. Identical 401 message `"Invalid email or password."` for unknown/inactive/wrong credentials.
- `GET /api/auth/me` *(any)* — Current user profile, permission list, `data_sources_present`, `simulator_state`.
- `POST /api/auth/logout` *(any)* — Revokes JWT `jti` server-side (`204`).
- `POST /api/auth/change-password` *(any)* — Updates password hash and clears `must_change_password`.
- `GET /api/users`, `POST /api/users`, `PATCH /api/users/{user_id}` (`users:manage`) — Admin user provisioning, role edits, activation toggles (prevents deactivating/demoting the last active admin).

### Transactions & CSV Import
- `GET /api/transactions` (`transactions:read`) — Paginated filtered transactions with `latest_prediction` cache and status-count summary.
- `GET /api/transactions/export` (`transactions:export`) — CSV-injection-safe export matching current filters (cap 100k rows).
- `GET /api/transactions/{transaction_id}` (`transactions:read`) — Full transaction record, stored-timestamp timeline, prediction history, alert, and linked case.
- `POST /api/transactions/upload` (`transactions:import`) — Returns `202 {batch_id}` for background CSV validation, deduplication, merchant upsert, and optional scoring. Rejects files containing forbidden card/CVV/PIN/OTP columns.
- `GET /api/transactions/imports`, `/imports/{batch_id}`, `/imports/{batch_id}/errors.csv` (`transactions:import`) — Import status polling & downloadable row-level error CSV.
- `POST /api/transactions/ingest` (`X-API-Key`) — Single-event JSON ingestion through the live validation -> storage -> scoring -> alert pipeline.

### Analytics
- `GET /api/analytics/overview` (`analytics:read`) — KPIs with previous-period deltas, time series, status breakdown, failure reasons, risk band shares, hotspots, method performance, and permission-trimmed `recent_transactions` / `latest_alerts` / `top_merchants` (omitted for `viewer`).
- `GET /api/analytics/failures` (`analytics:read`) — Failure KPIs, daily trend + mean+2σ spikes, rule-based `insights[]`, 12 two-hour IST heatmap (`hour` | `day_hour`), provider performance (including `latency_ms`), reason/method/category/merchant breakdowns.
- `GET /api/analytics/customers` & `/customers/{customer_id}` (`customers:read`) — Anonymized customer metrics, risk segmentation, device distribution, new-vs-returning counts, profile drawer.
- `GET /api/analytics/merchants` & `/merchants/{merchant_id}` (`analytics:read`) — Master merchant counts, pooled success rate, elevated-failure flagging, alert rates (`alerted / scored`), drill-down trends.

### Fraud & Investigation Center
- `GET /api/analytics/fraud` (`fraud:read`) — Fraud KPIs, sampled scatter (`<= 1500` pts retaining all HIGH/CRITICAL), breakdowns, 10-bin anomaly histogram, split provenance (`D-27`).
- `POST /api/fraud/predict` (`fraud:predict`) — On-demand scoring (with `force` / `model_id` / `create_alert`).
- `GET /api/fraud/alerts`, `/fraud/alerts/export`, `/fraud/alerts/{alert_id}` (`fraud:read`) — Filterable queue, CSV export, and full alert + `top_factors` detail.
- `GET /api/investigations`, `POST /api/investigations`, `GET /api/investigations/{case_id}` (`cases:read` / `cases:write`) — Queue (`view`, `priority`, `assignee`, `search`), manual/alert escalation, full evidence bundle.
- `PATCH /api/investigations/{case_id}`, `POST /api/investigations/{case_id}/notes` (`cases:write`; dispositions require `cases:disposition`) — Strict state machine transitions, `expected_updated_at` optimistic lock (`409`), >=10-char disposition reason, `FALSE_POSITIVE` hold restoration, label write-back.

### ML Model Lab, Monitoring, Reports, Notifications, Settings & Audit
- `GET /api/models`, `/models/active`, `/models/datasets`, `/models/experiments`, `/models/experiments/{id}`, `/models/compare` (`models:read`) — Registry, datasets, experiment polling, JSON/CSV comparison.
- `POST /api/models/train` (`models:train`, rate-limited) — Queues async experiment (`202 {experiment_id}`; `409` if already running).
- `POST /api/models/{model_id}/deploy` (`models:deploy`) — Atomically deploys a `READY` deployable model (`NOT_DEPLOYABLE` / DBSCAN rejected).
- `GET /api/monitoring/status`, `GET /api/monitoring/stream` (`monitoring:read`) — Simulator state and incremental `seq`-based ring-buffer events (`reset: true` on restart).
- `POST /api/monitoring/pause`, `/resume`, `/speed` (`monitoring:control`) — Start/pause simulator or set `1x`/`2x` rate.
- `GET /api/reports`, `POST /api/reports`, `GET /api/reports/{id}`, `GET /api/reports/{id}/download?format=csv|pdf` (`reports:read` / `reports:generate`) — 7 structured BI report types with simulated-data disclosures & CSV/ReportLab PDF exports.
- `GET /api/notifications`, `PATCH /api/notifications/{id}/read`, `POST /api/notifications/read-all` *(own user)* — Category filtering, unread counts, strict user ownership (`404` on other users' notifications).
- `GET /api/settings`, `PATCH /api/settings`, `POST /api/settings/api-key/rotate` (`settings:read`, `profile:write` / `settings:write`) — Role-filtered config, live validation (`0 < medium_min < high_min < critical_min <= 100`), one-time key reveal.
- `GET /api/audit-logs` (`audit:read_all` or `audit:read_own`) — Workspace-wide for `admin`, self-scoped for all other roles.
