"""Utility bills, eval only: electricity, gas and water bills whose meter readings, charges and balances add up.
No layout of this family is ever trained on."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pick, table, two_columns, upper_unmarked

FIELDS = (
    FieldSpec(
        "provider_name",
        "string",
        ("provider_name", "supplier_name", "utility_company"),
        ("Name of the company that issued the bill; not a network operator.", "Who the bill is from."),
    ),
    FieldSpec(
        "customer_name",
        "string",
        ("customer_name", "account_holder", "bill_to_name"),
        ("Name of the customer (account holder) the bill is addressed to.",),
    ),
    FieldSpec(
        "account_number",
        "string",
        ("account_number", "customer_account_number", "account_no"),
        (
            "The customer's account number with the provider, without its label; not a bill number, meter number "
            "or supply point number.",
        ),
    ),
    FieldSpec(
        "service_address",
        "string",
        ("service_address", "supply_address", "premises_address"),
        ("Address of the property where the service is supplied; not a separate postal address for bills.",),
    ),
    FieldSpec(
        "utility_type",
        "enum",
        ("utility_type", "service_type", "commodity"),
        ("Which utility the bill is for.",),
        options=("electricity", "gas", "water"),
    ),
    FieldSpec(
        "billing_period_start",
        "date",
        ("billing_period_start", "period_start_date", "service_from"),
        ("First day of the period the bill covers.",),
    ),
    FieldSpec(
        "billing_period_end",
        "date",
        ("billing_period_end", "period_end_date", "service_to"),
        ("Last day of the period the bill covers.",),
    ),
    FieldSpec(
        "statement_date",
        "date",
        ("statement_date", "bill_date", "issue_date"),
        ("Date the bill was issued; not the last day of the billing period.",),
    ),
    FieldSpec(
        "due_date",
        "date",
        ("due_date", "payment_due_date", "pay_by"),
        ("Date by which the amount due has to be paid.",),
    ),
    FieldSpec(
        "meter_number",
        "string",
        ("meter_number", "meter_serial_number", "meter_serial"),
        (
            "Serial number of the meter, without its label; not a supply point number (MPAN, MPRN, EAN, NMI, "
            "service point ID) or the account number.",
        ),
    ),
    FieldSpec(
        "previous_reading",
        "integer",
        ("previous_reading", "opening_reading", "start_reading"),
        ("Meter reading at the start of the billing period.",),
    ),
    FieldSpec(
        "current_reading",
        "integer",
        ("current_reading", "closing_reading", "end_reading"),
        ("Meter reading at the end of the billing period.",),
    ),
    FieldSpec(
        "consumption",
        "number",
        ("consumption", "usage", "units_used"),
        (
            "Quantity used in this billing period, in the bill's own unit (kWh, cubic metres, CCF, gallons...); "
            "not a daily average or last year's figure.",
        ),
    ),
    FieldSpec(
        "current_charges",
        "number",
        ("current_charges", "charges_this_period", "new_charges"),
        ("Total of this period's new charges including tax, before any previous balance or payments.",),
    ),
    FieldSpec(
        "amount_due",
        "number",
        ("amount_due", "total_due", "amount_to_pay"),
        ("Total amount the customer has to pay on this bill.",),
    ),
    FieldSpec(
        "previous_balance",
        "number",
        ("previous_balance", "balance_from_last_bill", "prior_balance"),
        ("Balance from the previous bill, before payments received since then are taken off.",),
    ),
    FieldSpec(
        "payments_received",
        "number",
        ("payments_received", "payments_since_last_bill", "amount_paid"),
        ("Total of payments received since the previous bill, as a positive number.",),
    ),
    FieldSpec(
        "tariff_name",
        "string",
        ("tariff_name", "rate_plan", "tariff"),
        ("Name of the tariff or rate plan the charges are worked out on.",),
    ),
)

# how a bill names the utility, and words in the provider's name
KINDS = {
    "electricity": (("Electricity", "Electric", "Power"), ("Energy", "Power", "Electric", "Energy Supply")),
    "gas": (("Gas", "Natural Gas"), ("Gas", "Gas & Power", "Energy")),
    "water": (("Water", "Water Supply"), ("Water", "Water Services", "Water Utility")),
}
UNITS = {"electricity": {}, "gas": {"US": "CCF", "IN": "SCM"}, "water": {"US": "gallons", "IN": "kL"}}
DEFAULT_UNIT = {"electricity": "kWh", "gas": "m³", "water": "m³"}
USE_30 = {
    ("electricity", "kWh"): (180, 1100),
    ("gas", "CCF"): (12, 110),
    ("gas", "SCM"): (8, 40),
    ("gas", "m³"): (25, 210),
    ("water", "gallons"): (2400, 9000),
    ("water", "kL"): (9, 32),
    ("water", "m³"): (6, 24),
}
PRICE = {
    "electricity": {
        "USD": (0.11, 0.29),
        "CAD": (0.09, 0.17),
        "GBP": (0.22, 0.31),
        "EUR": (0.27, 0.42),
        "INR": (4.5, 8.5),
        "AUD": (0.26, 0.38),
        "SGD": (0.27, 0.33),
    },
    "gas": {
        "USD": (1.0, 1.9),
        "CAD": (0.18, 0.35),
        "GBP": (0.62, 0.82),
        "EUR": (0.95, 1.6),
        "INR": (47.0, 56.0),
        "AUD": (0.9, 1.4),
        "SGD": (0.9, 1.3),
    },
    "water": {
        "USD": (0.004, 0.012),
        "CAD": (1.3, 2.6),
        "GBP": (1.3, 2.4),
        "EUR": (1.6, 4.5),
        "INR": (7.0, 22.0),
        "AUD": (2.1, 3.6),
        "SGD": (1.4, 1.6),
    },
}
FIXED = {
    "GBP": ("day", 0.28, 0.62),
    "EUR": ("day", 0.25, 0.55),
    "AUD": ("day", 0.85, 1.25),
    "SGD": ("day", 0.15, 0.30),
    "USD": ("month", 8, 18),
    "CAD": ("month", 10, 24),
    "INR": ("month", 40, 150),
}
TAX = {
    "UK": ("VAT", 5.0),
    "DE": ("MwSt.", 19.0),
    "FR": ("TVA", 20.0),
    "NL": ("BTW", 21.0),
    "US": ("Utility users tax", 4.0),
    "CA": ("GST", 5.0),
    "AU": ("GST", 10.0),
    "SG": ("GST", 9.0),
    "IN": ("Electricity duty", 5.0),
}
TARIFFS = {
    "electricity": ("Standard Variable", "Fixed Saver 12M", "Green Fixed 24", "Single Rate Home", "Flexi Home"),
    "gas": ("Standard Variable Gas", "Fixed Gas 12", "Home Gas Flex", "Gas Saver 18M"),
    "water": ("Metered Domestic", "Domestic Metered Tariff", "Standard Household"),
}
LOCAL_TARIFFS = {
    ("electricity", "US"): ("Residential Service RS-1",),
    ("electricity", "IN"): ("LT-1 Domestic",),
    ("gas", "US"): ("Residential Gas Service G-1",),
    ("gas", "IN"): ("Domestic PNG",),
    ("water", "US"): ("Residential Water Service",),
}
UNMETERED_TARIFFS = ("Unmeasured Domestic", "Unmetered Household", "Flat Rate Domestic")
METER_PATTERNS = {
    "electricity": ("E99A999999", "99A9999999", "M999999999", "9999999"),
    "gas": ("G4A99999999", "M99-999999", "9999999"),
    "water": ("WM999999", "99W999999", "9999999"),
}
ACCOUNT_PATTERNS = ("9999 9999 9999", "999999999", "UB-99999999", "99-9999-9999", "999 999 9999")
BILL_PATTERNS = ("B99999999", "INV-9999999", "9999-999999")
USED_WORD = {"electricity": "Electricity used", "gas": "Gas used", "water": "Water used"}
EMAIL_DOMAINS = ("gmail.com", "outlook.com", "yahoo.com", "proton.me", "icloud.com")


def _qty(q: float, c: V.Country, dec: int) -> str:
    """A quantity as the bill prints it: '1,234' or '412.6', and '412,6' with a decimal comma in euro countries."""
    if c.currency == "EUR":
        return f"{q:.{dec}f}".replace(".", ",")
    return f"{q:,.{dec}f}"


def _rate(x: float, c: V.Country) -> str:
    if c.currency == "GBP":
        return f"{x * 100:.2f}p"
    if c.currency == "EUR":
        return f"{x:.4f}".replace(".", ",") + " €"
    if c.currency == "INR":
        return f"₹{x:.2f}"
    return f"{c.symbol}{x:.4f}"


def _supply_ref(rng: random.Random, kind: str, c: V.Country) -> tuple[str, str] | None:
    """A supply point number: a decoy for the meter and account numbers."""
    if kind == "water":
        return None
    if c.code == "UK":
        return (
            ("Supply number (MPAN)", V.ident(rng, "99 9999 9999 999"))
            if kind == "electricity"
            else ("Meter point reference (MPRN)", V.ident(rng, "9999999999"))
        )
    if c.currency == "EUR":
        return ("EAN code", V.ident(rng, "999999999999999999"))
    if c.code == "AU":
        return ("NMI" if kind == "electricity" else "MIRN", V.ident(rng, "99999999999"))
    if c.code in ("US", "CA"):
        return ("Service point ID", V.ident(rng, "9999999999"))
    return None


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    mstyle = rng.choice(c.money_styles)
    dstyle = rng.choice(c.date_styles)

    def money(x: float) -> str:
        return V.money_text(x, c, mstyle)

    def mval(x: float) -> Value:
        return Value(round(x, 2), money(x))

    def dval(d: dt.date) -> Value:
        return Value(d.isoformat(), V.fmt_date(d, dstyle))

    v: dict[str, Value] = {}
    kind = rng.choices(tuple(KINDS), weights=(5, 3, 3))[0]
    unit = UNITS[kind].get(c.code, DEFAULT_UNIT[kind])
    brand = rng.choice(V.COMPANY_A)
    provider = f"{brand} {rng.choice(KINDS[kind][1])}"
    if rng.random() < 0.6:
        provider += f" {rng.choice(c.company_suffixes)}"
    v["provider_name"] = Value(provider, provider)
    customer = V.person_name(rng)
    v["customer_name"] = Value(customer, customer)
    acct = V.ident(rng, rng.choice(ACCOUNT_PATTERNS))
    v["account_number"] = Value(acct, acct)
    lines = V.address(rng, c)
    block = rng.random() < 0.5
    v["service_address"] = Value(", ".join(lines), ("\n" if block else ", ").join(lines))
    v["utility_type"] = Value(kind, rng.choice(KINDS[kind][0]))

    if kind == "water":
        span = rng.choice(((28, 31), (28, 31), (59, 62), (89, 92)))
    else:
        span = (89, 92) if rng.random() < (0.35 if c.code in ("UK", "AU") else 0.1) else (28, 31)
    days = rng.randint(*span)
    y = rng.randint(2023, 2026)
    end = V.date_between(rng, dt.date(y, 1, 20), dt.date(y, 12, 10))
    start = end - dt.timedelta(days=days - 1)
    issued = end + dt.timedelta(days=rng.randint(1, 7))
    due = issued + dt.timedelta(days=rng.randint(14, 24))
    v["billing_period_start"] = dval(start)
    v["billing_period_end"] = dval(end)
    if rng.random() < 0.88:
        v["statement_date"] = dval(issued)
    if rng.random() < 0.85:
        v["due_date"] = dval(due)
    taken = {start, end, issued, due}

    def fresh(d: dt.date) -> str:
        """A decoy date that never repeats one of the bill's own dates."""
        while d in taken:
            d += dt.timedelta(days=1)
        taken.add(d)
        return V.fmt_date(d, dstyle)

    # meter-read bills state both readings and their difference; smart-meter bills only the usage; unmetered none
    if kind == "water" and c.code in ("UK", "IN") and rng.random() < 0.35:
        mode = "unmetered"
    else:
        mode = "read" if rng.random() < 0.72 else "smart"
    lo, hi = USE_30[(kind, unit)]
    use = rng.uniform(lo, hi) * days / 30
    qty, dec = 0.0, 0
    if mode == "read":
        qty = float(max(1, round(use)))
        digits = 7 if unit == "gallons" else rng.choice((5, 5, 6))
        before = rng.randint(10 ** (digits - 2), 10**digits - int(qty) - 1)
        zero = rng.random() < 0.5
        for key, n in (("previous_reading", before), ("current_reading", before + int(qty))):
            v[key] = Value(n, f"{n:0{digits}d}" if zero else str(n))
    elif mode == "smart":
        dec = 1 if unit in ("kWh", "m³") and rng.random() < 0.5 else 0
        qty = max(round(use, dec), 1.0)
    if mode != "unmetered":
        v["consumption"] = Value(qty, _qty(qty, c, dec))
        if rng.random() < 0.9:
            meter = V.ident(rng, rng.choice(METER_PATTERNS[kind]))
            v["meter_number"] = Value(meter, meter)

    if kind == "water" and c.code in ("UK", "AU", "IN", "US"):
        tax = None
    elif c.code == "IN" and kind == "gas":
        tax = ("GST", 5.0)
    elif c.code == "US":
        tax = (TAX["US"][0], rng.choice((2.5, 4.0, 6.0)))
    else:
        tax = TAX[c.code]
    fixed = energy = None
    if mode == "unmetered":
        annual = rng.uniform(380, 720) * (25 if c.code == "IN" else 1)
        parts = [round(annual * days / 365 * share, 2) for share in (0.45, 0.55)]
        unmeasured = [
            ("Water supply charge (unmeasured)", money(parts[0])),
            ("Wastewater charge (unmeasured)", money(parts[1])),
        ]
        net = sum(parts)
    else:
        unmeasured = None
        dp = 2 if c.currency == "INR" else 4
        rate = round(rng.uniform(*PRICE[kind][c.currency]), dp)
        per, flo, fhi = FIXED[c.currency]
        if per == "day":
            frate = round(rng.uniform(flo, fhi), 4)
            fixed_amt = round(frate * days, 2)
            fixed = (f"Standing charge, {days} days at {_rate(frate, c)} per day", money(fixed_amt))
        else:
            months = max(1, round(days / 30))
            frate = round(rng.uniform(flo, fhi), 2)
            fixed_amt = round(frate * months, 2)
            label = "Customer charge" if c.code in ("US", "CA") else "Fixed charge"
            fixed = (f"{label}, {months} x {money(frate)}", money(fixed_amt))
        energy_amt = round(qty * rate, 2)
        energy = (_rate(rate, c), money(energy_amt))
        net = fixed_amt + energy_amt
    tax_amt = round(net * tax[1] / 100, 2) if tax else 0.0
    charges = round(net + tax_amt, 2)
    paid_on = None
    if rng.random() < 0.7:  # an account summary: previous balance and payments are stated together
        prev_bal = round(charges * rng.uniform(0.75, 1.3), 2)
        roll = rng.random()
        paid = prev_bal if roll < 0.7 else float(round(prev_bal * rng.uniform(0.3, 0.9))) if roll < 0.9 else 0.0
        v["previous_balance"] = mval(prev_bal)
        v["payments_received"] = mval(paid)
        total = round(prev_bal - paid + charges, 2)
        if paid:
            paid_on = fresh(start + dt.timedelta(days=rng.randint(3, 20)))
    else:
        total = charges
    v["current_charges"] = mval(charges)
    v["amount_due"] = mval(total)
    if rng.random() < 0.8:
        options = UNMETERED_TARIFFS if mode == "unmetered" else TARIFFS[kind] + LOCAL_TARIFFS.get((kind, c.code), ())
        tariff = rng.choice(options)
        v["tariff_name"] = Value(tariff, tariff)

    def other_qty(lo_f: float, hi_f: float) -> tuple[float, str]:
        """A usage figure for another period, never printed the same as this period's."""
        while True:
            q = round(max(1.0, qty * rng.uniform(lo_f, hi_f)), dec)
            if _qty(q, c, dec) != _qty(qty, c, dec):
                return q, _qty(q, c, dec)

    history = []
    if mode != "unmetered":
        for i in range(5, 0, -1):
            d = start - dt.timedelta(days=1 + (i - 1) * days)
            q, text = other_qty(0.6, 1.4)
            history.append((f"{V.MONTHS[d.month - 1][:3]} {d.year}", q, text))
    mail = None
    if rng.random() < 0.3:  # bills go to a different postal address
        mail = V.address(rng, c)
        while mail == lines:
            mail = V.address(rng, c)
    others = [a for a in V.COMPANY_A if a != brand]
    first, last = customer.split(" ", 1)
    ctx = {
        "country": c,
        "unit": unit,
        "kind": kind,
        "mode": mode,
        "block": block,
        "mail": mail,
        "prov_lines": V.address(rng, c),
        "prov_phone": V.phone(rng, c),
        "web": f"www.{brand.lower()}{rng.choice(('home', 'online', kind))}.com",
        "bill_email": f"bills@{brand.lower()}.com",
        "email": f"{first}.{last}".lower().replace(" ", "").replace("'", "") + "@" + rng.choice(EMAIL_DOMAINS),
        "bill_no": V.ident(rng, rng.choice(BILL_PATTERNS)),
        "flag": rng.choice((("A", "actual"), ("A", "actual"), ("E", "estimated"), ("C", "customer"))),
        "fixed": fixed,
        "energy": energy,
        "unmeasured": unmeasured,
        "tax": (tax[0], tax[1], money(tax_amt)) if tax else None,
        "avg": _qty(qty / days, c, 1) if mode != "unmetered" else None,
        "last_year": other_qty(0.7, 1.3)[1] if mode != "unmetered" and rng.random() < 0.6 else None,
        "history": history,
        "next_read": fresh(end + dt.timedelta(days=days + rng.randint(-3, 3))) if mode == "read" else None,
        "supply_ref": _supply_ref(rng, kind, c) if rng.random() < 0.6 else None,
        "network": f"{rng.choice(others)} Networks" if kind == "electricity" and rng.random() < 0.35 else None,
        "paid_on": paid_on,
    }
    return Record(v, ctx)


