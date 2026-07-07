"""Synthetic, hand-written sandbox fixtures.

All data here is fictional and contains no real client information. Shapes
mirror the public sandbox documentation of each provider so the mapping code
can be exercised without live credentials.
"""

# -- QuickBooks Online ------------------------------------------------------

QBO_CUSTOMERS_PAGE = {
    "QueryResponse": {
        "Customer": [
            {
                "Id": "1",
                "DisplayName": "Acme Widgets LLC",
                "Active": True,
                "PrimaryEmailAddr": {"Address": "ap@acme-widgets.example"},
                "PrimaryPhone": {"FreeFormNumber": "+1-555-0100"},
                "CurrencyRef": {"value": "USD"},
                "Balance": "1250.00",
            }
        ],
        "maxResults": 1,
    }
}

QBO_ACCOUNTS_PAGE = {
    "QueryResponse": {
        "Account": [
            {
                "Id": "33",
                "Name": "Checking",
                "AccountType": "Bank",
                "AccountSubType": "Checking",
                "AcctNum": "1000",
                "Active": True,
            },
            {
                "Id": "60",
                "Name": "Consulting Income",
                "AccountType": "Income",
                "Active": True,
            },
        ],
        "maxResults": 2,
    }
}

QBO_INVOICES_PAGE = {
    "QueryResponse": {
        "Invoice": [
            {
                "Id": "130",
                "DocNumber": "1037",
                "TxnDate": "2026-05-01",
                "DueDate": "2026-05-31",
                "TotalAmt": "500.00",
                "Balance": "500.00",
                "CurrencyRef": {"value": "USD"},
                "CustomerRef": {"value": "1"},
                "Line": [
                    {
                        "Amount": "500.00",
                        "DetailType": "SalesItemLineDetail",
                        "Description": "Advisory services",
                        "SalesItemLineDetail": {
                            "Qty": 5,
                            "UnitPrice": 100,
                            "ItemAccountRef": {"value": "60"},
                        },
                    }
                ],
            }
        ],
        "maxResults": 1,
    }
}

QBO_BILLS_PAGE = {
    "QueryResponse": {
        "Bill": [
            {
                "Id": "200",
                "DocNumber": "VEND-9",
                "TxnDate": "2026-05-02",
                "DueDate": "2026-06-01",
                "TotalAmt": "320.00",
                "Balance": "0.00",
                "CurrencyRef": {"value": "USD"},
                "VendorRef": {"value": "7"},
                "Line": [
                    {
                        "Amount": "320.00",
                        "DetailType": "AccountBasedExpenseLineDetail",
                        "Description": "Office supplies",
                        "AccountBasedExpenseLineDetail": {
                            "AccountRef": {"value": "80"}
                        },
                    }
                ],
            }
        ],
        "maxResults": 1,
    }
}

# -- Xero -------------------------------------------------------------------

XERO_CONTACTS_PAGE = {
    "Contacts": [
        {
            "ContactID": "c1",
            "Name": "Globex Corp",
            "EmailAddress": "billing@globex.example",
            "ContactStatus": "ACTIVE",
            "DefaultCurrency": "USD",
            "Phones": [
                {"PhoneType": "DEFAULT", "PhoneAreaCode": "555", "PhoneNumber": "0142"}
            ],
            "Balances": {"AccountsReceivable": {"Outstanding": 980.00}},
        }
    ]
}

XERO_ACCOUNTS = {
    "Accounts": [
        {
            "AccountID": "a1",
            "Name": "Sales",
            "Code": "200",
            "Class": "REVENUE",
            "Type": "SALES",
            "Status": "ACTIVE",
            "CurrencyCode": "USD",
        }
    ]
}

