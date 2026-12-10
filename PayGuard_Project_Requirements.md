# PayGuard — Intelligent Payment Failure & Fraud Pattern Analytics Platform

> **Project specification, requirements and implementation blueprint**  
> Version: 1.0  
> Status: UI screens generated in Google Stitch; application functionality to be implemented  
> Project type: Full-stack Data Analytics + Machine Learning + FinTech application

---

## 1. Project Overview

**PayGuard** is a full-stack payment analytics and fraud-risk monitoring platform. It is designed to help a fintech operations or analytics team understand payment performance, investigate payment failures, identify potentially suspicious activity, monitor merchants and customers, compare machine-learning models, and produce business reports.

The application brings together transaction data, analytical dashboards, machine-learning predictions and a human investigation workflow in one interface.

### 1.1 Problem Statement

Payment businesses process large numbers of transactions across UPI, cards, wallets and net banking. A payment may fail because of network problems, bank downtime, insufficient funds, limits or invalid details. Separately, some transactions may show suspicious patterns that deserve fraud review.

Without a consolidated analytics system, teams may struggle to:

- Understand why payments are failing.
- Identify when and where failure rates are increasing.
- Compare payment methods, providers and merchants.
- Recognize unusual customer, device or transaction behaviour.
- Prioritize potentially risky transactions for human review.
- Measure and compare fraud-detection models.
- Turn transaction data into useful operational reports.

### 1.2 Proposed Solution

PayGuard provides:

1. A transaction explorer with search, filters and transaction-level details.
2. Payment success/failure analytics and failure-reason analysis.
3. A separate fraud-risk dashboard and investigation queue.
4. Customer and merchant behaviour analytics.
5. A machine-learning lab for training and evaluating models.
6. A live or simulated transaction monitoring screen.
7. Report generation, notifications and configuration settings.

### 1.3 Important Domain Rules

These rules are fundamental to the correctness of the project:

- **A failed payment is not automatically fraud.**
- **A successful payment is not automatically legitimate.**
- Payment reliability analysis and fraud detection are separate analytical tasks.
- Do not create the `is_fraud` label by copying or inferring it from `transaction_status`.
- Fraud predictions are risk indicators, not proof or a definitive accusation.
- Suspicious transactions should enter a human investigation workflow.
- An anomaly score from an unsupervised model is not the same as a calibrated fraud probability.
- Demo or synthetic records and metrics must be visibly labelled as demo/simulated data.

---

## 2. Project Objectives

- Build a professional, responsive fintech analytics application.
- Import, validate, store and explore payment transaction data.
- Measure transaction volume, value, success rate and failure rate.
- Explain payment failures by reason, time, method, provider and merchant.
- Identify potentially suspicious transactions using machine learning.
- Analyze customer, device and merchant patterns.
- Compare supervised classifiers and unsupervised anomaly detectors.
- Support fraud alert review, case assignment, notes and dispositions.
- Provide clear visualizations and exportable business reports.
- Maintain secure access, traceable actions and reliable data handling.

## 3. Scope

### 3.1 Core / Required Scope

- Authentication and role-based authorization.
- Transaction dataset upload and validation.
- Transaction storage and searchable transaction explorer.
- Overview dashboard and payment analytics.
- Fraud prediction and alert management.
- Investigation workflow.
- Customer and merchant analytics.
- Model training/evaluation and model comparison.
- Simulated or real-time transaction monitoring.
- Reports and CSV/PDF export.
- Notifications and settings.
- API documentation, tests and project documentation.

### 3.2 Optional / Future Enhancements

These are not prerequisites for the first working version:

- Actual payment-gateway integration.
- Live bank/UPI network feeds.
- Email/SMS/WhatsApp alert delivery.
- Kafka or RabbitMQ event streaming.
- Kubernetes and microservices.
- Advanced graph-based fraud detection.
- Multi-tenant organization billing.
- Cloud deployment with production-grade observability.

Do not present a simulated feature as a real payment integration.

---

## 4. Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React.js + Vite | Single-page web application |
| Language | JavaScript or TypeScript | Frontend implementation |
| UI styling | CSS Modules / Tailwind CSS | Responsive design and reusable styling |
| Charts | Recharts | Analytics charts and visualizations |
| Icons | Lucide React | Consistent interface icons |
| Backend | Python + FastAPI | REST API and application logic |
| Data processing | Pandas, NumPy | Cleaning, transformation and analysis |
| Machine learning | scikit-learn | Classification, anomaly detection and evaluation |
| Boosting model | XGBoost | Gradient-boosted classification |
| Imbalanced data | imbalanced-learn | Class weighting/resampling experiments |
| Model persistence | joblib | Save and load trained models |
| Database | MongoDB Atlas | Persistent application data |
| Database GUI | MongoDB Compass | Inspect and manage MongoDB data |
| API testing | Postman | Endpoint testing |
| ML experimentation | Jupyter Notebook | EDA, feature engineering and model experiments |
| Version control | Git + GitHub | Source-code management |
| Python server | Uvicorn | Run FastAPI locally |

### 4.1 Recommended Development Environment

- Node.js LTS and npm.
- Python 3.11 or a compatible supported version.
- A Python virtual environment.
- MongoDB Atlas database and connection string.
- MongoDB Compass (optional GUI).
- VS Code.
- Git.
- Postman.
- Jupyter Notebook.

### 4.2 Backend Python Dependencies

Suggested `requirements.txt`:

```txt
fastapi
uvicorn[standard]
pymongo
python-dotenv
pydantic
pandas
numpy
scikit-learn
xgboost
imbalanced-learn
joblib
python-multipart
python-jose[cryptography]
passlib[bcrypt]
email-validator
reportlab
pytest
httpx
```

Pin tested dependency versions in the final project. Add packages only when the implementation needs them.

### 4.3 Frontend Dependencies

Suggested packages:

```bash
npm install react-router-dom axios recharts lucide-react
```

If using Tailwind CSS, install and configure the version compatible with the selected Vite setup. Use a form-validation library only if needed.

