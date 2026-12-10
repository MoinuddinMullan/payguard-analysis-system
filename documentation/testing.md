# PayGuard Testing

## Backend

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use an in-memory `_test`-named database fixture. Atlas integration requires a configured URI and test database name ending in `_test`.

## Frontend

```powershell
cd frontend
npm run check
```

The frontend check runs ESLint, Vitest, and Vite build.
