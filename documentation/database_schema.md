# PayGuard Database Schema & Indexing

PayGuard uses MongoDB (`MONGODB_DATABASE`, default `payguard_db`; integration/E2E tests require `MONGODB_TEST_DATABASE` ending in `_test`). Collections, JSON-Schema validators (`validationLevel="moderate"`, `validationAction="error"`), and indexes are created idempotently by `backend/scripts/init_db.py` (defined in `backend/app/database/validators.py` and `backend/app/database/indexes.py`).

## 1. Analytical Money & Time Conventions

- Monetary amounts (`transaction_amount`) are stored as `double` INR values rounded to 2 decimal places (`>= 0`) for BI and ML analytics, not as an accounting double-entry ledger.
- All timestamps are stored as UTC BSON `date` objects and serialized as ISO-8601 `Z` strings. Aggregations bucket days and two-hour windows using `Asia/Kolkata` (IST).
- Sequential business IDs (`TXN-######`, `CASE-####`, `ALT-#####`, `EXP-####`, `MDL-####`, `RPT-####`, `IMP-####`, `NTF-#####`) are atomically allocated via `counters` (`find_one_and_update` `$inc`).

## 2. Collections (16 Total)

| Collection | Role | Key Indexes |
|---|---|---|
| `users` | Admin/company accounts, bcrypt `password_hash`, `role`, `is_active`, `must_change_password`, `notification_prefs`, `company_id` | Partial unique `email`, unique `username_lower`, `company_id` |
| `transactions` | Core INR payment events, anonymized `customer_id`/`device_id`, `merchant_id`, coarse `transaction_location {state, city}`, `data_source`, `is_fraud`, `label_source`, `status_before_flag`, `latest_prediction` cache | `transaction_id` (UNIQUE), `transaction_time`, `(customer_id, transaction_time)`, `(merchant_id, transaction_time)`, `(transaction_status, transaction_time)`, `(payment_method, transaction_time)`, `(provider_name, transaction_time)`, `(merchant_category, transaction_time)`, `(data_source, transaction_time)`, `(transaction_location.state, transaction_time)`, `device_id`, `import_batch_id`, `(latest_prediction.risk_score, transaction_time)` |
| `fraud_predictions` | Append-only supervised (`fraud_probability`, `risk_score`, `risk_level`, `top_factors`) & anomaly (`anomaly_score`, `anomaly_percentile`) inference records, `eval_split` | `(transaction_id, predicted_at desc)`, `(model_id, predicted_at)`, `risk_score` |
| `fraud_alerts` | Alert queue deduplicated 1:1 per transaction (`alert_source`: `supervised` \| `anomaly` \| `manual`) | `alert_id` (UNIQUE), `transaction_id` (UNIQUE), `(status, created_at desc)`, `(severity, created_at desc)`, `assigned_to` |
| `investigation_cases` | Analyst triage, priority (`CRITICAL`..`LOW`), bounded `notes[]` (<= 200), `disposition`, `sla_due_at` | `case_id` (UNIQUE), `alert_id` (UNIQUE), `(status, priority, created_at)`, `assigned_analyst_id` |
| `model_metrics` | Measured held-out test metrics, hyper-parameters, confusion matrix, ROC/PR curves (<= 200 pts), top-20 feature importance | `(experiment_id, model_name)` (UNIQUE), `(model_family, created_at desc)` |
| `model_registry` | Saved joblib artifact paths, SHA-256 checksums, semantic versions (`1.0.n`), `status`, `deployable` | `model_id` (UNIQUE), `(model_name, version)` (UNIQUE), `status` |
| `experiments` | Pollable ML training job state (`QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`), `progress`, `current_step` | `experiment_id` (UNIQUE), `created_at desc` |
| `notifications` | User-scoped alerts/notices deduplicated per recipient | `notification_id` (UNIQUE), `(recipient_user_id, is_read, created_at desc)`, `(recipient_user_id, dedupe_key)` (UNIQUE) |
| `reports` | Stored BI report metadata + summary payload + relative `file_references` (`csv`, `pdf`) | `report_id` (UNIQUE), `generated_at desc` |
| `audit_logs` | Append-only audit events (`auth.*`, `case.*`, `settings.*`, `api_key.rotated`, `model.*`, etc.) | `created_at desc`, `(actor_user_id, created_at desc)`, `(entity_type, entity_id)` |
| `app_settings` | Singleton `_id="global"` config (`risk`, `cases`, `sla_hours`, `models`, `failure_spike`, `elevated_failure`, `unusual_behaviour`, `heatmap`, `reports`, `display`, hashed `api_key`) | `_id` |
| `merchants` | Master merchant directory (40 seeded fictional merchants + imported) | `merchant_id` (UNIQUE), `category` |
| `import_batches` | CSV import job counts, validation error sample, downloadable error CSV reference | `batch_id` (UNIQUE) |
| `revoked_tokens` | Logged-out JWT `jti` entries auto-expired via TTL | `jti` (UNIQUE), `expires_at` (`expireAfterSeconds=0`) |
| `counters` | Atomic sequence counters per ID prefix | `_id` |

## 3. Index Plan & Atlas Execution Status

- All compound indexes listed above are defined in `backend/app/database/indexes.py` (`IndexModel` specs) and verified in `tests/unit/test_phase1.py::test_schema_and_index_coverage`.
- **Atlas `explain("executionStats")` Status:** Live Atlas execution plans (`IXSCAN` verification on date-ranged `transactions` queries) remain **unverified against Atlas** in this environment because `backend/.env`'s existing `MONGODB_URI` password contains unescaped RFC 3986 special characters (`pymongo.errors.InvalidURI`) and `AGENTS.md` forbids modifying existing secrets in `.env`. Once `MONGODB_URI` is properly URL-encoded, run `cd backend && .\.venv\Scripts\python.exe -m scripts.check_db` and `init_db` to apply all validators/indexes and capture `IXSCAN` `explain("executionStats")` output.