---

## 5. Application Pages — 13 Screens

The supplied `PayGuard.zip` contains these 13 Stitch HTML screens. The following page names reflect the supplied design files and their purpose.

### Page 1 — Sign In (`payguard_sign_in.html`)

**Purpose:** Securely authenticate a user before accessing PayGuard.

**UI elements found in the supplied screen:**
- Work email field.
- Password field.
- Password visibility control.
- Remember this device checkbox.
- Sign In button.
- Error-state test control in the generated prototype.

**Required functionality:**
- Validate email and password.
- Authenticate against the backend.
- Return a secure access token/session.
- Display useful errors without exposing sensitive details.
- Redirect an authenticated user to Overview.
- Enforce role-based permissions on protected routes.

The prototype's “Test Error State” control is a design/testing aid; it is not necessarily a production feature.

### Page 2 — Payment Intelligence Overview (`payment_intelligence_overview.html`)

**Purpose:** Give analysts a high-level view of payment health and fraud signals.

**UI sections found in the supplied screen:**
- Transaction Volume Over Time.
- Payment Status Distribution.
- Payment Failure Reasons.
- Fraud Risk Distribution.
- Failed Payment Hotspots.
- Payment Method Performance.
- Recent Transactions.
- Latest Fraud Alerts.
- Top-Performing Merchants.

**Recommended KPI cards:**
- Total transactions.
- Successful payments.
- Failed payments.
- Payment success rate.
- Potential fraud alerts.
- Total transaction value.
- Failed-payment value.

**Actions:** Refresh Data, Export Dashboard, View All Transactions.

### Page 3 — Transaction Explorer (`transaction_explorer.html`)

**Purpose:** Search, filter, inspect and export individual transactions.

**Table columns shown in the supplied screen:**
- Transaction ID.
- Customer.
- Merchant.
- Amount.
- Payment method.
- Status.
- Risk.
- Actions.

**Required functionality:**
- Search by transaction ID, customer ID or merchant.
- Filter by date range, status, method, merchant and risk level.
- Sort by timestamp, amount and risk.
- Pagination and selectable columns.
- Inspect a transaction in a detail drawer/page.
- Display transaction timeline and relevant prediction details.
- Export the currently filtered results to CSV.

### Page 4 — Payment Failure Intelligence (`payment_failure_intelligence.html`)

**Purpose:** Explain payment failures and identify operational causes.

**UI sections found:**
- Failure Trends Over Time.
- Data-Driven Insights.
- Hourly Failure Heatmap (IST).
- Payment Provider Performance.

**Recommended analysis dimensions:**
- Failure reason.
- Payment method.
- Provider/bank (if present in the dataset).
- Merchant and merchant category.
- Hour of day and day of week.
- Failure amount and estimated failed-payment value.

**Actions:** Export Failure Report; apply date/method/provider filters.

**Business rule:** A failure reason should be shown only when supplied by the transaction source or reliably derived from documented source fields. Do not invent a reason for every failed record.

### Page 5 — Fraud Detection Intelligence (`fraud_detection_intelligence.html`)

**Purpose:** Show machine-learning risk assessments and suspicious transaction patterns.

**UI sections found:**
- Transaction Amount vs Risk Score.
- Risk Level & Anomaly Breakdown.
- Active Fraud Alerts Queue.

**Alert table columns shown:**
- Transaction ID.
- Customer.
- Amount.
- Risk Score.
- Model.
- Risk Level.
- Status.
- Actions.

**Required functionality:**
- Display supervised fraud probability/risk score separately from anomaly score.
- Filter alerts by risk level, model, date and status.
- Explain the model/version that produced a prediction.
- Open a transaction or investigation case.
- Export alerts.

**Suggested risk bands:** configurable thresholds, for example Low, Medium, High and Critical. Thresholds must be configurable; the example thresholds are not universal truths.

### Page 6 — Investigation Center (`investigation_center.html`)

**Purpose:** Allow authorized analysts to review suspicious transactions and record outcomes.

**UI sections found:**
- Investigation Queue.
- Case details and transaction context.
- Confirm Fraud Disposition.

**Queue columns shown:**
- Case ID.
- Transaction ID.
- Risk.
- Amount.
- Analyst.
- Priority.
- Status.

**Actions shown:**
- Mark False Positive.
- Confirm Fraud.
- Cancel.
- Add Investigation Note.

**Required workflow:**
1. A prediction/alert is created.
2. A case is opened or linked to the alert.
3. An analyst reviews transaction context and model evidence.
4. The analyst records notes and a disposition.
5. The case is marked open, under review, confirmed fraud, false positive or closed.
6. Every important change is recorded in an audit log.

Only authorized roles should confirm or dismiss cases. A model prediction alone must not automatically mark a transaction as confirmed fraud.

### Page 7 — Customer Intelligence (`customer_intelligence.html`)

**Purpose:** Understand customer-level transaction and device behaviour.

**UI sections found:**
- Customer Risk Segmentation.
- Device Usage Distribution.
- New vs Returning Customers.
- Customer Profiles (Anonymized).

**Customer table columns shown:**
- Customer ID.
- Total transactions.
- Total value.
- Failed transactions.
- Devices.
- Average amount.
- Risk.

**Required functionality:**
- Aggregate transaction behaviour by anonymized customer ID.
- Compare new and returning customers.
- Show device usage and unusual device changes where data supports it.
- Identify unusual frequency, amount or location patterns.
- Avoid exposing unnecessary personal information.

### Page 8 — Merchant Performance Intelligence (`merchant_performance_intelligence.html`)

**Purpose:** Compare merchant reliability and transaction performance.

**Merchant table columns shown:**
- Merchant ID.
- Merchant Name.
- Category.
- Volume.
- Success Rate.
- Failure Rate.
- Fraud Alert Rate.
- Average Ticket.

**Required functionality:**
- Merchant-level transaction volume and value.
- Success/failure rate comparison.
- Failure reason distribution.
- Fraud alert rate (not a claim of confirmed fraud).
- Merchant category analysis.
- Date filtering and merchant drill-down.

