"""Description strings for finance endpoints."""

LIST_TRANSACTIONS_DESC = (
    "Retrieve transaction history for a client with pagination support. "
    "Returns list of all transactions (payments, invoices, refunds) with status. "
    "Action: LIST_TRANSACTIONS"
)

GET_BALANCE_DESC = (
    "Get current account balance, credit limit, and account status. "
    "Shows financial position of the client. "
    "Action: GET_BALANCE"
)

CREATE_TRANSACTION_DESC = (
    "Register new transaction (payment, invoice, or refund). "
    "Supports idempotency key to prevent duplicate transactions. "
    "If idempotency key already exists, returns existing transaction. "
    "Action: CREATE_TRANSACTION"
)

GENERATE_INVOICE_DESC = (
    "Generate invoice document (PDF) for one or more orders. "
    "Returns PDF URL and invoice tracking information. "
    "Action: GENERATE_INVOICE"
)