# ---------- shared pieces ----------


def _mail_block(r: Record) -> list[str]:
    """The postal address under the customer's name: the supply address itself unless bills go elsewhere."""
    x = r.context
    if x["mail"] is None:
        return [r.m("service_address")]
    return list(x["mail"]) if x["block"] else [", ".join(x["mail"])]


def _supply(r: Record, label: str) -> list[str]:
    return [f"{label}:", r.m("service_address")] if r.context["block"] else [f"{label}: {r.m('service_address')}"]


def _charge_rows(r: Record) -> list[list[str]]:
    x = r.context
    if x["mode"] == "unmetered":
        rows = [list(p) for p in x["unmeasured"]]
    else:
        unit = x["unit"]
        rows = [
            list(x["fixed"]),
            [f"{USED_WORD[x['kind']]}: {r.m('consumption')} {unit} at {x['energy'][0]} per {unit}", x["energy"][1]],
        ]
    if x["tax"]:
        rows.append([f"{x['tax'][0]} at {x['tax'][1]:g}%", x["tax"][2]])
    return rows


def _decoys(r: Record) -> list[tuple[str, str]]:
    x = r.context
    out = []
    if x["avg"]:
        out.append(("Average daily use", f"{x['avg']} {x['unit']}"))
    if x["last_year"]:
        out.append(("Same period last year", f"{x['last_year']} {x['unit']}"))
    if x["supply_ref"]:
        out.append(x["supply_ref"])
    if x["network"]:
        out.append(("Network operator (power cuts)", x["network"]))
    if x["next_read"]:
        out.append(("Next meter reading due around", x["next_read"]))
    return out