### Page 9 — ML Model Intelligence Lab (`ml_model_intelligence_lab.html`)

**Purpose:** Train, evaluate and compare machine-learning approaches.

**UI sections found:**
- Experiment & Training Controls.
- Supervised Classifiers (Fraud Probability).
- Unsupervised Detectors (Anomaly Score).
- Supervised Model Comparison (Demo Evaluation).
- XGBoost Confusion Matrix & Top Features.

**Controls shown:**
- Dataset.
- Target Variable.
- Test Strategy.
- Primary Metric.
- Train Models.
- Deploy Selected Model.
- Download Results.

**Supervised models to evaluate:**
- Logistic Regression.
- Decision Tree.
- Random Forest.
- XGBoost.
- K-Nearest Neighbors (KNN), where suitable.

**Unsupervised models to experiment with:**
- Isolation Forest.
- Local Outlier Factor.
- DBSCAN, if dataset size and feature design make it practical.

**Metrics:**
- Precision.
- Recall.
- F1-score.
- ROC-AUC.
- PR-AUC.
- Confusion matrix.
- Training/inference time.
- Feature importance or explainability output where supported.

**Important:** The screen heading explicitly identifies a demo evaluation. Replace demo values with measured results from actual training before claiming model performance. Deployment must select a real saved model/version.

### Page 10 — Live Transaction Monitoring (`live_transaction_monitoring.html`)

**Purpose:** Show incoming transactions and current processing/risk signals.

**UI section found:** Live Transaction Stream.

**Table columns shown:**
- Transaction ID.
- Amount.
- Merchant.
- Method.
- Status.
- Risk Score.
- Timestamp.

**Actions shown:** Pause Monitoring; Clear View.

**Required functionality:**
- For the first version, support a clearly labelled transaction simulator or polling-based feed.
- Append incoming demo transactions without duplicating IDs.
- Update status and risk information.
- Pause/resume monitoring.
- Show connection/simulation state and last update time.
- Do not describe simulated data as a real bank or payment-gateway feed.

### Page 11 — Reports & Intelligence (`reports_intelligence.html`)

**Purpose:** Turn analysis into useful operational and management reports.

**UI sections found:**
- Key Findings & Financial Impact.
- Recommended Operational Actions.

**Actions shown:**
- Generate Report.
- Export CSV.
- Export PDF.

**Suggested report types:**
- Payment performance.
- Payment failure analysis.
- Fraud alerts and investigation outcomes.
- Merchant performance.
- Customer behaviour.
- Model evaluation.

Reports should include generation time, date range, filters, dataset/source context and a clear indication if they use simulated data.

### Page 12 — Notifications Center (`notifications_center.html`)

**Purpose:** Centralize system, risk and operational notifications.

**Filters shown:**
- All.
- Critical Fraud.
- Failure Spikes.
- ML Models.

**Action shown:** Mark all as read.

**Suggested notification events:**
- High-risk alert created.
- Failure rate crossed a configured threshold.
- Investigation assigned or updated.
- Model training completed/failed.
- Dataset import succeeded/failed.
- Monitoring paused or disconnected.

Notifications should support read/unread state, timestamp, severity, category and navigation to the related record.

### Page 13 — Settings (`settings.html`)

**Purpose:** Manage user profile, risk configuration and system integrations.

**UI sections found:**
- My Profile.
- Risk Threshold & Model Configuration.
- API Configuration.
- Recent Audit Logs.

**Fields/actions shown:**
- Full Name.
- Role.
- High-Risk Flag Threshold (0–100).
- Critical Escalation Threshold.
- Save Profile.
- Rotate Key.
- Cancel.

**Required functionality:**
- Update profile details.
- Configure risk thresholds with validation.
- Configure model selection/version and operational preferences.
- Store API credentials securely on the backend; never expose secret values in frontend code.
- Rotate/revoke keys only through a secure backend process.
- View recent audit events.
- Restrict administrative settings to authorized roles.

---

## 6. User Roles and Permissions

Recommended role-based access model:

| Role | Main permissions |
|---|---|
| Admin | Manage users, roles, configuration, data and all application modules |
| Financial Analyst | View dashboards, transactions, analytics and reports |
| Fraud Analyst / Investigator | View alerts, investigate cases, add notes and record dispositions |
| Read-only Viewer | View permitted dashboards and reports without changing data |

Permissions should be checked by the backend on every protected API. Hiding a button in React is not sufficient authorization.

---

## 7. Data Sources and Dataset Strategy

### 7.1 Recommended Dataset Options

Use a public dataset for model experimentation and/or create a clearly labelled synthetic payment dataset for the application demo.

Possible sources:

- PaySim synthetic mobile-money transactions: https://www.kaggle.com/datasets/ealaxi/paysim1
- Credit Card Fraud Detection: https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud
- Kaggle dataset discovery: https://www.kaggle.com/datasets

Review each dataset's license, fields and permitted use before including it in the repository.

### 7.2 Data Strategy

The datasets above may not contain every field needed by the designed UI. For example, a dataset may not include merchant names, UPI/card method, bank provider, device ID or detailed failure reasons.

Therefore:

- Keep original source columns and document transformations.
- Add synthetic fields only when clearly identified as synthetic.
- Do not imply that fabricated fields came from the original dataset.
- Do not invent fraud labels from payment status.
- Maintain a dataset README describing source, license, columns, label definition and limitations.
- Provide a small synthetic demo dataset for repeatable UI demonstrations.

### 7.3 Suggested Transaction Fields

