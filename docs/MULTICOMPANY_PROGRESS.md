# PayGuard Multi-Company Upgrade Progress

Track progress across phases `M0`–`M8`. A phase is marked `done` only after its gate commands are executed and recorded with measured results.

| Phase | Status | Key Verification & Evidence |
|---|---|---|
| M0 Baseline and audit | `done` | Backend unit suite: **34 passed** (`51.07s`) · focused M1 suite: **4 passed** (`8.03s`) · frontend `npm run check`: ESLint green, Vitest **26 passed**, Vite build green (`317.77 kB` gzip) · compileall green · Complete tenant query/aggregation inventory recorded below. |
| M1 Foundations | `done` | `pytest tests/unit/test_multicompany_m1.py -q`: **4 passed** · full `pytest tests/unit -q`: **34 passed** · two-role enum/permissions, registration, suspended-login, tenant scope, validators/indexes, and idempotent migration implementation verified at the unit level. |
| M2 Scope everything | `done` | `pytest tests/unit/test_multicompany_m2.py -q`: **1 passed** · sentinel company test proves A cannot list or fetch B transactions, alerts, cases, or reports; transaction/alert/case/report detail paths return 404; tenant filters and feature-history queries are company-keyed. |
| M3 Data sources | `done` | `pytest tests/unit/test_multicompany_m3.py -q`: **1 passed** · Razorpay SDK and gateway/credential modules, Fernet encryption round-trip, push-key ingest, per-company source stamping, CSV template/aliases, and re-upload behavior implemented. |
| M4 History and periods | `done` | `pytest tests/unit/test_multicompany_m4.py -q`: **1 passed** · IST month-boundary history and `this_month`/`month`/unknown-range behavior verified. |
| M5 Admin backend | `done` | `pytest tests/unit/test_multicompany_m5.py -q`: **1 passed** · company overview/list/detail, masked connections, pause/reactivate, reset-password, and push/gateway controls implemented. |
| M6 Frontend | `done` | `npm run check`: ESLint green, Vitest **26 passed**, Vite build green (`320.64 kB` gzip) · routes/pages for register, My data, history, companies and company detail added. |
| M7 Cleanup | `done` | `CLEANUP_REPORT.md` created · `knip` identified `src/App.css` plus unused exports · dependency/tool references checked · proven unused `App.css` deleted · retired global-key UI removed · all gates rerun after cleanup. |
| M8 Full QA and docs | `done` | Backend unit suite: **38 passed** · Playwright: **12 passed** (`3.7m`) · hardcoded mockup audit: **0 hits** · frontend lint/Vitest/build green · pip-audit 0 known vulnerabilities · npm audit 0 vulnerabilities · Atlas integration remains blocked by the existing unescaped `MONGODB_URI`; unit and E2E suites run against test/in-memory databases. |

---

## M0 Baseline Metrics

- **Backend unit suite (`pytest tests/unit -q`):** `30 passed, 1 warning in 76.93s`
- **Hardcoded mockup audit (`python -m scripts.audit_hardcoded`):** `OK: 0 hardcoded mockup literals found across frontend/src and backend/app.`
- **Frontend ESLint (`npx eslint src`):** `0` errors (`exit 0`)
- **Frontend unit tests (`npx vitest run`):** `7` test files passed (`26` tests passed)
- **Frontend production bundle baseline (`npm run build` / `vite build`):**
  - `dist/index.html`: `0.89 kB` (`gzip: 0.49 kB`)
  - `dist/assets/index-CKIcniLP.css`: `31.58 kB` (`gzip: 7.25 kB`)
  - `dist/assets/index-BRN70mLp.js`: `1,136.25 kB` (`gzip: 317.89 kB`) — 15% growth ceiling ≈ `1,306 kB` raw / `365 kB` gzip.
- **Git working tree baseline (`git diff --shortstat`):** `43 files changed, 1650 insertions(+), 1082 deletions(-)` (from Simplification Pass 2 in working tree; `.git/index.lock` creation blocked in Windows sandbox).

---

## M0 Inventory — Every Query, Write & Aggregation Touching Tenant-Owned Collections

**Tenant-owned collections (10):** `transactions`, `fraud_predictions`, `fraud_alerts`, `investigation_cases`, `notifications`, `reports`, `import_batches`, `merchants`, `audit_logs`, `users` *(users are scoped for auth/company lookup vs admin management)*.  
**New tenant-owned collection:** `company_connections` (`company_id` 1:1).  
**Global collections (6, no `company_id`):** `model_metrics`, `model_registry`, `experiments`, `app_settings`, `revoked_tokens`, `counters`.

