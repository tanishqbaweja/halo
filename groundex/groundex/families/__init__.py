"""Registered document families. The last two are eval-only: they never appear in training."""

from .bank_statement import FAMILY as BANK_STATEMENT
from .employment_offer import FAMILY as EMPLOYMENT_OFFER
from .insurance_claim import FAMILY as INSURANCE_CLAIM
from .invoice import FAMILY as INVOICE
from .lab_report import FAMILY as LAB_REPORT
from .lease import FAMILY as LEASE
from .payslip import FAMILY as PAYSLIP
from .purchase_order import FAMILY as PURCHASE_ORDER
from .receipt import FAMILY as RECEIPT
from .utility_bill import FAMILY as UTILITY_BILL

FAMILIES = (
    INVOICE,
    LAB_REPORT,
    LEASE,
    BANK_STATEMENT,
    PURCHASE_ORDER,
    RECEIPT,
    PAYSLIP,
    EMPLOYMENT_OFFER,
    INSURANCE_CLAIM,
    UTILITY_BILL,
)