| Field | Type | Description |
|---|---|---|
| transaction_id | string | Unique transaction identifier |
| customer_id | string | Anonymized customer identifier |
| merchant_id | string | Merchant identifier |
| merchant_name | string | Display name, if available |
| merchant_category | string | Merchant business category |
| device_id | string | Pseudonymous device identifier |
| transaction_amount | number | Transaction amount |
| currency | string | Currency code, e.g. INR |
| transaction_time | datetime | Event time stored in UTC |
| payment_method | string | UPI, credit card, debit card, wallet, net banking |
| provider_name | string | Bank/provider, if available |
| transaction_status | string | SUCCESS, FAILED, PENDING, FLAGGED |
| failure_reason | string/null | Source-provided or documented failure reason |
| transaction_location | object/string | Coarse location only where appropriate |
| account_age_days | number | Account age at transaction time, if available |
| previous_transaction_count | number | Historical count available at prediction time |
| is_fraud | boolean/null | Confirmed fraud label from a valid labelled source |
| data_source | string | Original, synthetic, imported, simulator |
| created_at | datetime | Record creation timestamp |

Do not store full card numbers, CVV, PIN, OTP, passwords or other payment secrets.

### 7.4 Derived Features

Features should be calculated using only information available at the prediction timestamp:

- Customer transaction count in the previous 10 minutes.
- Customer transaction amount in the previous hour.
- Failed payments in the previous 24 hours.
- Time since the previous transaction.
- Number of distinct devices used in a defined historical window.
- Difference between current amount and customer's historical typical amount.
- Merchant's historical success/failure rate.
- Transaction hour and day of week.

Avoid target leakage: do not use fields that are only known after the transaction outcome or investigation.

---

## 8. MongoDB Database Design

MongoDB uses **collections and documents**, rather than relational SQL tables. The following collections are the recommended logical data model.

Database name suggestion: `payguard_db`

### 8.1 `users`

Stores application accounts.

```json
{
  "_id": "ObjectId",
  "full_name": "Alex Morgan",
  "email": "alex@example.com",
  "password_hash": "<secure-hash>",
  "role": "financial_analyst",
  "is_active": true,
  "last_login_at": "2026-12-09T08:00:00Z",
  "created_at": "2026-12-01T08:00:00Z",
  "updated_at": "2026-12-09T08:00:00Z"
}
```

Requirements:
- Unique index on normalized email.
- Store only password hashes.
- Never store plaintext passwords.
- Support account activation/deactivation and role checks.

### 8.2 `transactions`

Stores imported or simulated transaction records.

```json
{
  "_id": "ObjectId",
  "transaction_id": "PG-TXN-100001",
  "customer_id": "CUS-1001",
  "merchant_id": "MER-2001",
  "merchant_name": "UrbanCart",
  "merchant_category": "Retail",
  "device_id": "DEV-A81",
  "transaction_amount": 1499.00,
  "currency": "INR",
  "transaction_time": "2026-12-09T08:30:00Z",
  "payment_method": "UPI",
  "provider_name": "Demo Bank",
  "transaction_status": "FAILED",
  "failure_reason": "NETWORK_ERROR",
  "account_age_days": 420,
  "previous_transaction_count": 18,
  "is_fraud": null,
  "data_source": "synthetic_demo",
  "created_at": "2026-12-09T08:31:00Z"
}
```

Requirements:
- Unique index on `transaction_id`.
- Indexes on `customer_id`, `merchant_id`, `transaction_time`, `transaction_status` and commonly filtered fields.
- Store timestamps in UTC; convert to IST for display where required.
- Validate amount, status, method and required identifiers.

### 8.3 `fraud_predictions`

Stores model outputs independently from the transaction record.

```json
{
  "_id": "ObjectId",
  "transaction_id": "PG-TXN-100001",
  "model_name": "xgboost_classifier",
  "model_version": "1.0.0",
  "prediction_type": "supervised_fraud_probability",
  "fraud_probability": 0.87,
  "risk_score": 87,
  "risk_level": "HIGH",
  "anomaly_score": null,
  "feature_snapshot": {},
  "predicted_at": "2026-12-09T08:32:00Z"
}
```

Requirements:
- Keep supervised probability and unsupervised anomaly score in separate fields.
- Record model name/version and prediction timestamp.
- Do not overwrite historical predictions when a new model is used.

### 8.4 `fraud_alerts`

Stores alerts created from configurable risk rules or model outputs.

```json
{
  "_id": "ObjectId",
  "alert_id": "ALT-50001",
  "transaction_id": "PG-TXN-100001",
  "prediction_id": "ObjectId",
  "severity": "HIGH",
  "risk_score": 87,
  "status": "OPEN",
  "assigned_to": null,
  "created_at": "2026-12-09T08:32:00Z",
  "updated_at": "2026-12-09T08:32:00Z"
}
```

Suggested statuses: OPEN, UNDER_REVIEW, CONFIRMED_FRAUD, FALSE_POSITIVE, CLOSED.

### 8.5 `investigation_cases`

Stores human investigation records.

```json
{
  "_id": "ObjectId",
  "case_id": "CASE-70001",
  "alert_id": "ALT-50001",
  "transaction_id": "PG-TXN-100001",
  "assigned_analyst_id": "ObjectId",
  "priority": "HIGH",
  "status": "UNDER_REVIEW",
  "disposition": null,
  "notes": [
    {
      "author_id": "ObjectId",
      "note": "Review device and recent transaction pattern.",
      "created_at": "2026-12-09T09:00:00Z"
    }
  ],
  "created_at": "2026-12-09T08:40:00Z",
  "updated_at": "2026-12-09T09:00:00Z",
  "closed_at": null
}
```

A separate collection is recommended because investigation cases have their own lifecycle and audit history.

### 8.6 `model_metrics`

Stores measured model experiment results.

```json
{
  "_id": "ObjectId",
  "experiment_id": "EXP-1001",
  "model_name": "RandomForest",
  "model_version": "1.0.0",
  "dataset_name": "paysim_cleaned",
  "target_variable": "is_fraud",
  "test_strategy": "time_based_split",
  "precision": 0.0,
  "recall": 0.0,
  "f1_score": 0.0,
  "roc_auc": 0.0,
  "pr_auc": 0.0,
  "training_seconds": 0.0,
  "confusion_matrix": {},
  "created_at": "2026-12-09T10:00:00Z"
}
```

All numeric values must come from actual experiment results. Do not insert illustrative metrics as if they were measured.

