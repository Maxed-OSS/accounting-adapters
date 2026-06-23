"""accounting-adapters.

One normalized interface over public accounting APIs (QuickBooks Online,
Xero, Bill.com, TaxDome, Plaid, FreshBooks, Wave).

The library reads from the named public systems and maps their responses onto
a single normalized data model. It intentionally exposes no destination-ledger
write path beyond those public systems.
"""

from .diff import (
    DiffReport,
    FieldDelta,
    Mismatch,
    diff_accounts,
    diff_bills,
    diff_customers,
    diff_invoices,
    diff_journal_entries,
    diff_records,
    diff_transactions,
    render_report,
)
from .exceptions import (
    AdapterError,
    ApiError,
    AuthError,
    MappingError,
    NotFoundError,
    RateLimitError,
    WebhookVerificationError,
)
from .models import (
    AccountType,
    Bill,
    ChartOfAccounts,
    Customer,
    DocumentStatus,
    Invoice,
    JournalEntry,
    JournalLine,
    LineItem,
    Provider,
    Transaction,
)
from .providers import (
    BaseAdapter,
    BillDotComAdapter,
    FreshBooksAdapter,
    PlaidAdapter,
    QuickBooksAdapter,
    TaxDomeAdapter,
    WaveAdapter,
    XeroAdapter,
)
from .transport import HttpTransport

__version__ = "0.1.0"

__all__ = [
    "__version__",
    # models
    "Provider",
    "AccountType",
    "DocumentStatus",
    "Customer",
    "ChartOfAccounts",
    "LineItem",
    "Invoice",
    "Bill",
    "JournalLine",
    "JournalEntry",
    "Transaction",
    # transport
    "HttpTransport",
    # cross-provider diffing
    "DiffReport",
    "FieldDelta",
    "Mismatch",
    "diff_records",
    "diff_invoices",
    "diff_bills",
    "diff_customers",
    "diff_accounts",
    "diff_transactions",
    "diff_journal_entries",
    "render_report",
    # adapters
    "BaseAdapter",
    "QuickBooksAdapter",
    "XeroAdapter",
    "BillDotComAdapter",
    "TaxDomeAdapter",
    "PlaidAdapter",
    "FreshBooksAdapter",
    "WaveAdapter",
    # exceptions
    "AdapterError",
    "AuthError",
    "RateLimitError",
    "NotFoundError",
    "ApiError",
    "WebhookVerificationError",
    "MappingError",
]
