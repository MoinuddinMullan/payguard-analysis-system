# PayGuard Plain-Language Glossary

> Generated automatically from [`frontend/src/utils/labels.js`](../frontend/src/utils/labels.js).

## Analytics, Risk & Model Terms

| Plain Label | Technical Term | Meaning (<= 20 words) |
|---|---|---|
| Payments that went through | Success Rate | Successful divided by successful plus failed. Pending and on-hold payments are not counted. |
| Payments that failed | Failure Rate | Failed divided by successful plus failed. Excludes pending and on-hold payments. |
| Payments to double-check | Potential Fraud Alerts | Flagged by the system for review. Not confirmed fraud. |
| Fraud confirmed by an analyst | Confirmed Fraud Cases | Only counts decisions saved by a human analyst. |
| On hold for review | FLAGGED | Held automatically until an analyst reviews the payment. |
| In progress | PENDING | Waiting for a final payment result. |
| Risk level (0–100) | Risk Score | A warning sign from 0 to 100, not proof of fraud. |
| Risk bands | Low / Medium / High / Critical | Looks normal, Worth a glance, Review soon, Review now. Cut-offs come from Settings. |
| Unusual-behaviour score (0–1) | Anomaly score | How different a payment looks from normal. Not a fraud probability. |
| What stood out | Top contributing factors | Patterns noticed in the data, not proven causes. |
| Failing more than usual | Elevated Failure Rate | Failure rate above its category average by the configured margin. |
| Share of payments double-checked | Fraud Alert Rate | Alerted payments divided by scored payments. Not confirmed fraud. |
| When payments fail | Hourly Failure Heatmap | Darker cells show more failures during that 2-hour IST window. |
| Which payment partner fails most | Provider Performance | Fictional demo payment partners; never real gateway connections. |
| Not fraud (false alarm) | Mark False Positive | Clears the alert and restores the earlier payment status. |
| Confirm as fraud | Confirm Fraud | Saves your decision and label. Does not retrain models automatically. |
| Alerts that are right | Precision | Share of flagged alerts that turned out to be fraud. |
| Fraud caught | Recall | Share of all fraud cases the model successfully flagged. |
| Balance of right alerts and caught fraud | F1 | Balances how much fraud was caught against false alarms. |
| Ranking quality | ROC-AUC | How well riskier payments rank above safer payments. |
| Fraud-finding quality (main score) | PR-AUC | Best single score when fraud cases are rare. |
| Probability accuracy | Brier score | Measures how accurate risk scores are. Lower is better. |
| Right and wrong calls | Confusion matrix | Counts of correct flags, missed fraud, and false alarms. |
| Decision cut-off | Decision threshold | The score above which a model flags a payment. |
| Train on older payments, test on newer | Time-based split | Trains on older history and tests on newer rows to avoid peeking ahead. |

## Payment & Case Status Labels

| Stored Enum | Plain Label |
|---|---|
| `SUCCESS` | Went through |
| `FAILED` | Failed |
| `PENDING` | In progress |
| `FLAGGED` | On hold for review |
| `OPEN` | Waiting for review |
| `ASSIGNED` | Assigned |
| `UNDER_REVIEW` | In review |
| `CONFIRMED_FRAUD` | Confirmed fraud |
| `FALSE_POSITIVE` | Not fraud (false alarm) |
| `CLOSED` | Closed |

## Failure Reason Labels

| Stored Enum | Plain Label |
|---|---|
| `NETWORK_ERROR` | Network problem |
| `TIMEOUT` | Took too long |
| `INSUFFICIENT_FUNDS` | Not enough balance |
| `BANK_SERVER_ERROR` | Bank system error |
| `LIMIT_EXCEEDED` | Limit exceeded |
| `INVALID_DETAILS` | Wrong details entered |
| `Unspecified` | Reason not provided |
| `null` | Reason not provided |

## Risk Level Labels

| Stored Enum | Plain Label |
|---|---|
| `LOW` | Looks normal |
| `MEDIUM` | Worth a glance |
| `HIGH` | Review soon |
| `CRITICAL` | Review now |

## Role Labels

| Stored Enum | Plain Label |
|---|---|
| `admin` | Admin |
| `fraud_analyst` | Fraud analyst |
| `financial_analyst` | Finance analyst |
| `viewer` | Viewer |
