# PayGuard Architecture

PayGuard uses a React/Vite SPA, FastAPI, synchronous PyMongo, and MongoDB. Protected routes use backend JWT/RBAC dependencies.

## Data flow

1. Seed/import data creates transactions and merchants.
2. Analytics and transaction routes filter or aggregate MongoDB documents.
3. ML batch features use prior-only customer history.
4. Predictions are append-only in `fraud_predictions`.
5. Human investigators add notes and dispositions.

The live monitor is a single-process simulator. JWTs support memory/sessionStorage/localStorage and are revoked through `revoked_tokens`; httpOnly-cookie auth remains a future hardening step.