# ---------- layouts (all of them are eval layouts: the family never appears in training) ----------


def paper_bill(r: Record, rng: random.Random) -> str:
    """A printed bill: letterhead and address window, label/value summary, readings and charges tables, a pay slip."""
    x = r.context
    unit = x["unit"]
    style = rng.choice(("dots", "aligned", "colon"))
    out = [
        r.m("provider_name"),
        ", ".join(x["prov_lines"]),
        f"{x['web']}  |  {pick(rng, 'Customer service', 'Questions about your bill? Call')} {x['prov_phone']}",
        "",
    ]
    out += [r.m("customer_name")] + _mail_block(r) + ["", f"Your {r.m('utility_type')} bill", ""]
    meta = [("Bill date", r.m("statement_date"))] if r.has("statement_date") else []
    meta += [
        ("Account number", r.m("account_number")),
        ("Bill number", x["bill_no"]),
        ("Billing period", f"{r.m('billing_period_start')} to {r.m('billing_period_end')}"),
    ]
    out += kv_lines(rng, meta, style) + _supply(r, "Supply address")
    out += ["", pick(rng, "ACCOUNT SUMMARY", "Your account at a glance")]
    summary = []
    if r.has("previous_balance"):
        thanks = ", thank you" if r.values["payments_received"].value else ""
        summary += [
            ("Balance from your last bill", r.m("previous_balance")),
            (f"Payments received{thanks}", r.m("payments_received")),
        ]
    summary += [("Charges for this period", r.m("current_charges")), ("Total amount due", r.m("amount_due"))]
    out += kv_lines(rng, summary, style)
    out.append(
        f"Please pay by {r.m('due_date')}."
        if r.has("due_date")
        else "We will collect this amount by direct debit, so there is nothing you need to do."
    )
    out.append("")
    if x["mode"] == "read":
        flag, word = x["flag"]
        meter = r.has("meter_number")
        head = (["Meter"] if meter else []) + ["Previous reading", "Current reading", f"Used ({unit})"]
        row = ([r.m("meter_number")] if meter else []) + [
            f"{r.m('previous_reading')} {flag}",
            f"{r.m('current_reading')} {flag}",
            r.m("consumption"),
        ]
        out += ["YOUR METER READINGS"] + table(rng, head, [row], style=rng.choice(("pipe", "spaces")))
        out.append(f"{flag} = {word} reading")
    elif x["mode"] == "smart":
        meter = f" {r.m('meter_number')}" if r.has("meter_number") else ""
        out += [
            "YOUR USAGE",
            f"Smart meter{meter}: {r.m('consumption')} {unit} used this period, from half-hourly data.",
        ]
    else:
        out.append("Your water supply is not metered; you pay a fixed yearly charge, billed in instalments.")
    out += ["", pick(rng, "How we worked out your charges", "Your charges in detail")]
    if r.has("tariff_name"):
        out.append(f"Tariff: {r.m('tariff_name')}")
    rows = _charge_rows(r) + [["Total charges for this period", r.m("current_charges")]]
    out += table(rng, ["Description", "Amount"], rows, style=rng.choice(("pipe", "spaces")))
    extra = _decoys(r)
    if extra:
        out += [""] + kv_lines(rng, extra, "colon")
    out += [
        "",
        "- " * 30,
        "PAYMENT SLIP",
        f"Account number: {r.m('account_number')}",
        f"Amount due: {r.m('amount_due')}",
    ]
    if r.has("due_date"):
        out.append(f"Due date: {r.m('due_date')}")
    out.append("Amount paid: ______________")
    return "\n".join(out)