XERO_INVOICES_PAGE = {
    "Invoices": [
        {
            "InvoiceID": "i1",
            "Type": "ACCREC",
            "InvoiceNumber": "INV-0042",
            "Status": "AUTHORISED",
            "CurrencyCode": "USD",
            "DateString": "2026-05-10T00:00:00",
            "DueDateString": "2026-06-10T00:00:00",
            "Total": 1100.00,
            "AmountDue": 600.00,
            "Contact": {"ContactID": "c1"},
            "LineItems": [
                {
                    "Description": "Monthly retainer",
                    "Quantity": 1,
                    "UnitAmount": 1100.00,
                    "LineAmount": 1100.00,
                    "AccountCode": "200",
                    "TaxAmount": 0,
                }
            ],
        },
        {
            "InvoiceID": "b1",
            "Type": "ACCPAY",
            "InvoiceNumber": "BILL-7",
            "Status": "PAID",
            "CurrencyCode": "USD",
            "DateString": "2026-05-03T00:00:00",
            "Total": 250.00,
            "AmountDue": 0.00,
            "Contact": {"ContactID": "v9"},
            "LineItems": [
                {"Description": "Hosting", "LineAmount": 250.00, "AccountCode": "404"}
            ],
        },
    ]
}

XERO_JOURNALS_PAGE = {
    "Journals": [
        {
            "JournalID": "j1",
            "JournalDate": "2026-05-31T00:00:00",
            "Reference": "Month-end accrual",
            "JournalLines": [
                {"AccountCode": "200", "Description": "Revenue", "NetAmount": -1000.00},
                {"AccountCode": "610", "Description": "Receivable", "NetAmount": 1000.00},
            ],
        }
    ]
}

XERO_BANK_TRANSACTIONS_PAGE = {
    "BankTransactions": [
        {
            # SPEND = money leaving the account (outflow).
            "BankTransactionID": "bt1",
            "Type": "SPEND",
            "Status": "AUTHORISED",
            "Contact": {"ContactID": "v9", "Name": "ACME Office Supply"},
            "DateString": "2026-05-12T00:00:00",
            "Reference": "Stationery",
            "CurrencyCode": "USD",
            "Total": 120.55,
            "IsReconciled": True,
            "BankAccount": {"AccountID": "ba1", "Code": "090", "Name": "Checking"},
            "LineItems": [
                {"Description": "Paper & toner", "LineAmount": 120.55, "AccountCode": "453"}
            ],
        },
        {
            # RECEIVE = money entering the account (inflow).
            "BankTransactionID": "bt2",
            "Type": "RECEIVE",
            "Status": "AUTHORISED",
            "Contact": {"ContactID": "c1", "Name": "Globex Corp"},
            "DateString": "2026-05-14T00:00:00",
            "Reference": "Invoice INV-0042 payment",
            "CurrencyCode": "USD",
            "Total": 2500.00,
            "IsReconciled": False,
            "BankAccount": {"AccountID": "ba1", "Code": "090", "Name": "Checking"},
            "LineItems": [
                {"Description": "Payment received", "LineAmount": 2500.00, "AccountCode": "200"}
            ],
        },
    ]
}

# -- Bill.com ---------------------------------------------------------------

BILLDOTCOM_VENDORS_PAGE = {
    "results": [
        {
            "id": "00v01",
            "name": "Initech Supplies",
            "email": "ar@initech.example",
            "phone": "+1-555-0190",
            "isActive": "1",
            "balance": "440.00",
        }
    ]
}

BILLDOTCOM_BILLS_PAGE = {
    "results": [
        {
            "id": "00b01",
            "vendorId": "00v01",
            "invoiceNumber": "INIT-55",
            "invoiceDate": "2026-05-04",
            "dueDate": "2026-06-04",
            "amount": "440.00",
            "openAmount": "440.00",
            "paymentStatus": "OPEN",
            "billLineItems": [
                {
                    "description": "Toner cartridges",
                    "amount": "440.00",
                    "chartOfAccountId": "coa-7",
                }
            ],
        }
    ]
}

# -- TaxDome ----------------------------------------------------------------

TAXDOME_ACCOUNTS_PAGE = {
    "data": [
        {
            "id": 501,
            "name": "Wayne Enterprises",
            "email": "finance@wayne.example",
            "phone": "+1-555-0170",
            "active": True,
            "balance": "0.00",
        }
    ],
    "meta": {"total_pages": 1, "current_page": 1},
}

TAXDOME_INVOICES_PAGE = {
    "data": [
        {
            "id": 9001,
            "account_id": 501,
            "number": "TD-2026-12",
            "status": "partial",
            "currency": "USD",
            "issued_at": "2026-04-15",
            "due_at": "2026-04-30",
            "total": "2500.00",
            "balance_due": "1000.00",
            "line_items": [
                {
                    "description": "Business return preparation",
                    "quantity": 1,
                    "rate": "2500.00",
                    "amount": "2500.00",
                }
            ],
        }
    ],
    "meta": {"total_pages": 1, "current_page": 1},
}