### 8.7 `notifications`

Stores user-facing notifications.

Suggested fields:
- notification_id
- recipient_user_id
- category
- severity
- title
- message
- related_entity_type
- related_entity_id
- is_read
- created_at
- read_at

### 8.8 `reports`

Stores generated report metadata and optionally report file references.

Suggested fields:
- report_id
- report_type
- generated_by
- date_range
- filters
- format
- file_reference
- data_source
- generated_at
- status

### 8.9 `audit_logs`

Records important user and system actions.

Suggested fields:
- actor_user_id
- action
- entity_type
- entity_id
- before_summary
- after_summary
- ip/session metadata where appropriate
- created_at

Never log passwords, tokens, API secrets, CVVs or OTPs.

### 8.10 `app_settings` (Optional)

Stores global configuration such as risk thresholds, default date ranges, model configuration and monitoring preferences. Restrict writes to administrators.

### 8.11 Recommended Indexes

Create indexes based on actual query patterns:

- `users.email` — unique.
- `transactions.transaction_id` — unique.
- `transactions.transaction_time`.
- `transactions.customer_id + transaction_time`.
- `transactions.merchant_id + transaction_time`.
- `transactions.transaction_status + transaction_time`.
- `fraud_predictions.transaction_id + predicted_at`.
- `fraud_alerts.status + created_at`.
- `investigation_cases.status + priority + created_at`.
- `notifications.recipient_user_id + is_read + created_at`.
- `audit_logs.created_at`.

Use pagination for large collections. Avoid loading the entire transaction dataset into a browser page.

---

## 9. Backend Architecture

Recommended backend structure:

```text
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database/
│   │   ├── mongodb.py
│   │   └── indexes.py
│   ├── routes/
│   │   ├── auth.py
│   │   ├── transactions.py
│   │   ├── analytics.py
│   │   ├── fraud.py
│   │   ├── investigations.py
│   │   ├── customers.py
│   │   ├── merchants.py
│   │   ├── models.py
│   │   ├── monitoring.py
│   │   ├── reports.py
│   │   ├── notifications.py
│   │   └── settings.py
│   ├── schemas/
│   ├── services/
│   │   ├── transaction_service.py
│   │   ├── analytics_service.py
│   │   ├── fraud_service.py
│   │   ├── investigation_service.py
│   │   └── report_service.py
│   ├── ml/
│   │   ├── preprocessing.py
│   │   ├── feature_engineering.py
│   │   ├── train.py
│   │   ├── evaluate.py
│   │   ├── predict.py
│   │   └── model_registry.py
│   ├── security/
│   │   ├── auth.py
│   │   └── permissions.py
│   └── utils/
├── models/
├── uploads/
├── tests/
├── requirements.txt
└── .env.example
```

### 9.1 Backend Responsibilities

- Validate request data using Pydantic schemas.
- Authenticate users and enforce roles.
- Connect to MongoDB through a shared database module.
- Import, clean and store transactions.
- Aggregate analytics on the server.
- Run model predictions through a service layer.
- Create alerts and investigation cases.
- Generate reports.
- Return consistent errors and paginated responses.
- Log important actions without logging secrets.

---

## 10. Frontend Architecture

Recommended frontend structure:

```text
frontend/
├── public/
├── src/
│   ├── main.jsx
│   ├── App.jsx
│   ├── routes/
│   ├── layouts/
│   │   ├── AuthLayout.jsx
│   │   └── DashboardLayout.jsx
│   ├── components/
│   │   ├── Sidebar.jsx
│   │   ├── Topbar.jsx
│   │   ├── KpiCard.jsx
│   │   ├── DataTable.jsx
│   │   ├── ChartCard.jsx
│   │   ├── StatusBadge.jsx
│   │   ├── FilterBar.jsx
│   │   ├── Pagination.jsx
│   │   ├── DetailDrawer.jsx
│   │   ├── ConfirmDialog.jsx
│   │   ├── Toast.jsx
│   │   └── LoadingState.jsx
│   ├── pages/
│   │   ├── SignIn.jsx
│   │   ├── Overview.jsx
│   │   ├── TransactionExplorer.jsx
│   │   ├── PaymentFailureIntelligence.jsx
│   │   ├── FraudDetection.jsx
│   │   ├── InvestigationCenter.jsx
│   │   ├── CustomerIntelligence.jsx
│   │   ├── MerchantAnalytics.jsx
│   │   ├── MLModelLab.jsx
│   │   ├── LiveMonitoring.jsx
│   │   ├── Reports.jsx
│   │   ├── Notifications.jsx
│   │   └── Settings.jsx
│   ├── services/
│   │   ├── api.js
│   │   ├── authService.js
│   │   └── transactionService.js
│   ├── context/
│   ├── hooks/
│   ├── utils/
│   └── styles/
├── package.json
└── .env.example
```

### 10.1 UI Design Requirements

The supplied Stitch UI uses a soft, premium light-theme direction:

- Soft ivory background: `#F4F6F3`
- White cards: `#FFFFFF`
- Deep forest sidebar: `#243B3A`
- Muted sage primary accent: `#78A69A`
- Dusty blue secondary accent: `#A9C4D0`
- Soft champagne warning: `#E6C99A`
- Muted coral error: `#D98E89`
- Main text: `#34413F`
- Secondary text: `#7D8984`
- Borders: `#E5EAE5`

Use the palette consistently. Maintain readable contrast, especially for small text and status badges. Do not use color alone to communicate status.

### 10.2 Shared UI Components

Build reusable components for:
- Application sidebar and topbar.
- Page title and breadcrumbs.
- KPI cards.
- Chart containers and chart tooltips.
- Data tables with sorting and pagination.
- Search and filter controls.
- Status/risk badges.
- Transaction detail drawer.
- Investigation note form.
- Confirmation modal.
- Notification item and unread indicator.
- Toast messages.
- Loading skeletons.
- Empty and error states.
- Export controls.

### 10.3 Responsive Behaviour