def ebill_email(r: Record, rng: random.Random) -> str:
    """A paperless-billing email: header lines and two paragraphs of prose."""
    x = r.context
    unit = x["unit"]
    out = [
        f"From: {r.m('provider_name')} <{x['bill_email']}>",
        f"To: {x['email']}",
        f"Subject: Your {r.m('utility_type')} bill is ready",
        "",
        f"Hi {r.m('customer_name')},",
        "",
    ]
    p1 = [
        f"Your latest bill, for {r.m('billing_period_start')} to {r.m('billing_period_end')}, is now in your "
        f"online account."
    ]
    if r.has("statement_date"):
        p1.append(f"It was issued on {r.m('statement_date')}.")
    p1.append(
        f"The total to pay is {r.m('amount_due')}, "
        + (f"due by {r.m('due_date')}." if r.has("due_date") else "which we will take by direct debit.")
    )
    if r.has("previous_balance"):
        p1.append(
            f"That is your previous balance of {r.m('previous_balance')}, less the "
            f"{r.m('payments_received')} you have paid since your last bill, plus new charges of "
            f"{r.m('current_charges')}."
        )
    else:
        p1.append(f"All of it is new charges for this period, which come to {r.m('current_charges')}.")
    p2 = []
    if x["mode"] == "read":
        meter = f", number {r.m('meter_number')}," if r.has("meter_number") else ""
        p2.append(
            f"Your meter{meter} went from {r.m('previous_reading')} to {r.m('current_reading')}, so you used "
            f"{r.m('consumption')} {unit}."
        )
        if x["flag"][0] == "E":
            p2.append("The latest reading is an estimate, so please send us a reading to keep your bills accurate.")
    elif x["mode"] == "smart":
        meter = f" {r.m('meter_number')}" if r.has("meter_number") else ""
        p2.append(f"Your smart meter{meter} recorded {r.m('consumption')} {unit} over the period.")
    else:
        p2.append("Your home is billed on an unmeasured basis, so there are no meter readings on this bill.")
    if x["avg"]:
        p2.append(f"That works out at {x['avg']} {unit} a day.")
    if x["last_year"]:
        p2.append(f"In the same period last year you used {x['last_year']} {unit}.")
    if r.has("tariff_name"):
        p2.append(f"The tariff used for these charges is {r.m('tariff_name')}.")
    out += [" ".join(p1), "", " ".join(p2), ""]
    out += _supply(r, "Supply address") + [f"Account number: {r.m('account_number')}", ""]
    if x["paid_on"]:
        out += [f"We received your last payment on {x['paid_on']}. Thank you.", ""]
    out += [
        "Thanks,",
        "The Billing Team",
        "",
        "You are receiving this email because you chose paperless billing. Please do not reply to this address.",
    ]
    return "\n".join(out)


