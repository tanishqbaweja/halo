"""Invoices: the document people most often pull fields out of."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pick, table, two_columns, upper_unmarked

FIELDS = (
    FieldSpec(
        "invoice_number",
        "string",
        ("invoice_number", "invoice_no", "invoice_id"),
        ("The invoice's number or identifier.", "Identifier printed on the invoice."),
    ),
    FieldSpec(
        "issue_date",
        "date",
        ("issue_date", "invoice_date", "date_of_issue"),
        ("Date the invoice was issued.", "The invoice date."),
    ),
    FieldSpec(
        "due_date",
        "date",
        ("due_date", "payment_due_date", "pay_by_date"),
        ("Date by which payment is due.", "Payment deadline."),
    ),
    FieldSpec(
        "payment_terms",
        "string",
        ("payment_terms", "terms"),
        ("Payment terms as written, e.g. 'Net 30'.", "The payment terms stated on the invoice."),
    ),
    FieldSpec(
        "purchase_order_number",
        "string",
        ("purchase_order_number", "po_number", "customer_po"),
        ("The customer's purchase order number that the invoice refers to.",),
    ),
    FieldSpec(
        "seller_name",
        "string",
        ("seller_name", "vendor_name", "supplier_name", "issuer"),
        ("Name of the business that issued the invoice.", "Who the invoice is from."),
    ),
    FieldSpec(
        "seller_address",
        "string",
        ("seller_address", "vendor_address", "supplier_address"),
        ("Postal address of the business that issued the invoice.",),
    ),
    FieldSpec(
        "seller_tax_id",
        "string",
        ("seller_tax_id", "vendor_vat_number", "supplier_tax_number"),
        ("The seller's tax or VAT registration number, without its label.",),
    ),
    FieldSpec(
        "seller_email",
        "string",
        ("seller_email", "vendor_email", "billing_contact_email"),
        ("Email address of the seller.",),
    ),
    FieldSpec(
        "seller_phone",
        "string",
        ("seller_phone", "vendor_phone", "supplier_telephone"),
        ("Telephone number of the seller.",),
    ),
    FieldSpec(
        "buyer_name",
        "string",
        ("buyer_name", "customer_name", "bill_to_name", "client_name"),
        ("Name of the customer being billed.", "Who the invoice is addressed to."),
    ),
    FieldSpec(
        "buyer_address",
        "string",
        ("buyer_address", "customer_address", "billing_address"),
        ("Billing address of the customer (not a shipping address).",),
    ),
    FieldSpec(
        "subtotal",
        "number",
        ("subtotal", "net_amount", "amount_before_tax"),
        ("Sum of the line items before discount, shipping and tax.",),
    ),
    FieldSpec(
        "discount_amount",
        "number",
        ("discount_amount", "discount"),
        ("Discount deducted from the invoice, as a positive number.",),
    ),
    FieldSpec(
        "shipping_cost",
        "number",
        ("shipping_cost", "delivery_charge", "freight_amount"),
        ("Shipping or delivery charge.",),
    ),
    FieldSpec(
        "tax_rate_percent",
        "number",
        ("tax_rate_percent", "vat_rate", "tax_rate"),
        ("Tax rate in percent, e.g. 20 for 20%.",),
    ),
    FieldSpec("tax_amount", "number", ("tax_amount", "vat_amount", "total_tax"), ("Total tax charged.",)),
    FieldSpec(
        "total_amount",
        "number",
        ("total_amount", "invoice_total", "grand_total"),
        ("Total of the invoice including tax, before any payment received.",),
    ),
    FieldSpec(
        "amount_paid",
        "number",
        ("amount_paid", "deposit_received", "payments_received"),
        ("Amount already paid against this invoice.",),
    ),
    FieldSpec(
        "balance_due",
        "number",
        ("balance_due", "amount_outstanding", "remaining_balance"),
        ("Amount still owed after payments received.",),
    ),
    FieldSpec(
        "payment_method",
        "enum",
        ("payment_method", "payment_type"),
        ("How the invoice is to be paid or was paid.",),
        options=("bank_transfer", "card", "cheque", "cash", "direct_debit", "paypal"),
    ),
    FieldSpec(
        "bank_account",
        "string",
        ("bank_account", "iban", "account_number"),
        ("Bank account number or IBAN to pay into, without its label.",),
    ),
)

ITEMS = [
    ("Consulting services", 90, 240),
    ("Annual software licence", 300, 2400),
    ("Office chairs", 80, 420),
    ("A4 copy paper, box of 5 reams", 18, 45),
    ("Freight handling", 40, 300),
    ("Website maintenance", 150, 900),
    ("Laptop stand", 25, 90),
    ("Printer toner cartridge", 35, 140),
    ("Cloud hosting, monthly", 60, 800),
    ("Safety gloves, pack of 100", 9, 30),
    ("Catering, team lunch", 120, 900),
    ("Training workshop", 400, 2500),
    ("Graphic design", 60, 180),
    ("Server rack installation", 500, 3000),
    ("Office cleaning", 80, 400),
    ("LED panel lights", 20, 95),
    ("Translation, per page", 15, 60),
    ("Data analysis report", 300, 1800),
    ("Pallet storage, per month", 12, 45),
    ("Marketing campaign setup", 400, 3000),
    ("Ergonomic keyboard", 30, 160),
    ("Network switch, 24 port", 120, 650),
    ("Legal review, per hour", 150, 450),
    ("Photography session", 200, 1200),
    ("Industrial fasteners, box", 14, 70),
    ("Coffee machine service", 60, 250),
    ("Shipping boxes, bundle of 25", 20, 60),
]
TAX = {
    "US": ("Sales Tax", [0.0, 6.25, 7.0, 7.5, 8.25, 8.875, 9.5]),
    "UK": ("VAT", [20.0, 5.0]),
    "DE": ("USt.", [19.0, 7.0]),
    "FR": ("TVA", [20.0, 10.0]),
    "NL": ("BTW", [21.0, 9.0]),
    "IN": ("GST", [18.0, 12.0, 5.0]),
    "CA": ("HST", [13.0, 15.0]),
    "AU": ("GST", [10.0]),
    "SG": ("GST", [9.0]),
}
TAX_ID = {
    "US": ("EIN", "99-9999999"),
    "UK": ("VAT Reg. No.", "GB 999 9999 99"),
    "DE": ("USt-IdNr.", "DE999999999"),
    "FR": ("N° TVA", "FR99999999999"),
    "NL": ("BTW-nummer", "NL999999999B01"),
    "IN": ("GSTIN", "99AAAAA9999A1Z9"),
    "CA": ("GST/HST No.", "999999999 RT0001"),
    "AU": ("ABN", "99 999 999 999"),
    "SG": ("GST Reg. No.", "M9-9999999-9"),
}
INV_PATTERNS = ["INV-{y}-9999", "AA-999999", "{y}/9999", "F99-99999", "9999999", "INV99999", "BL-{y}-999"]
PO_PATTERNS = ["PO-99999", "4500999999", "PO#99999", "AA-PO-9999", "99999-A"]


def _payment_surface(rng: random.Random, method: str, country: V.Country) -> str:
    d4 = V.ident(rng, "9999")
    if method == "bank_transfer":
        return pick(
            rng,
            "Bank transfer",
            "Wire transfer",
            {
                "UK": "BACS transfer",
                "DE": "SEPA transfer",
                "FR": "SEPA transfer",
                "NL": "SEPA transfer",
                "IN": "NEFT / RTGS transfer",
                "US": "ACH transfer",
            }.get(country.code, "Bank transfer"),
        )
    if method == "card":
        return pick(rng, f"Visa ending {d4}", f"Mastercard ending {d4}", "Credit card", f"Amex ****{d4}")
    if method == "cheque":
        return "Check" if country.code == "US" else "Cheque"
    if method == "direct_debit":
        return "SEPA direct debit" if country.currency == "EUR" else "Direct debit"
    return {"cash": "Cash", "paypal": "PayPal"}[method]


def _bank_account(rng: random.Random, country: V.Country) -> str:
    if country.code in ("UK", "DE", "FR", "NL"):
        prefix = {"UK": "GB", "DE": "DE", "FR": "FR", "NL": "NL"}[country.code]
        bank = V.ident(rng, "AAAA") if country.code in ("UK", "NL") else V.ident(rng, "9999")
        return f"{prefix}{V.ident(rng, '99')} {bank} {V.ident(rng, '9999 9999 9999 99')}".strip()
    return V.ident(rng, rng.choice(["999999999999", "9999 9999 9999", "99999999999999"]))


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    money_style = rng.choice(list(c.money_styles) + ["plain"])
    date_style = rng.choice(c.date_styles)

    def money(x: float) -> Value:
        return Value(
            round(x, 2),
            V.money_text(x, c, None if money_style == "plain" else money_style, plain=money_style == "plain"),
        )

    def date(d: dt.date) -> Value:
        return Value(d.isoformat(), V.fmt_date(d, date_style))

    v: dict[str, Value] = {}
    y = rng.randint(2023, 2026)
    issue = V.date_between(rng, dt.date(y, 1, 5), dt.date(y, 11, 28))
    number = V.ident(rng, rng.choice(INV_PATTERNS).replace("{y}", str(y)))
    v["invoice_number"] = Value(number, number)
    v["issue_date"] = date(issue)
    if rng.random() < 0.8:
        days = rng.choice([7, 14, 15, 30, 30, 45, 60])
        v["due_date"] = date(issue + dt.timedelta(days=days))
        if rng.random() < 0.7:
            terms = pick(rng, f"Net {days}", f"{days} days", f"Payment within {days} days", f"Net {days} days")
            v["payment_terms"] = Value(terms, terms)
    if rng.random() < 0.6:
        po = V.ident(rng, rng.choice(PO_PATTERNS))
        v["purchase_order_number"] = Value(po, po)
    seller = V.company_name(rng, c)
    v["seller_name"] = Value(seller, seller)
    s_addr = V.address(rng, c)
    block = rng.random() < 0.5
    v["seller_address"] = Value(", ".join(s_addr), ("\n" if block else ", ").join(s_addr))
    if rng.random() < (0.3 if c.code == "US" else 0.8):
        label, pattern = TAX_ID[c.code]
        tid = V.ident(rng, pattern)
        v["seller_tax_id"] = Value(tid, tid)
    contact = V.person_name(rng)
    if rng.random() < 0.6:
        mail = V.email_for(rng, contact, seller)
        v["seller_email"] = Value(mail, mail)
    if rng.random() < 0.6:
        tel = V.phone(rng, c)
        v["seller_phone"] = Value(tel, tel)
    buyer = V.company_name(rng, c) if rng.random() < 0.75 else V.person_name(rng)
    while buyer == seller:
        buyer = V.company_name(rng, c)
    v["buyer_name"] = Value(buyer, buyer)
    b_addr = V.address(rng, c)
    if rng.random() < 0.85:
        v["buyer_address"] = Value(", ".join(b_addr), ("\n" if block else ", ").join(b_addr))

    lines = []
    for desc, lo, hi in rng.sample(ITEMS, rng.randint(1, 8)):
        qty = rng.choice([1, 1, 2, 3, 4, 5, 6, 8, 10, 12, 20, 25, 40])
        unit = V.amount(rng, lo, hi)
        lines.append({"desc": desc, "qty": qty, "unit": unit, "total": round(qty * unit, 2)})
    subtotal = round(sum(x["total"] for x in lines), 2)
    discount = round(subtotal * rng.choice([0.05, 0.1, 0.15]), 2) if rng.random() < 0.25 else 0.0
    shipping = V.amount(rng, 8, 180) if rng.random() < 0.3 else 0.0
    tax_name, rates = TAX[c.code]
    rate = rng.choice(rates)
    tax = round((subtotal - discount + shipping) * rate / 100, 2)
    total = round(subtotal - discount + shipping + tax, 2)
    v["subtotal"] = money(subtotal)
    if discount:
        v["discount_amount"] = money(discount)
    if shipping:
        v["shipping_cost"] = money(shipping)
    if rng.random() < 0.8:
        v["tax_rate_percent"] = Value(rate, f"{rate:g}%")
    v["tax_amount"] = money(tax)
    v["total_amount"] = money(total)
    if rng.random() < 0.2:
        paid = round(total * rng.choice([0.25, 0.3, 0.5]), 2)
        v["amount_paid"] = money(paid)
        v["balance_due"] = money(total - paid)
    method = None
    if rng.random() < 0.6:
        method = rng.choice(["bank_transfer", "bank_transfer", "card", "cheque", "cash", "direct_debit", "paypal"])
        v["payment_method"] = Value(method, _payment_surface(rng, method, c))
    if (method in (None, "bank_transfer", "direct_debit")) and rng.random() < 0.6:
        acct = _bank_account(rng, c)
        v["bank_account"] = Value(acct, acct)
    ctx = {
        "country": c,
        "lines": lines,
        "money": (
            lambda x: V.money_text(x, c, None if money_style == "plain" else money_style, plain=money_style == "plain")
        ),
        "currency_note": money_style == "plain",
        "tax_name": tax_name,
        "tax_label": TAX_ID[c.code][0],
        "contact": contact,
        "s_addr": s_addr,
        "b_addr": b_addr,
        "block": block,
        "ship_addr": V.address(rng, c) if rng.random() < 0.35 else None,
        "order_date": V.fmt_date(issue - dt.timedelta(days=rng.randint(3, 20)), date_style)
        if rng.random() < 0.3
        else None,
        "customer_ref": V.ident(rng, "CUST-99999") if rng.random() < 0.4 else None,
        "prev_invoice": V.ident(rng, rng.choice(INV_PATTERNS).replace("{y}", str(y - 1)))
        if rng.random() < 0.25
        else None,
        "remittance": rng.random() < 0.35,
        "date_style": date_style,
    }
    return Record(v, ctx)


# ---------- shared pieces ----------


def _seller_block(r: Record, rng: random.Random) -> list[str]:
    out = [r.m("seller_name")]
    if r.has("seller_address"):
        out.append(r.m("seller_address"))
    contact = []
    if r.has("seller_phone"):
        contact.append(f"{pick(rng, 'Tel', 'Phone', 'T')}: {r.m('seller_phone')}")
    if r.has("seller_email"):
        contact.append(f"{pick(rng, 'Email', 'E-mail', 'E')}: {r.m('seller_email')}")
    if contact:
        out.append(pick(rng, " | ", "  ", " / ").join(contact))
    if r.has("seller_tax_id"):
        out.append(f"{r.context['tax_label']}: {r.m('seller_tax_id')}")
    return out


def _bill_to(r: Record, rng: random.Random) -> list[str]:
    out = [pick(rng, "Bill To:", "BILL TO", "Billed to:", "Customer:", "Invoice to:"), r.m("buyer_name")]
    if r.has("buyer_address"):
        out.append(r.m("buyer_address"))
    return out


def _ship_to(r: Record, rng: random.Random) -> list[str]:
    ship = r.context["ship_addr"]
    if not ship:
        return []
    return [pick(rng, "Ship To:", "SHIP TO", "Deliver to:"), *ship]


def _meta_pairs(r: Record, rng: random.Random) -> list[tuple[str, str]]:
    pairs = [
        (pick(rng, "Invoice No.", "Invoice #", "Invoice Number", "Inv. No.", "Document No."), r.m("invoice_number")),
        (pick(rng, "Invoice Date", "Date", "Date of Issue", "Issued"), r.m("issue_date")),
    ]
    if r.context["order_date"]:
        pairs.append((pick(rng, "Order Date", "Ordered"), r.context["order_date"]))
    if r.has("due_date"):
        pairs.append((pick(rng, "Due Date", "Payment Due", "Due", "Pay By"), r.m("due_date")))
    if r.has("payment_terms"):
        pairs.append((pick(rng, "Terms", "Payment Terms"), r.m("payment_terms")))
    if r.has("purchase_order_number"):
        pairs.append(
            (
                pick(rng, "PO Number", "PO #", "Purchase Order", "Your Order No.", "Customer PO"),
                r.m("purchase_order_number"),
            )
        )
    if r.context["customer_ref"]:
        pairs.append((pick(rng, "Customer ID", "Account Ref."), r.context["customer_ref"]))
    return pairs


def _item_rows(r: Record) -> list[list[str]]:
    fmt = r.context["money"]
    return [[x["desc"], str(x["qty"]), fmt(x["unit"]), fmt(x["total"])] for x in r.context["lines"]]


def _total_pairs(r: Record, rng: random.Random) -> list[tuple[str, str]]:
    pairs = [(pick(rng, "Subtotal", "Sub-total", "Net amount", "Total before tax"), r.m("subtotal"))]
    if r.has("discount_amount"):
        pairs.append((pick(rng, "Discount", "Less discount"), r.m("discount_amount")))
    if r.has("shipping_cost"):
        pairs.append((pick(rng, "Shipping", "Delivery", "Freight", "Shipping & handling"), r.m("shipping_cost")))
    tax = r.context["tax_name"]
    if r.has("tax_rate_percent"):
        pairs.append((f"{tax} {pick(rng, '@ ', '', 'at ')}{r.m('tax_rate_percent')}", r.m("tax_amount")))
    else:
        pairs.append((tax, r.m("tax_amount")))
    paid = r.has("amount_paid")
    pairs.append(
        (
            pick(rng, "Invoice Total", "Total", "TOTAL")
            if paid
            else pick(rng, "Total", "TOTAL", "Total Due", "Grand Total", "Amount Due"),
            r.m("total_amount"),
        )
    )
    if paid:
        pairs.append((pick(rng, "Amount Paid", "Less: deposit received", "Payments received"), r.m("amount_paid")))
        pairs.append((pick(rng, "Balance Due", "Amount Outstanding", "Balance"), r.m("balance_due")))
    return pairs


def _payment_lines(r: Record, rng: random.Random) -> list[str]:
    out = []
    if r.has("payment_method"):
        out.append(
            f"{pick(rng, 'Payment method', 'Payment', 'Paid by', 'Method of payment')}: {r.m('payment_method')}"
        )
    if r.has("bank_account"):
        c = r.context["country"]
        label = "IBAN" if c.code in ("UK", "DE", "FR", "NL") else pick(rng, "Account No.", "A/c No.", "Account number")
        out.append(f"{label}: {r.m('bank_account')}")
    return out


def _currency_note(r: Record, rng: random.Random) -> list[str]:
    if not r.context["currency_note"]:
        return []
    return [
        pick(rng, f"All amounts in {r.context['country'].currency}.", f"Currency: {r.context['country'].currency}")
    ]


def _remittance(r: Record, rng: random.Random, title: str) -> list[str]:
    """A tear-off slip that repeats the reference, the amount and the due date."""
    if not r.context["remittance"]:
        return []
    out = ["", title, f"{pick(rng, 'Invoice', 'Invoice No.', 'Reference')}: {r.m('invoice_number')}"]
    if r.has("balance_due"):
        out.append(f"{pick(rng, 'Balance due', 'Amount outstanding')}: {r.m('balance_due')}")
    else:
        out.append(f"{pick(rng, 'Amount due', 'Total due')}: {r.m('total_amount')}")
    if r.has("due_date"):
        out.append(f"{pick(rng, 'Due by', 'Due date')}: {r.m('due_date')}")
    out.append("Amount enclosed: ____________")
    return out


def _previous(r: Record, rng: random.Random) -> list[str]:
    prev = r.context["prev_invoice"]
    return [f"{pick(rng, 'Replaces invoice', 'Previous invoice', 'See also invoice')}: {prev}"] if prev else []


_TERMS_CLASSIC = [
    "Goods remain the property of the seller until paid in full.",
    "Interest may be charged on overdue amounts at the statutory rate.",
    "Please notify us of any discrepancy within 7 days of receipt.",
    "Returns are accepted within 30 days in original packaging.",
    "Services are provided under our standard terms of business, available on request.",
]
_TERMS_MARKDOWN = [
    "_Payment is accepted in the invoice currency only._",
    "_Bank charges are the responsibility of the payer._",
    "_This invoice is issued in accordance with the agreed statement of work._",
    "_Kindly quote the invoice reference on your remittance._",
]
_TERMS_TWO_COLUMN = [
    "Terms and conditions: all disputes must be raised in writing within fourteen days of the invoice date.",
    "Title in the goods passes on receipt of cleared funds.",
    "A reminder fee may apply to invoices settled after the due date.",
    "Prices include packaging unless stated otherwise.",
]


# ---------- train skins ----------


def classic(r: Record, rng: random.Random) -> str:
    out = _seller_block(r, rng) + ["", pick(rng, "INVOICE", "TAX INVOICE", "Invoice", "SALES INVOICE"), ""]
    out += kv_lines(rng, _meta_pairs(r, rng)) + [""]
    bill, ship = _bill_to(r, rng), _ship_to(r, rng)
    out += bill + ([""] + ship if ship else []) + [""]
    out += _currency_note(r, rng)
    out += table(
        rng,
        [
            pick(rng, "Description", "Item"),
            "Qty",
            pick(rng, "Unit Price", "Rate", "Price"),
            pick(rng, "Amount", "Line Total", "Total"),
        ],
        _item_rows(r),
    )
    out += [""] + kv_lines(rng, _total_pairs(r, rng), style=rng.choice(["aligned", "colon", "dots"])) + [""]
    out += _payment_lines(r, rng)
    out += _previous(r, rng)
    out += [
        "",
        pick(
            rng,
            "Thank you for your business.",
            "Please include the invoice number with your payment.",
            "Questions? Reply to this invoice.",
        ),
    ]
    out += ["", "Terms:"] + [f"- {t}" for t in rng.sample(_TERMS_CLASSIC, rng.randint(1, 3))]
    out += _remittance(
        r, rng, pick(rng, "--- Please detach and return this portion with your payment ---", "REMITTANCE SLIP")
    )
    return "\n".join(out)


def email(r: Record, rng: random.Random) -> str:
    seller = r.m("seller_name")
    head = [
        f"From: {r.m('seller_email')}" if r.has("seller_email") else f"From: accounts team, {seller}",
        f"Subject: Invoice {r.m('invoice_number')}",
        "",
    ]
    greet = (
        pick(rng, "Hello", "Hi", "Dear")
        + " "
        + (r.context["contact"].split(" ")[0] if rng.random() < 0.3 else "team")
        + ","
    )
    body = [f"please find below our invoice to {r.m('buyer_name')}, dated {r.m('issue_date')}."]
    if r.has("buyer_address"):
        body.append(f"It is addressed to {r.m('buyer_address')}.")
    if r.has("purchase_order_number"):
        body.append(f"It covers your purchase order {r.m('purchase_order_number')}.")
    tail = f"The invoice total is {r.m('total_amount')}"
    tail += f", which includes {r.context['tax_name']} of {r.m('tax_amount')}"
    tail += f" at {r.m('tax_rate_percent')}." if r.has("tax_rate_percent") else "."
    body.append(tail)
    body.append(f"The subtotal before tax is {r.m('subtotal')}.")
    if r.has("discount_amount"):
        body.append(f"We applied a discount of {r.m('discount_amount')}.")
    if r.has("shipping_cost"):
        body.append(f"Delivery is charged at {r.m('shipping_cost')}.")
    if r.has("amount_paid"):
        body.append(f"We have received {r.m('amount_paid')} already, so {r.m('balance_due')} remains outstanding.")
    if r.has("due_date"):
        due = f"Payment is due by {r.m('due_date')}"
        due += f" (terms: {r.m('payment_terms')})." if r.has("payment_terms") else "."
        body.append(due)
    elif r.has("payment_terms"):
        body.append(f"Our terms are {r.m('payment_terms')}.")
    if r.has("payment_method"):
        body.append(f"Preferred payment: {r.m('payment_method')}.")
    if r.has("bank_account"):
        body.append(f"Our account for transfers is {r.m('bank_account')}.")
    items = ["", "Items:"] + [f"- {x[0]}: {x[1]} x {x[2]} = {x[3]}" for x in _item_rows(r)]
    sig = ["", pick(rng, "Kind regards,", "Best regards,", "Thanks,"), r.context["contact"], seller]
    if r.has("seller_address"):
        sig.append(r.m("seller_address"))
    if r.has("seller_phone"):
        sig.append(r.m("seller_phone"))
    if r.has("seller_tax_id"):
        sig.append(f"{r.context['tax_label']} {r.m('seller_tax_id')}")
    return "\n".join(head + [greet, " ".join(body)] + _currency_note(r, rng) + items + sig)


def markdown(r: Record, rng: random.Random) -> str:
    out = [f"# {pick(rng, 'Invoice', 'INVOICE')} {r.m('invoice_number')}", ""]
    out += [f"**{label}:** {val}" for label, val in _meta_pairs(r, rng)[1:]] + [""]
    out += ["## From", *_seller_block(r, rng), "", "## To", *_bill_to(r, rng)[1:], ""]
    out += _currency_note(r, rng)
    out += table(rng, ["Item", "Qty", "Unit", "Amount"], _item_rows(r), style="pipe") + [""]
    out += [f"- {label}: {val}" for label, val in _total_pairs(r, rng)]
    pay = _payment_lines(r, rng)
    if pay:
        out += ["", "## Payment", *pay]
    out += _previous(r, rng)
    out += [""] + rng.sample(_TERMS_MARKDOWN, rng.randint(1, 2))
    return "\n".join(out)


# ---------- eval skins (layouts never trained on) ----------


def two_column(r: Record, rng: random.Random) -> str:
    """Text pulled from a two-column PDF: the seller block and the invoice details interleave line by line."""
    left = _seller_block(r, rng)
    right = [f"{label} {val}" for label, val in _meta_pairs(r, rng)]
    out = two_columns(left, right, gap=rng.randint(4, 12)) + [""]
    bill = _bill_to(r, rng)
    ship = _ship_to(r, rng)
    out += two_columns(bill, ship, gap=rng.randint(4, 10)) if ship else bill
    out += [""] + _currency_note(r, rng)
    out += table(rng, ["DESCRIPTION", "QTY", "PRICE", "AMOUNT"], _item_rows(r), style="ragged")
    out += [""] + [f"{upper_unmarked(label)} {val}" for label, val in _total_pairs(r, rng)]
    out += _payment_lines(r, rng)
    out += _previous(r, rng)
    out += ["", "This invoice was generated electronically and is valid without a signature."]
    out += [" ".join(rng.sample(_TERMS_TWO_COLUMN, rng.randint(2, 4)))]
    out += _remittance(r, rng, "REMITTANCE ADVICE")
    return "\n".join(out)


def ledger_statement(r: Record, rng: random.Random) -> str:
    """A terse accounts-system export: one field per line with internal codes and a running ledger."""
    out = [
        "ACCOUNTS RECEIVABLE / DOCUMENT EXPORT",
        f"DOC_TYPE=INVOICE  STATUS={pick(rng, 'OPEN', 'POSTED', 'ISSUED')}",
    ]
    out.append(f"SUPPLIER ......... {r.m('seller_name')}")
    if r.has("seller_address"):
        out.append(f"SUPPLIER ADDR .... {r.m('seller_address')}")
    if r.has("seller_tax_id"):
        out.append(f"SUPPLIER TAX REF . {r.m('seller_tax_id')}")
    if r.has("seller_email"):
        out.append(f"SUPPLIER EMAIL ... {r.m('seller_email')}")
    if r.has("seller_phone"):
        out.append(f"SUPPLIER TEL ..... {r.m('seller_phone')}")
    out.append(f"CUSTOMER ......... {r.m('buyer_name')}")
    if r.has("buyer_address"):
        out.append(f"BILLING ADDR ..... {r.m('buyer_address')}")
    if r.context["ship_addr"]:
        out.append(f"DELIVERY ADDR .... {', '.join(r.context['ship_addr'])}")
    out.append(f"DOC NO ........... {r.m('invoice_number')}")
    out.append(f"DOC DATE ......... {r.m('issue_date')}")
    if r.context["order_date"]:
        out.append(f"ORDER DATE ....... {r.context['order_date']}")
    if r.has("due_date"):
        out.append(f"DUE DATE ......... {r.m('due_date')}")
    if r.has("payment_terms"):
        out.append(f"TERMS ............ {r.m('payment_terms')}")
    if r.has("purchase_order_number"):
        out.append(f"CUST ORDER REF ... {r.m('purchase_order_number')}")
    out += _currency_note(r, rng) + ["", "LINES"]
    out += [f"{i + 1:03d} {x[0]} | qty {x[1]} | {x[2]} | {x[3]}" for i, x in enumerate(_item_rows(r))]
    out += ["", "TOTALS"] + [f"{label} = {val}" for label, val in _total_pairs(r, rng)]
    pay = _payment_lines(r, rng)
    if pay:
        out += ["", "SETTLEMENT", *pay]
    return "\n".join(out)


FAMILY = Family(
    "invoice", FIELDS, sample, train_skins=(classic, email, markdown), eval_skins=(two_column, ledger_statement)
)
