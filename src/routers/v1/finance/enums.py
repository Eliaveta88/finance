"""Finance enums."""

from enum import Enum


class TransactionStatus(str, Enum):
    """Transaction status."""

    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TransactionType(str, Enum):
    """Transaction type."""

    PAYMENT = "payment"
    INVOICE = "invoice"
    REFUND = "refund"


class FinanceAction(str, Enum):
    """Finance management actions."""

    CREATE_TRANSACTION = "create_transaction"
    LIST_TRANSACTIONS = "list_transactions"
    GET_BALANCE = "get_balance"
    GENERATE_INVOICE = "generate_invoice"