def scanned_statement(r: Record, rng: random.Random) -> str:
    """OCR of a two-column statement: blocks interleave line by line, labels in capitals, ragged charge table."""
    x = r.context
    unit = x["unit"]
    left = [r.m("provider_name"), *x["prov_lines"], f"TEL {x['prov_phone']}"]
    right = [f"STATEMENT DATE {r.m('statement_date')}"] if r.has("statement_date") else []
    right += [
        f"ACCOUNT NUMBER {r.m('account_number')}",
        f"INVOICE NO. {x['bill_no']}",
        f"SERVICE FROM {r.m('billing_period_start')}",
        f"SERVICE TO {r.m('billing_period_end')}",
    ]
    if r.has("due_date"):
        right.append(f"PAYMENT DUE {r.m('due_date')}")
    out = two_columns(left, right, gap=rng.randint(6, 16)) + [""]
    out += [r.m("customer_name")] + _mail_block(r) + [""]
    out += ["CUSTOMER STATEMENT", f"SERVICE TYPE: {r.m('utility_type')}"] + _supply(r, "SERVICE ADDRESS") + [""]
    meter = ["METER INFORMATION"]
    if r.has("meter_number"):
        meter.append(f"METER NO. {r.m('meter_number')}")
    if x["mode"] == "read":
        meter += [
            f"PREVIOUS READ {r.m('previous_reading')}",
            f"PRESENT READ {r.m('current_reading')} ({x['flag'][1].upper()})",
            f"USAGE {r.m('consumption')} {unit}",
        ]
    elif x["mode"] == "smart":
        meter.append(f"SMART METER USAGE {r.m('consumption')} {unit}")
    else:
        meter.append("UNMETERED SUPPLY")
    activity = ["ACCOUNT ACTIVITY"]
    if r.has("previous_balance"):
        activity += [f"PREVIOUS BALANCE {r.m('previous_balance')}", f"PAYMENTS RECEIVED {r.m('payments_received')}"]
    activity += [f"CURRENT CHARGES {r.m('current_charges')}", f"TOTAL AMOUNT DUE {r.m('amount_due')}"]
    out += two_columns(meter, activity, gap=rng.randint(5, 12)) + [""]
    rows = [[upper_unmarked(a), b] for a, b in _charge_rows(r)] + [["TOTAL CURRENT CHARGES", r.m("current_charges")]]
    out += ["DETAIL OF CURRENT CHARGES"] + table(rng, ["DESCRIPTION", "AMOUNT"], rows, style="ragged")
    if r.has("tariff_name"):
        out.append(f"RATE SCHEDULE: {r.m('tariff_name')}")
    out += [f"{label.upper()} {value}" for label, value in _decoys(r)]
    out += [
        "",
        "LATE PAYMENT MAY RESULT IN A CHARGE AS SET OUT IN OUR TERMS OF SUPPLY.",
        "RETAIN THIS PORTION FOR YOUR RECORDS.",
    ]
    return "\n".join(out)


