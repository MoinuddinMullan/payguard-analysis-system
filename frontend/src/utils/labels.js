export const STATUS_LABELS = {
  SUCCESS: 'Went through',
  FAILED: 'Failed',
  PENDING: 'In progress',
  FLAGGED: 'On hold for review',
}

export const FAILURE_REASON_LABELS = {
  NETWORK_ERROR: 'Network problem',
  TIMEOUT: 'Took too long',
  INSUFFICIENT_FUNDS: 'Not enough balance',
  BANK_SERVER_ERROR: 'Bank system error',
  LIMIT_EXCEEDED: 'Limit exceeded',
  INVALID_DETAILS: 'Wrong details entered',
  Unspecified: 'Reason not provided',
  null: 'Reason not provided',
}

export const RISK_LABELS = {
  LOW: 'Looks normal',
  MEDIUM: 'Worth a glance',
  HIGH: 'Review soon',
  CRITICAL: 'Review now',
}

export const CASE_STATUS_LABELS = {
  OPEN: 'Waiting for review',
  ASSIGNED: 'Assigned',
  UNDER_REVIEW: 'In review',
  CONFIRMED_FRAUD: 'Confirmed fraud',
  FALSE_POSITIVE: 'Not fraud (false alarm)',
  CLOSED: 'Closed',
}

export const DISPOSITION_LABELS = {
  CONFIRMED_FRAUD: 'Confirm as fraud',
  FALSE_POSITIVE: 'Not fraud (false alarm)',
}

export const ENUM_LABELS = {
  ROLES: {
    admin: 'Admin',
    fraud_analyst: 'Fraud analyst',
    financial_analyst: 'Finance analyst',
    viewer: 'Viewer',
  },
  PAYMENT_METHODS: {
    UPI: 'UPI',
    CREDIT_CARD: 'Credit card',
    DEBIT_CARD: 'Debit card',
    WALLET: 'Wallet',
    NET_BANKING: 'Net banking',
  },
  TRANSACTION_STATUSES: STATUS_LABELS,
  FAILURE_REASONS: {
    NETWORK_ERROR: FAILURE_REASON_LABELS.NETWORK_ERROR,
    TIMEOUT: FAILURE_REASON_LABELS.TIMEOUT,
    INSUFFICIENT_FUNDS: FAILURE_REASON_LABELS.INSUFFICIENT_FUNDS,
    BANK_SERVER_ERROR: FAILURE_REASON_LABELS.BANK_SERVER_ERROR,
    LIMIT_EXCEEDED: FAILURE_REASON_LABELS.LIMIT_EXCEEDED,
    INVALID_DETAILS: FAILURE_REASON_LABELS.INVALID_DETAILS,
  },
  MERCHANT_CATEGORIES: {
    'E-Commerce': 'Online shopping',
    Grocery: 'Groceries',
    Travel: 'Travel & bookings',
    'Food Delivery': 'Food delivery',
    Electronics: 'Electronics',
  },
  DEVICE_TYPES: {
    ANDROID: 'Android phone',
    IOS: 'iPhone',
    DESKTOP_WEB: 'Desktop browser',
  },
  DATA_SOURCES: {
    original: 'Original dataset',
    synthetic_demo: 'Demo dataset',
    imported: 'Uploaded file',
    simulator: 'Live simulator',
  },
  LABEL_SOURCES: {
    synthetic_generator: 'Demo generator',
    analyst_confirmed: 'Analyst decision',
    imported_dataset: 'Uploaded dataset',
  },
  RISK_LEVELS: RISK_LABELS,
  ALERT_SOURCES: {
    supervised: 'Risk score alert',
    anomaly: 'Unusual activity alert',
    manual: 'Opened by analyst',
  },
  CASE_STATUSES: CASE_STATUS_LABELS,
  PRIORITIES: {
    CRITICAL: 'Urgent (P1)',
    HIGH: 'High (P2)',
    MEDIUM: 'Normal (P3)',
    LOW: 'Low (P4)',
  },
  DISPOSITIONS: DISPOSITION_LABELS,
  NOTIFICATION_CATEGORIES: {
    CRITICAL_FRAUD: 'Fraud',
    FAILURE_SPIKE: 'Failures',
    ML_MODEL: 'Models',
    INVESTIGATION: 'Cases',
    DATA_IMPORT: 'File uploads',
    MONITORING: 'Live feed',
    SYSTEM: 'System',
  },
  SEVERITIES: {
    CRITICAL: 'Urgent',
    HIGH: 'High',
    MEDIUM: 'Medium',
    INFO: 'Info',
  },
  REPORT_TYPES: {
    DAILY_TRANSACTION_SUMMARY: 'Daily payments summary',
    MONTHLY_PAYMENT_PERFORMANCE: 'Monthly payment health',
    PAYMENT_FAILURE_ANALYSIS: 'Why payments failed',
    FRAUD_INVESTIGATION_SUMMARY: 'Fraud review summary',
    MERCHANT_PERFORMANCE: 'Merchant reliability report',
    CUSTOMER_BEHAVIOUR: 'Customer activity summary',
    ML_MODEL_EVALUATION: 'Model check report',
  },
}

export const REPORT_FRIENDLY_DESCRIPTIONS = {
  DAILY_TRANSACTION_SUMMARY: 'Totals, success rates, and top failure reasons for the day.',
  MONTHLY_PAYMENT_PERFORMANCE: 'Full payment volume and reliability across partners and methods.',
  PAYMENT_FAILURE_ANALYSIS: 'Breakdown of failed payments, error patterns, and retry recovery estimate.',
  FRAUD_INVESTIGATION_SUMMARY: 'Flagged payments, open review cases, and analyst-confirmed outcomes.',
  MERCHANT_PERFORMANCE: 'Comparison of merchant payment success rates and double-check shares.',
  CUSTOMER_BEHAVIOUR: 'Anonymized customer counts, repeated failures, and unusual activity patterns.',
  ML_MODEL_EVALUATION: 'Measured test accuracy and false-alarm rates for trained models.',
}