Support:
- Desktop: 1440px and 1920px.
- Laptop: 1280px.
- Tablet: around 768px.
- Mobile: 375px and 430px.

On smaller screens, collapse the sidebar, stack KPI cards and chart panels, allow tables to scroll or switch to compact record cards, and keep important actions accessible.

---

## 11. Analytics and Visualization Requirements

Use Recharts or equivalent React chart components. Every chart must have a meaningful title, labels, tooltip, legend when needed, loading state and empty state.

| Page | Visualizations |
|---|---|
| Overview | Transaction volume line chart; payment status donut; failure reason bar chart; fraud risk distribution; payment method performance; merchant comparison |
| Payment Failure | Failure trend line chart; hourly failure heatmap; failure reason breakdown; provider performance |
| Fraud Detection | Amount vs risk scatter plot; risk level breakdown; anomaly distribution; active alert queue |
| Customer Intelligence | Customer risk segmentation; device usage distribution; new vs returning customers; customer table |
| Merchant Analytics | Merchant success/failure comparison; volume ranking; fraud alert rate; merchant directory |
| ML Model Lab | Model comparison bars/table; confusion matrix; ROC/PR curves where generated; feature importance |
| Live Monitoring | Live/simulated transaction stream; transaction volume trend; recent risk alerts |
| Reports | Key findings, financial impact and report summaries |

### 11.1 KPI Definitions

Use consistent formulas and document exclusions:

- **Total transactions:** Count of transactions in the selected period.
- **Successful payments:** Count where status is SUCCESS.
- **Failed payments:** Count where status is FAILED.
- **Success rate:** successful / (successful + failed) × 100. Exclude pending/unknown statuses unless a different documented definition is selected.
- **Failure rate:** failed / (successful + failed) × 100.
- **Total transaction value:** Sum of transaction amount for the defined status scope; label the scope.
- **Failed-payment value:** Sum of amounts for failed transactions.
- **Potential fraud alerts:** Count of alerts in the selected period/status scope; do not equate this with confirmed fraud.
- **Fraud alert rate:** Alerted transactions / eligible transactions × 100, with the denominator clearly defined.

### 11.2 Filters

Where relevant, provide:
- Date range.
- Payment method.
- Transaction status.
- Merchant/category.
- Provider.
- Risk level.
- Model.
- Investigation status.

Filters should update all related visualizations and tables consistently.

---

## 12. Machine Learning Requirements

### 12.1 Separate ML Tasks

**Task A — Fraud Classification**

Predict the likelihood that a transaction is fraudulent using a properly labelled dataset. Output a probability or risk score, model version and prediction time.

**Task B — Anomaly Detection**

Identify transactions that differ from learned normal patterns. Output an anomaly score or anomaly rank. Do not call it a fraud probability unless it has been calibrated and validated as one.

**Optional Task C — Payment Failure Prediction**

Predict failure likelihood using historical transaction features and a properly defined outcome label. This is separate from fraud classification.

### 12.2 Data Preparation

1. Load the source dataset.
2. Inspect shape, columns, data types and target distribution.
3. Check missing values and duplicates.
4. Validate transaction amounts and timestamps.
5. Encode categorical features.
6. Scale features where the algorithm requires it.
7. Engineer historical/velocity features without future information.
8. Split data before fitting preprocessing steps.
9. Save the preprocessing pipeline with the model.

### 12.3 Class Imbalance

Fraud datasets are commonly highly imbalanced. Consider:
- `class_weight` options.
- Random undersampling/oversampling.
- SMOTE only within the training pipeline, never before the train/test split.
- Threshold tuning based on business costs.

Do not rely on accuracy alone. A model can achieve high accuracy by predicting the majority class and still miss most fraud.

### 12.4 Evaluation

Report:
- Precision.
- Recall.
- F1-score.
- ROC-AUC.
- PR-AUC.
- Confusion matrix.
- False-positive and false-negative counts.
- Training and inference time.

Use a time-based train/test split when transaction timestamps make it appropriate. Avoid random splits that leak future patterns into the past. Compare models on the same evaluation split.

### 12.5 Model Lifecycle

- Record dataset version and experiment settings.
- Save model and preprocessing pipeline using joblib or a suitable model format.
- Assign a model version.
- Store measured metrics in `model_metrics`.
- Allow an authorized user to select/deploy a model.
- Record the active model version.
- Preserve prior prediction records.
- Provide rollback to a previous validated model version if implemented.

### 12.6 Model Explainability

Where feasible, display feature importance or understandable contributing factors. Do not claim a feature caused fraud merely because it has high model importance.

---

## 13. REST API Requirements