def account_portal(r: Record, rng: random.Random) -> str:
    """Text of the online account page: breadcrumb, a bill card, a breakdown, usage and a usage-history bar chart."""
    x = r.context
    unit = x["unit"]
    out = [
        f"{r.m('provider_name')}  >  My account  >  Bills and payments",
        f"Signed in as {r.m('customer_name')}  |  Sign out",
        "",
        f"Account {r.m('account_number')} · {r.m('utility_type')}",
        "Property:",
        r.m("service_address"),
    ]
    if x["mail"]:
        out.append(f"Bills are posted to: {', '.join(x['mail'])}")
    card = [f"Issued {r.m('statement_date')}"] if r.has("statement_date") else []
    card += [
        f"Covers {r.m('billing_period_start')} - {r.m('billing_period_end')}",
        f"To pay: {r.m('amount_due')}" + (f" (due {r.m('due_date')})" if r.has("due_date") else " (direct debit)"),
    ]
    out += ["", "LATEST BILL"] + [f"  {line}" for line in card]
    rows = []
    if r.has("previous_balance"):
        rows += [("Opening balance", r.m("previous_balance")), ("Payments since last bill", r.m("payments_received"))]
    rows.append(("New charges", r.m("current_charges")))
    out += ["", "BREAKDOWN"] + [f"  {label} · {value}" for label, value in rows]
    if x["paid_on"]:
        out.append(f"  Last payment received {x['paid_on']}")
    out += ["", "USAGE"]
    if x["mode"] == "unmetered":
        out.append("  This property has no water meter.")
    else:
        if r.has("meter_number"):
            out.append(
                f"  Meter {r.m('meter_number')}"
                + (f" ({x['flag'][1]} reading)" if x["mode"] == "read" else " (smart)")
            )
        if x["mode"] == "read":
            out += [f"  Start reading: {r.m('previous_reading')}", f"  End reading: {r.m('current_reading')}"]
        out.append(f"  You used {r.m('consumption')} {unit}")
    if x["history"]:
        top = max(q for _, q, _ in x["history"])
        out += ["", f"YOUR PREVIOUS BILLS ({unit} used, by period end)"]
        out += [f"  {label:<9}{'#' * max(1, round(16 * q / top)):<17}{text}" for label, q, text in x["history"]]
    if r.has("tariff_name"):
        out += ["", f"Your plan: {r.m('tariff_name')}"]
    if x["supply_ref"]:
        out.append(f"{x['supply_ref'][0]}: {x['supply_ref'][1]}")
    out += ["", "Pay now  |  Set up a payment plan  |  Submit a meter reading  |  Download PDF"]
    return "\n".join(out)


FAMILY = Family(
    "utility_bill",
    FIELDS,
    sample,
    train_skins=(paper_bill, ebill_email),
    eval_skins=(scanned_statement, account_portal),
    eval_only=True,
)