| Module / Route / Script | Functions & Operations Touching Tenant Collections | M1–M5 Scoping Requirement |
|---|---|---|
| `app/utils/filters.py` | `CommonFilters`, `get_common_filters`, `get_date_range_filters`, `build_transaction_match` | Carry `company_id: str | None`; prefix every `build_transaction_match` clause with `{"company_id": ...}` when scoped. Support presets `this_month`, `last_month`, `ytd`, `all`, `month=YYYY-MM`. |
| `app/routes/auth.py` | `login`, `get_me` (`db["transactions"].distinct("data_source")`) | Accept `username` (or admin email backward compat); add `POST /api/auth/register`; scope `get_me` `data_sources_present` to user's `company_id` (and reject suspended company immediately). |
| `app/routes/meta.py` | `get_filter_options` (`merchants.find`, `transactions.distinct` provider/state/data_source, `transactions.find` earliest/latest) | Scope `merchants`, `transactions` distincts, and `data_range` via `get_tenant_scope` (returns global models from `model_registry`). |
| `app/routes/transactions.py` & `services/transaction_service.py` | `list_transactions`, `build_explorer_query`, `export_transactions_csv`, `get_transaction_detail`, `ingest_single_transaction` (`transactions`, `fraud_predictions`, `fraud_alerts`, `investigation_cases`, `merchants`) | Scope queries/summaries/export via `company_id`; cross-tenant detail by `transaction_id` returns `404`; `ingest_single_transaction` derives `company_id` strictly from validated per-company `X-API-Key` and rejects body `company_id`. |
| `app/services/import_service.py` | `enqueue_csv_upload`, `_run_import_job` (`transactions.find`, `transactions.insert_many`, `merchants.update_one`, `import_batches`), `list_import_batches`, `get_import_batch`, `get_import_errors_csv` | Stamp `company_id` on `import_batches`, `transactions`, `merchants`; deduplicate by `(company_id, external_id)`; HMAC-anonymize customer/device per company; scope list/detail/errors by `company_id` (`404` across tenants); restrict `score_after_import` calls within tenant. |
| `app/services/analytics_service.py` | `get_overview_analytics`, `get_failure_analytics`, `get_customer_analytics`, `get_customer_profile`, `get_merchant_analytics`, `get_merchant_detail`, `get_fraud_analytics` (`transactions`, `fraud_alerts`, `investigation_cases`, `fraud_predictions`, `merchants`) | Ensure every pipeline's first `$match` includes `company_id` (via `build_transaction_match` + direct `fraud_alerts` / `merchants` / `investigation_cases` / `fraud_predictions` matches); cross-tenant `get_customer_profile` / `get_merchant_detail` returns `404`; add `get_monthly_history`. |
| `app/routes/fraud.py` & `services/fraud_service.py` | `list_predictions` (`fraud_predictions.find/count`), `_create_or_update_alert`, `score_transaction_by_id`, `list_alerts`, `get_alert_detail`, `export_alerts_csv` (`fraud_predictions`, `fraud_alerts`, `transactions`, `investigation_cases`) | Scope `score_transaction_by_id`, `list_predictions`, `list_alerts`, `export_alerts_csv`, and `get_alert_detail` by `company_id` (`404` across tenants); write `company_id` onto `fraud_predictions` & `fraud_alerts`; run online feature lookup within `company_id`. |
| `app/routes/investigations.py` & `services/investigation_service.py` | `create_case`, `list_cases`, `get_case_detail`, `update_case`, `add_case_note` (`investigation_cases`, `fraud_alerts`, `transactions`, `users`) | Scope all queries/writes by `company_id` (`404` across tenants); auto-assign to company user when `role == company`; hide assignee edits for companies; restrict analyst assignee pool to admins for admin cases or owning company user. |
| `app/routes/reports.py` & `services/report_service.py` | `generate_report`, `list_reports`, `get_report`, `download_report_bytes` (`transactions`, `fraud_alerts`, `investigation_cases`, `reports`) | Scope `_resolve_report_filters` and every query (`fraud_alerts`, `investigation_cases`, `transactions`) + `reports` CRUD by `company_id` (`404` across tenants); disclose real data sources instead of `"simulated"` for non-demo companies. |
| `app/routes/notifications.py` & `services/notification_service.py` | `notify`, `evaluate_failure_spike`, `list_notifications`, `mark_notification_read`, `mark_all_notifications_read` (`users`, `notifications`, `transactions`) | Target company notifications strictly to that `company_id`'s user; admin notifications on company registration / gateway failure; evaluate `evaluate_failure_spike` per `company_id` (with min-volume guard) rather than pooled globally; store `company_id` on notifications. |
| `app/routes/monitoring.py` & `services/simulator_service.py` | `monitoring_status`, `monitoring_stream`, `generate_tick`, `resolve_pending`, `evaluate_failure_spike` (`transactions`, `fraud_alerts`) | Simulator (`admin` only) writes exclusively to the **Demo company** (`is_demo=True`), with Demo `company_id`; `fraud_alerts` open counts scoped via `get_tenant_scope`; company `Live payments` reads company-scoped synced/ingested transactions. |
| `app/routes/audit.py` & `services/audit_service.py` | `log_audit`, `list_audit_logs` (`audit_logs`) | Store optional `company_id` on audit logs (`None` for global/admin ops); `admin` sees all with optional `company_id` filter; `company` sees own `company_id` / `actor_user_id` logs only. |
| `app/routes/users.py` & `services/user_service.py` | `authenticate_user`, `seed_default_users`, `list_users`, `create_user`, `update_user` (`users`, `revoked_tokens`) | Replace `email`-only lookup with `username_lower` (keeping admin email fallback); block paused (`status="suspended"`) companies; retire staff user creation in favor of `/register` and admin `/companies*` management (retaining last-admin protection). |
| `app/routes/models.py` & `services/model_service.py` & `ml/train.py` & `ml/feature_engineering.py` | `load_training_dataframe`, `list_selectable_datasets`, `batch_features`, `online_features` (`transactions`, `import_batches`) | Models remain admin-only global artifacts trained **exclusively** on the Demo company's transactions (`company_id = demo_company_id`, never real company data/labels); `batch_features` & `online_features` compute customer/merchant priors strictly within `(company_id, ...)`. |
| `scripts/seed_all.py`, `scripts/purge_simulated.py`, `scripts/rebuild_latest_predictions.py`, `tests/e2e_server.py` | Database seeding & maintenance (`users`, `merchants`, `transactions`, `fraud_predictions`, `fraud_alerts`, `investigation_cases`) | Seed `admin` + `PayGuard Demo` (`company`, `is_demo=True`) with `company_id` stamped across all seeded tenant docs; add idempotent `scripts/migrate_to_multitenant.py`; handle `company_id` cleanly in prediction rebuilds. |