export const GLOSSARY = {
  successRate: {
    label: 'Payments that went through',
    technical: 'Success Rate',
    tooltip: 'Successful divided by successful plus failed. Pending and on-hold payments are not counted.',
  },
  failureRate: {
    label: 'Payments that failed',
    technical: 'Failure Rate',
    tooltip: 'Failed divided by successful plus failed. Excludes pending and on-hold payments.',
  },
  potentialFraudAlerts: {
    label: 'Payments to double-check',
    technical: 'Potential Fraud Alerts',
    tooltip: 'Flagged by the system for review. Not confirmed fraud.',
  },
  confirmedFraudCases: {
    label: 'Fraud confirmed by an analyst',
    technical: 'Confirmed Fraud Cases',
    tooltip: 'Only counts decisions saved by a human analyst.',
  },
  flagged: {
    label: 'On hold for review',
    technical: 'FLAGGED',
    tooltip: 'Held automatically until an analyst reviews the payment.',
  },
  pending: {
    label: 'In progress',
    technical: 'PENDING',
    tooltip: 'Waiting for a final payment result.',
  },
  riskScore: {
    label: 'Risk level (0–100)',
    technical: 'Risk Score',
    tooltip: 'A warning sign from 0 to 100, not proof of fraud.',
  },
  riskBands: {
    label: 'Risk bands',
    technical: 'Low / Medium / High / Critical',
    tooltip: 'Looks normal, Worth a glance, Review soon, Review now. Cut-offs come from Settings.',
  },
  anomalyScore: {
    label: 'Unusual-behaviour score (0–1)',
    technical: 'Anomaly score',
    tooltip: 'How different a payment looks from normal. Not a fraud probability.',
  },
  topFactors: {
    label: 'What stood out',
    technical: 'Top contributing factors',
    tooltip: 'Patterns noticed in the data, not proven causes.',
  },
  elevatedFailureRate: {
    label: 'Failing more than usual',
    technical: 'Elevated Failure Rate',
    tooltip: 'Failure rate above its category average by the configured margin.',
  },
  fraudAlertRate: {
    label: 'Share of payments double-checked',
    technical: 'Fraud Alert Rate',
    tooltip: 'Alerted payments divided by scored payments. Not confirmed fraud.',
  },
  failureHeatmap: {
    label: 'When payments fail',
    technical: 'Hourly Failure Heatmap',
    tooltip: 'Darker cells show more failures during that 2-hour IST window.',
  },
  providerPerformance: {
    label: 'Which payment partner fails most',
    technical: 'Provider Performance',
    tooltip: 'Fictional demo payment partners; never real gateway connections.',
  },
  markFalsePositive: {
    label: 'Not fraud (false alarm)',
    technical: 'Mark False Positive',
    tooltip: 'Clears the alert and restores the earlier payment status.',
  },
  confirmFraud: {
    label: 'Confirm as fraud',
    technical: 'Confirm Fraud',
    tooltip: 'Saves your decision and label. Does not retrain models automatically.',
  },
  precision: {
    label: 'Alerts that are right',
    technical: 'Precision',
    tooltip: 'Share of flagged alerts that turned out to be fraud.',
  },
  recall: {
    label: 'Fraud caught',
    technical: 'Recall',
    tooltip: 'Share of all fraud cases the model successfully flagged.',
  },
  f1: {
    label: 'Balance of right alerts and caught fraud',
    technical: 'F1',
    tooltip: 'Balances how much fraud was caught against false alarms.',
  },
  rocAuc: {
    label: 'Ranking quality',
    technical: 'ROC-AUC',
    tooltip: 'How well riskier payments rank above safer payments.',
  },
  prAuc: {
    label: 'Fraud-finding quality (main score)',
    technical: 'PR-AUC',
    tooltip: 'Best single score when fraud cases are rare.',
  },
  brierScore: {
    label: 'Probability accuracy',
    technical: 'Brier score',
    tooltip: 'Measures how accurate risk scores are. Lower is better.',
  },
  confusionMatrix: {
    label: 'Right and wrong calls',
    technical: 'Confusion matrix',
    tooltip: 'Counts of correct flags, missed fraud, and false alarms.',
  },
  decisionThreshold: {
    label: 'Decision cut-off',
    technical: 'Decision threshold',
    tooltip: 'The score above which a model flags a payment.',
  },
  timeBasedSplit: {
    label: 'Train on older payments, test on newer',
    technical: 'Time-based split',
    tooltip: 'Trains on older history and tests on newer rows to avoid peeking ahead.',
  },
}

export function getEnumLabel(group, value, fallback = '—') {
  if (value === null || value === undefined || value === '') return fallback
  const map = ENUM_LABELS[group]
  return (map && map[value]) || String(value)
}

export function friendlyStatus(status) {
  return STATUS_LABELS[String(status || '').toUpperCase()] || status || '—'
}

export function friendlyReason(reason) {
  if (!reason) return FAILURE_REASON_LABELS.Unspecified
  return FAILURE_REASON_LABELS[reason] || String(reason).replace(/_/g, ' ')
}

export function friendlyRisk(level) {
  if (!level || level === 'UNSCORED') return 'Not checked yet'
  return RISK_LABELS[String(level).toUpperCase()] || level
}
