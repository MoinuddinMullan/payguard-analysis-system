export const ROLES = ['admin', 'fraud_analyst', 'financial_analyst', 'viewer']

export const PAYMENT_METHODS = ['UPI', 'CREDIT_CARD', 'DEBIT_CARD', 'WALLET', 'NET_BANKING']

export const PAYMENT_METHOD_LABELS = {
  UPI: 'UPI',
  CREDIT_CARD: 'Credit Card',
  DEBIT_CARD: 'Debit Card',
  WALLET: 'Wallet',
  NET_BANKING: 'Net Banking',
}

export const TRANSACTION_STATUSES = ['SUCCESS', 'FAILED', 'PENDING', 'FLAGGED']

export const FAILURE_REASONS = [
  'NETWORK_ERROR',
  'TIMEOUT',
  'INSUFFICIENT_FUNDS',
  'BANK_SERVER_ERROR',
  'LIMIT_EXCEEDED',
  'INVALID_DETAILS',
]

export const MERCHANT_CATEGORIES = ['E-Commerce', 'Grocery', 'Travel', 'Food Delivery', 'Electronics']

export const DEVICE_TYPES = ['ANDROID', 'IOS', 'DESKTOP_WEB']

export const DATA_SOURCES = ['original', 'synthetic_demo', 'imported', 'simulator']

export const LABEL_SOURCES = ['synthetic_generator', 'analyst_confirmed', 'imported_dataset']

export const RISK_LEVELS = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']

export const ALERT_SOURCES = ['supervised', 'anomaly', 'manual']

export const CASE_STATUSES = ['OPEN', 'UNDER_REVIEW', 'CONFIRMED_FRAUD', 'FALSE_POSITIVE', 'CLOSED']

export const PRIORITIES = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']

export const PRIORITY_LABELS = {
  CRITICAL: 'P1 CRITICAL',
  HIGH: 'P2 HIGH',
  MEDIUM: 'P3 MEDIUM',
  LOW: 'P4 LOW',
}

export const DISPOSITIONS = ['CONFIRMED_FRAUD', 'FALSE_POSITIVE']

export const NOTIFICATION_CATEGORIES = [
  'CRITICAL_FRAUD',
  'FAILURE_SPIKE',
  'ML_MODEL',
  'INVESTIGATION',
  'DATA_IMPORT',
  'MONITORING',
  'SYSTEM',
]

export const SEVERITIES = ['CRITICAL', 'HIGH', 'MEDIUM', 'INFO']

export const REPORT_TYPES = [
  { value: 'DAILY_TRANSACTION_SUMMARY', label: 'Daily Transaction Summary' },
  { value: 'MONTHLY_PAYMENT_PERFORMANCE', label: 'Monthly Payment Performance' },
  { value: 'PAYMENT_FAILURE_ANALYSIS', label: 'Payment Failure Analysis' },
  { value: 'FRAUD_INVESTIGATION_SUMMARY', label: 'Fraud & Investigation Summary' },
  { value: 'MERCHANT_PERFORMANCE', label: 'Merchant Performance' },
  { value: 'CUSTOMER_BEHAVIOUR', label: 'Customer Behaviour' },
  { value: 'ML_MODEL_EVALUATION', label: 'ML Model Evaluation' },
]

export const DATE_RANGES = [
  { value: 'today', label: 'Today' },
  { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' },
  { value: '90d', label: 'Last 90 days' },
  { value: 'custom', label: 'Custom range' },
]

export const ROLE_LABELS = {
  admin: 'Administrator',
  fraud_analyst: 'Fraud Analyst',
  financial_analyst: 'Financial Analyst',
  viewer: 'Viewer',
}

export const ROLE_VALUES = ROLES
export const ALERT_STATUS_VALUES = CASE_STATUSES
export const SEVERITY_VALUES = SEVERITIES
export const PRIORITY_VALUES = PRIORITIES
export const NOTIFICATION_CATEGORY_VALUES = NOTIFICATION_CATEGORIES
export const REPORT_TYPE_VALUES = REPORT_TYPES.map((r) => r.value)
