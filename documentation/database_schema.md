# PayGuard Database Schema

The initializer creates 16 collections: users, transactions, fraud_predictions, fraud_alerts, investigation_cases, model_metrics, notifications, reports, audit_logs, app_settings, merchants, import_batches, model_registry, experiments, revoked_tokens, and counters.

Core transaction fields include transaction IDs, customer/merchant/device references, INR amount, UTC time, status, payment method, coarse location, source label, and latest-prediction cache. Atlas index use could not be verified because `MONGODB_URI` was absent.