Use a consistent `/api` prefix and versioning if the project grows. The following endpoint list is the proposed initial contract; request/response schemas should be documented in FastAPI OpenAPI.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/login` | Authenticate user |
| GET | `/api/auth/me` | Get current user profile |
| POST | `/api/auth/logout` | End session/invalidate refresh token if used |
| POST | `/api/transactions/upload` | Upload/import transaction CSV |
| GET | `/api/transactions` | List transactions with filters and pagination |
| GET | `/api/transactions/{transaction_id}` | Get transaction detail |
| GET | `/api/analytics/overview` | Overview KPIs and chart data |
| GET | `/api/analytics/failures` | Failure analysis |
| GET | `/api/analytics/customers` | Customer aggregates |
| GET | `/api/analytics/merchants` | Merchant aggregates |
| POST | `/api/fraud/predict` | Generate fraud prediction |
| GET | `/api/fraud/alerts` | List fraud alerts |
| GET | `/api/fraud/alerts/{alert_id}` | Get alert details |
| POST | `/api/investigations` | Create investigation case |
| GET | `/api/investigations` | List investigation cases |
| GET | `/api/investigations/{case_id}` | Get case detail |
| PATCH | `/api/investigations/{case_id}` | Update assignment/status/disposition |
| POST | `/api/investigations/{case_id}/notes` | Add investigation note |
| GET | `/api/models` | List available models |
| POST | `/api/models/train` | Start model training experiment |
| GET | `/api/models/compare` | Retrieve measured model metrics |
| POST | `/api/models/{model_id}/deploy` | Deploy selected model |
| GET | `/api/monitoring/stream` | Retrieve monitoring events or stream |
| POST | `/api/monitoring/pause` | Pause simulator/monitoring |
| POST | `/api/monitoring/resume` | Resume simulator/monitoring |
| GET | `/api/reports` | List generated reports |
| POST | `/api/reports` | Generate report |
| GET | `/api/notifications` | List notifications |
| PATCH | `/api/notifications/{id}/read` | Mark one notification read |
| POST | `/api/notifications/read-all` | Mark all notifications read |
| GET | `/api/settings` | Get permitted settings |
| PATCH | `/api/settings` | Update settings |
| GET | `/api/audit-logs` | View authorized audit history |

### 13.1 API Standards

- Use Pydantic request and response schemas.
- Return correct HTTP status codes.
- Validate query parameters and pagination limits.
- Use consistent error response shapes.
- Protect endpoints with authentication and role checks.
- Never return password hashes, tokens or API secrets.
- Add rate limits to authentication and sensitive endpoints where practical.
- Document endpoints in FastAPI Swagger UI.

---

## 14. Data Import and Validation Workflow

1. User uploads a CSV file.
2. Backend validates file type and size.
3. Read the file safely and inspect columns.
4. Validate required fields and data types.
5. Normalize status and payment-method values.
6. Parse timestamps and convert to UTC.
7. Validate non-negative transaction amounts.
8. Detect duplicate transaction IDs.
9. Show import summary: accepted, rejected, duplicates and validation errors.
10. Store valid rows with a source/import identifier.
11. Trigger analytics refresh or calculate aggregates on request.

Do not silently discard bad rows. Provide a downloadable validation error report where practical.

---

## 15. Security and Privacy Requirements

- Hash passwords using a modern password-hashing scheme.
- Use HTTPS in deployed environments.
- Keep MongoDB credentials and JWT secrets in environment variables.
- Do not commit `.env` files.
- Use role-based access control in the backend.
- Validate and sanitize uploaded data.
- Apply upload size and file-type restrictions.
- Never store full card number, CVV, PIN, OTP or payment credentials.
- Use anonymized customer and device identifiers.
- Limit personal data shown in customer profiles.
- Avoid logging secrets or sensitive payment information.
- Record administrative and investigation actions in audit logs.
- Restrict CORS to approved frontend origins in production.
- Use secure token storage/session practices appropriate to the deployment.
- Rotate exposed credentials immediately.
- Use least-privilege MongoDB database credentials.

---

## 16. Demo Data and Consistent UI Content

For a consistent demonstration, use a fixed synthetic dataset with example merchants such as:

- UrbanCart
- QuickMart
- TravelNest
- FoodSquare
- TechHub

Example payment methods:
- UPI
- Credit Card
- Debit Card
- Wallet
- Net Banking

Example transaction statuses:
- SUCCESS
- FAILED
- PENDING
- FLAGGED

Example failure reasons:
- NETWORK_ERROR
- TIMEOUT
- INSUFFICIENT_FUNDS
- BANK_SERVER_ERROR
- LIMIT_EXCEEDED
- INVALID_DETAILS

Keep IDs and amounts consistent across Overview, Transaction Explorer, Fraud Detection, Investigation Center and Reports. Mark synthetic records as `synthetic_demo`.

The figures visible in a generated Stitch mockup are **illustrative UI data** unless verified against an actual dataset. Replace them with live database aggregations or clearly labelled demo metrics.

---

## 17. Testing Requirements

### 17.1 Backend Tests

- Authentication success and failure.
- Role and permission enforcement.
- Transaction upload validation.
- Duplicate transaction handling.
- Transaction filters and pagination.
- KPI and analytics calculations.
- Fraud prediction response schema.
- Alert creation and deduplication.
- Investigation status/disposition workflow.
- Notification read/unread actions.
- Report generation and export.
- Settings validation and audit logging.

### 17.2 Frontend Tests

- All 13 routes load.
- Sidebar navigation works.
- Protected pages redirect unauthenticated users.
- Search and filters update results.
- Tables paginate and sort correctly.
- Detail drawers display the selected record.
- Charts render empty, loading and populated states.
- Buttons perform their advertised actions.
- Forms show validation messages.
- Responsive layout works on supported screen sizes.

### 17.3 End-to-End Acceptance Scenarios

1. Sign in as an authorized user.
2. Open Overview and verify KPIs match the selected data period.
3. Search for a transaction and inspect its details.
4. Filter failed transactions and open Failure Intelligence.
5. Generate or view a fraud prediction for an eligible transaction.
6. Open the corresponding alert in Investigation Center.
7. Add a note and update the case disposition.
8. Verify the action appears in audit logs.
9. Open Customer and Merchant Intelligence and verify aggregate values.
10. Run a model experiment and display actual evaluation metrics.
11. Pause and resume the transaction simulator.
12. Generate a report and export CSV/PDF.
13. Mark a notification as read.
14. Update an authorized setting and verify it persists.

---

## 18. Performance and Reliability

- Use server-side pagination and filtering.
- Add MongoDB indexes for common query patterns.
- Aggregate data on the backend rather than downloading all transactions to React.
- Avoid running model training inside a request that blocks the API for a long time; use a background job/process if needed.
- Cache expensive aggregates only when correctness and invalidation are handled.
- Handle MongoDB connection failures gracefully.
- Add timeouts and clear error states.
- Prevent duplicate transaction imports and duplicate alert creation.
- Use structured logs and health-check endpoints.
- Provide loading, empty, error and retry states throughout the UI.

---

## 19. Suggested Repository Structure

```text
PayGuard/
├── frontend/
├── backend/
├── notebooks/
│   ├── 01_data_understanding.ipynb
│   ├── 02_data_cleaning_eda.ipynb
│   ├── 03_feature_engineering.ipynb
│   ├── 04_fraud_classification.ipynb
│   ├── 05_anomaly_detection.ipynb
│   └── 06_model_comparison.ipynb
├── dataset/
│   ├── README.md
│   ├── raw/                 # Do not commit restricted/private datasets
│   └── sample/              # Small synthetic sample data
├── documentation/
│   ├── architecture.md
│   ├── database_schema.md
│   ├── api_documentation.md
│   ├── ml_methodology.md
│   └── testing.md
├── screenshots/
├── .gitignore
└── README.md
```

The HTML screens in the supplied Stitch export can be kept in a design reference folder if useful. They are visual prototypes; they do not automatically provide React components, backend logic, authentication, persistence or working chart data.

---

## 20. Environment Configuration

### Backend `.env.example`

```env
APP_NAME=PayGuard
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
MONGODB_URI=mongodb+srv://<username>:<password>@<cluster>/<database>
MONGODB_DATABASE=payguard_db
JWT_SECRET=<generate-a-long-random-secret>
ACCESS_TOKEN_EXPIRE_MINUTES=30
FRONTEND_ORIGIN=http://localhost:5173
MODEL_DIRECTORY=./models
UPLOAD_DIRECTORY=./uploads
```

### Frontend `.env.example`

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

Never put MongoDB credentials, JWT secrets or private API keys in frontend environment variables. Variables prefixed with `VITE_` are exposed to the browser bundle.

---

## 21. Development Roadmap

| Phase | Work | Deliverable |
|---|---|---|
| 1. Foundation | Repository, Vite, FastAPI, MongoDB connection, environment setup | Running frontend/backend and DB connection |
| 2. Data | Dataset review, cleaning, schema, import and validation | Transactions stored in MongoDB |
| 3. Analytics | Overview, failure, customer and merchant aggregations | Working analytics APIs and charts |
| 4. Authentication | Sign-in, user roles, protected routes | Secure application access |
| 5. Transactions | Explorer, search, filters, details and export | Working transaction workflow |
| 6. ML | Feature engineering, fraud classification, anomaly detection and evaluation | Saved models and measured metrics |
| 7. Fraud workflow | Predictions, alerts, case queue, notes and dispositions | Investigation lifecycle |
| 8. Operations | Monitoring simulator, notifications, reports and settings | Operational modules |
| 9. Quality | Integration, security, responsive testing and bug fixing | Stable release candidate |
| 10. Documentation | README, architecture, dataset and demo guide | Portfolio-ready project |

---

## 22. Definition of Done

PayGuard can be considered a complete academic/portfolio MVP when:

- [ ] All 13 designed screens are implemented as navigable React pages.
- [ ] Frontend uses the approved PayGuard design system consistently.
- [ ] FastAPI backend runs and exposes documented endpoints.
- [ ] MongoDB Atlas connection works.
- [ ] Required collections and indexes are created.
- [ ] User authentication and backend role checks work.
- [ ] Transaction CSV import validates and stores records.
- [ ] Transaction Explorer supports search, filters and pagination.
- [ ] Overview and analytics use backend/database data.
- [ ] Payment failures are analyzed independently from fraud.
- [ ] A properly labelled dataset is used for supervised fraud training.
- [ ] At least two supervised models are trained and compared.
- [ ] At least one anomaly detector is evaluated separately.
- [ ] Model metrics are measured and stored, not hardcoded.
- [ ] Fraud predictions can create reviewable alerts.
- [ ] Investigation notes and dispositions persist.
- [ ] Customer and merchant analytics are available.
- [ ] Live monitoring is clearly identified as simulated unless connected to a genuine feed.
- [ ] CSV/PDF report export works.
- [ ] Notifications and settings persist.
- [ ] Important actions are audit logged.
- [ ] No real payment secrets or sensitive card data are stored.
- [ ] README includes setup, run, dataset, API and demo instructions.
- [ ] Tests cover core workflows.

---

## 23. Academic and Portfolio Deliverables

Recommended final submission materials:

1. Source code for frontend and backend.
2. MongoDB collection/schema documentation.
3. Dataset source and data dictionary.
4. Jupyter notebooks for cleaning, EDA, feature engineering and ML experiments.
5. Model comparison results with confusion matrices and PR-AUC/ROC-AUC.
6. Screenshots of all 13 application pages.
7. API documentation.
8. Test cases and test results.
9. Project report describing problem, objectives, methodology, architecture, implementation and limitations.
10. Presentation slides and a short working demo.

### Suggested Resume Description

**PayGuard — Intelligent Payment Failure & Fraud Pattern Analytics Platform**  
*React.js, Python, FastAPI, MongoDB, Pandas, NumPy, Scikit-learn, XGBoost, Recharts*

- Developed a full-stack fintech analytics platform to monitor payment performance, analyze transaction failures and surface potentially suspicious activity.
- Built interactive dashboards for transaction, customer, merchant and payment-failure analytics.
- Implemented and evaluated machine-learning models for fraud classification and anomaly detection using appropriate evaluation metrics.
- Designed a fraud-alert investigation workflow with analyst notes, case status and audit history.
- Integrated React frontend, FastAPI services and MongoDB persistence.

Only include features and results that have actually been implemented, tested and verified.

---

## 24. Final Implementation Guidance

The Stitch export is the **UI reference**, while this document is the **functional project specification**. Implement the screens as a real application and connect every data-driven component to backend APIs.

Build in this order:

1. Database and backend foundation.
2. Authentication and shared frontend layout.
3. Transaction import and Transaction Explorer.
4. Analytics APIs and Overview/Failure/Customer/Merchant pages.
5. ML training and prediction pipeline.
6. Fraud alerts and Investigation Center.
7. Monitoring, Reports, Notifications and Settings.
8. Testing, security review and documentation.

Do not hardcode dashboard KPIs, chart values, model scores or merchant rankings in the final working application. Use measured data from MongoDB and trained models, or clearly label the view as a demo.

**The goal is not only to reproduce the Stitch design. The goal is to deliver a working, secure, data-driven PayGuard application whose analytics and ML outputs can be explained and verified.**
