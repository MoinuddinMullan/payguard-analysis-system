# PayGuard Final Report

## Summary

PayGuard now contains a real FastAPI/PyMongo foundation, transaction import/export, database-backed analytics routes, a real React/Vite/Tailwind shell, authentication context, role-aware navigation, synthetic-data generation, and a measured Logistic Regression baseline. Fraud investigation, reporting, notification, settings, monitoring, and documentation surfaces are implemented to the local/Atlas boundaries available in this session.

Atlas-backed seeding and integration verification remain blocked because `MONGODB_URI` was not supplied. No database was destroyed or reset.

## How to run

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.check_db
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m scripts.seed_all --skip-ml
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm run dev
```

## Verification evidence

- Backend: 16 passed, 1 Atlas integration test skipped.
- Frontend: ESLint passed, 3 Vitest tests passed, Vite production build passed.
- Synthetic data: 30,000 rows generated with repeatability and status/label independence checks.
- ML: measured time-based Logistic Regression with split sizes 18,000 / 4,500 / 7,500.
- ML artifact SHA-256: `ae7f8158ed91f062ef61d00d6275adc03595d34d052e3b896ccff1005582c946`.
- Atlas: `MONGODB_URI` missing; live seed, ping, index explain, and integration gates remain unverified.

## Measured synthetic ML results

Precision 0.041762; recall 0.677019; F1 0.078672; ROC-AUC 0.735882; PR-AUC 0.099917; Brier 0.215761; training 0.215 seconds.

These numbers describe the synthetic dataset only and are not real-world performance evidence.

## Known limitations

- No live Atlas URI was available.
- Parity testing between batch and online features is not yet complete.
- The anomaly detector and active model registry deployment workflow are incomplete.
- PDF report export is not implemented in this session.
- Playwright screenshots and 14-scenario E2E execution are pending.
- Simulator is single-process and off unless controlled.
- httpOnly-cookie authentication is not yet implemented.
