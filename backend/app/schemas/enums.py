"""Single source of truth for all PayGuard enumerations (Master Prompt §5.2)."""

from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    COMPANY = "company"


class AccountStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class ConnectionStatus(str, Enum):
    NOT_CONNECTED = "not_connected"
    CONNECTED = "connected"
    INVALID_CREDENTIALS = "invalid_credentials"
    ERROR = "error"
    DISABLED = "disabled"


class PaymentMethod(str, Enum):
    UPI = "UPI"
    CREDIT_CARD = "CREDIT_CARD"
    DEBIT_CARD = "DEBIT_CARD"
    WALLET = "WALLET"
    NET_BANKING = "NET_BANKING"


class TransactionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PENDING = "PENDING"
    FLAGGED = "FLAGGED"


class FailureReason(str, Enum):
    NETWORK_ERROR = "NETWORK_ERROR"
    TIMEOUT = "TIMEOUT"
    INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"
    BANK_SERVER_ERROR = "BANK_SERVER_ERROR"
    LIMIT_EXCEEDED = "LIMIT_EXCEEDED"
    INVALID_DETAILS = "INVALID_DETAILS"


class MerchantCategory(str, Enum):
    E_COMMERCE = "E-Commerce"
    GROCERY = "Grocery"
    TRAVEL = "Travel"
    FOOD_DELIVERY = "Food Delivery"
    ELECTRONICS = "Electronics"


class DeviceType(str, Enum):
    ANDROID = "ANDROID"
    IOS = "IOS"
    DESKTOP_WEB = "DESKTOP_WEB"


class DataSource(str, Enum):
    ORIGINAL = "original"
    SYNTHETIC_DEMO = "synthetic_demo"
    IMPORTED = "imported"
    SIMULATOR = "simulator"
    GATEWAY_SYNC = "gateway_sync"
    CSV_UPLOAD = "csv_upload"
    INGEST_API = "ingest_api"


class LabelSource(str, Enum):
    SYNTHETIC_GENERATOR = "synthetic_generator"
    ANALYST_CONFIRMED = "analyst_confirmed"
    IMPORTED_DATASET = "imported_dataset"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class PredictionType(str, Enum):
    SUPERVISED = "supervised_fraud_probability"
    ANOMALY = "unsupervised_anomaly"


class AlertSource(str, Enum):
    SUPERVISED = "supervised"
    ANOMALY = "anomaly"
    MANUAL = "manual"


class AlertStatus(str, Enum):
    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    CONFIRMED_FRAUD = "CONFIRMED_FRAUD"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    CLOSED = "CLOSED"


class CaseStatus(str, Enum):
    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    CONFIRMED_FRAUD = "CONFIRMED_FRAUD"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    CLOSED = "CLOSED"


class Priority(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class Disposition(str, Enum):
    CONFIRMED_FRAUD = "CONFIRMED_FRAUD"
    FALSE_POSITIVE = "FALSE_POSITIVE"


class NotificationCategory(str, Enum):
    CRITICAL_FRAUD = "CRITICAL_FRAUD"
    FAILURE_SPIKE = "FAILURE_SPIKE"
    ML_MODEL = "ML_MODEL"
    INVESTIGATION = "INVESTIGATION"
    DATA_IMPORT = "DATA_IMPORT"
    MONITORING = "MONITORING"
    SYSTEM = "SYSTEM"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    INFO = "INFO"


class ExperimentStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ModelStatus(str, Enum):
    READY = "READY"
    DEPLOYED = "DEPLOYED"
    ARCHIVED = "ARCHIVED"
    NOT_DEPLOYABLE = "NOT_DEPLOYABLE"
    FAILED = "FAILED"


class ReportType(str, Enum):
    DAILY_TRANSACTION_SUMMARY = "DAILY_TRANSACTION_SUMMARY"
    MONTHLY_PAYMENT_PERFORMANCE = "MONTHLY_PAYMENT_PERFORMANCE"
    PAYMENT_FAILURE_ANALYSIS = "PAYMENT_FAILURE_ANALYSIS"
    FRAUD_INVESTIGATION_SUMMARY = "FRAUD_INVESTIGATION_SUMMARY"
    MERCHANT_PERFORMANCE = "MERCHANT_PERFORMANCE"
    CUSTOMER_BEHAVIOUR = "CUSTOMER_BEHAVIOUR"
    ML_MODEL_EVALUATION = "ML_MODEL_EVALUATION"