# -- FreshBooks -------------------------------------------------------------

FRESHBOOKS_CLIENTS_PAGE = {
    "response": {
        "result": {
            "clients": [
                {
                    "id": 31123,
                    "organization": "Stark Industries",
                    "fname": "Pepper",
                    "lname": "Potts",
                    "email": "ap@stark.example",
                    "home_phone": "+1-555-0123",
                    "currency_code": "USD",
                    "vis_state": 0,
                    "outstanding_balance": {"amount": "1499.50", "code": "USD"},
                }
            ],
            "page": 1,
            "pages": 1,
            "per_page": 100,
            "total": 1,
        }
    }
}

FRESHBOOKS_INVOICES_PAGE = {
    "response": {
        "result": {
            "invoices": [
                {
                    "id": 778001,
                    "invoice_number": "0000031",
                    "customerid": 31123,
                    "v3_status": "partial",
                    "status": 2,
                    "currency_code": "USD",
                    "create_date": "2026-05-12",
                    "due_date": "2026-06-11",
                    "amount": {"amount": "3200.00", "code": "USD"},
                    "outstanding": {"amount": "1200.00", "code": "USD"},
                    "lines": [
                        {
                            "name": "Fractional CFO services",
                            "qty": 1,
                            "unit_cost": {"amount": "3200.00", "code": "USD"},
                            "amount": {"amount": "3200.00", "code": "USD"},
                            "tax_amount1": "0",
                        }
                    ],
                }
            ],
            "page": 1,
            "pages": 1,
            "per_page": 100,
            "total": 1,
        }
    }
}

# -- Wave -------------------------------------------------------------------

WAVE_CUSTOMERS_PAGE = {
    "data": {
        "business": {
            "customers": {
                "pageInfo": {"currentPage": 1, "totalPages": 1},
                "edges": [
                    {
                        "node": {
                            "id": "Q3VzdG9tZXI6MQ==",
                            "name": "Umbrella Corp",
                            "email": "billing@umbrella.example",
                            "phone": "+1-555-0166",
                            "currency": {"code": "USD"},
                            "outstanding": {"amount": "725.00"},
                        }
                    }
                ],
            }
        }
    }
}

WAVE_INVOICES_PAGE = {
    "data": {
        "business": {
            "invoices": {
                "pageInfo": {"currentPage": 1, "totalPages": 1},
                "edges": [
                    {
                        "node": {
                            "id": "SW52b2ljZTo5OQ==",
                            "invoiceNumber": "INV-2026-0099",
                            "status": "PARTIAL",
                            "invoiceDate": "2026-05-18",
                            "dueDate": "2026-06-17",
                            "customer": {"id": "Q3VzdG9tZXI6MQ=="},
                            "currency": {"code": "USD"},
                            "total": {"value": "1800.00"},
                            "amountDue": {"value": "800.00"},
                            "items": [
                                {
                                    "description": "Bookkeeping retainer",
                                    "quantity": 1,
                                    "unitPrice": {"value": "1800.00"},
                                    "total": {"value": "1800.00"},
                                }
                            ],
                        }
                    }
                ],
            }
        }
    }
}

# -- Plaid ------------------------------------------------------------------

PLAID_TRANSACTIONS_PAGE = {
    "accounts": [{"account_id": "acc-1"}],
    "transactions": [
        {
            "transaction_id": "txn-1",
            "account_id": "acc-1",
            "amount": 12.34,
            "iso_currency_code": "USD",
            "date": "2026-05-20",
            "authorized_datetime": "2026-05-20T14:05:00Z",
            "name": "Coffee Roasters",
            "merchant_name": "Coffee Roasters",
            "pending": False,
            "personal_finance_category": {"primary": "FOOD_AND_DRINK"},
        },
        {
            "transaction_id": "txn-2",
            "account_id": "acc-1",
            "amount": -2000.00,
            "iso_currency_code": "USD",
            "date": "2026-05-21",
            "name": "Payroll Deposit",
            "pending": True,
            "category": ["Transfer", "Payroll"],
        },
    ],
    "total_transactions": 2,
}
