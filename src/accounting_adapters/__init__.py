"""accounting-adapters.

One normalized interface over public accounting APIs (QuickBooks Online,
Xero, Bill.com, TaxDome, Plaid).

The library reads from the named public systems and maps their responses onto
a single normalized data model. It intentionally exposes no destination-ledger
write path beyond those public systems.
"""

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
    PlaidAdapter,
    QuickBooksAdapter,
    TaxDomeAdapter,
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
    # adapters
    "BaseAdapter",
    "QuickBooksAdapter",
    "XeroAdapter",
    "BillDotComAdapter",
    "TaxDomeAdapter",
    "PlaidAdapter",
    # exceptions
    "AdapterError",
    "AuthError",
    "RateLimitError",
    "NotFoundError",
    "ApiError",
    "WebhookVerificationError",
    "MappingError",
]
