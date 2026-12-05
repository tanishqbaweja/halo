"""Purchase orders: a company orders goods or services from a supplier, with delivery, commercial and approval
details around the order lines."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pad, pick, table, two_columns, upper_unmarked

INCOTERMS = ("exw", "fca", "fob", "cif", "dap", "ddp")
SHIP_METHODS = ("ground", "air", "sea", "courier")

FIELDS = (
    FieldSpec(
        "po_number",
        "string",
        ("po_number", "purchase_order_number", "order_number"),
        (
            "The purchase order's own number, without its label (not a requisition, quote or line number).",
            "Identifier of this purchase order as printed.",
        ),
    ),
    FieldSpec(
        "po_date",
        "date",
        ("po_date", "order_date", "date_of_order"),
        (
            "Date the purchase order was issued (not a quote, approval, print or delivery date).",
            "The date of the purchase order.",
        ),
    ),
    FieldSpec(
        "buyer_company",
        "string",
        ("buyer_company", "purchasing_company", "ordering_company"),
        (
            "Name of the company that issues the purchase order and buys the goods or services.",
            "The buying organisation placing the order.",
        ),
    ),
    FieldSpec(
        "buyer_contact",
        "string",
        ("buyer_contact", "buyer_contact_name", "purchasing_contact"),
        (
            "Person named as the buyer or purchasing contact for this order (not the requisitioner, the approver "
            "or a delivery contact).",
        ),
    ),
    FieldSpec(
        "buyer_email",
        "string",
        ("buyer_email", "buyer_contact_email", "purchaser_email"),
        ("Email address of the buyer contact person (not an accounts-payable mailbox or a supplier address).",),
    ),
    FieldSpec(
        "supplier_name",
        "string",
        ("supplier_name", "vendor_name", "seller_name"),
        ("Name of the supplier (vendor) the order is placed with.", "Company the goods or services are ordered from."),
    ),
    FieldSpec(
        "supplier_address",
        "string",
        ("supplier_address", "vendor_address", "seller_address"),
        ("Postal address of the supplier (vendor).",),
    ),
    FieldSpec(
        "vendor_number",
        "string",
        ("vendor_number", "vendor_id", "supplier_number"),
        (
            "The buyer's vendor (supplier) number for this supplier, without its label (not the buyer's own "
            "customer number at the supplier).",
        ),
    ),
    FieldSpec(
        "ship_to_address",
        "string",
        ("ship_to_address", "delivery_address", "ship_to"),
        ("Address the goods are to be delivered to (ship-to), not the billing or supplier address.",),
    ),
    FieldSpec(
        "requested_delivery_date",
        "date",
        ("requested_delivery_date", "delivery_date", "need_by_date"),
        ("Date by which the buyer wants the goods delivered (requested or required delivery date).",),
    ),
    FieldSpec(
        "payment_terms",
        "string",
        ("payment_terms", "terms_of_payment", "terms"),
        ("Payment terms as written, e.g. 'Net 30'.",),
    ),
    FieldSpec(
        "incoterm",
        "enum",
        ("incoterm", "incoterms_rule", "trade_terms"),
        ("Incoterms rule that applies to the delivery.",),
        options=INCOTERMS,
    ),
    FieldSpec(
        "shipping_method",
        "enum",
        ("shipping_method", "ship_via", "transport_mode"),
        ("How the goods are to be shipped (mode of transport).",),
        options=SHIP_METHODS,
    ),
    FieldSpec(
        "quote_reference",
        "string",
        ("quote_reference", "quotation_number", "quote_number"),
        ("Number of the supplier's quotation this order is based on, without its label or date.",),
    ),
    FieldSpec(
        "cost_center",
        "string",
        ("cost_center", "cost_centre", "cost_center_code"),
        ("Cost centre the purchase is charged to, as printed (not a GL account or project code).",),
    ),
    FieldSpec(
        "approver_name",
        "string",
        ("approver_name", "approved_by", "authorised_by"),
        ("Person who approved or authorised the purchase order.",),
    ),
    FieldSpec(
        "subtotal",
        "number",
        ("subtotal", "order_subtotal", "goods_total"),
        ("Sum of the order lines before shipping and tax.",),
    ),
    FieldSpec(
        "shipping_cost",
        "number",
        ("shipping_cost", "freight_charge", "freight_amount"),
        ("Freight or shipping charge on the order.",),
    ),
    FieldSpec(
        "tax_amount",
        "number",
        ("tax_amount", "total_tax", "vat_amount"),
        (
            "Total tax on the order (VAT, GST or sales tax); when the tax is split into several lines, their "
            "stated total.",
        ),
    ),
    FieldSpec(
        "total_amount",
        "number",
        ("total_amount", "order_total", "grand_total"),
        ("Total value of the purchase order, including shipping and any tax shown.",),
    ),
)

# description, unit of measure, lowest and highest unit price in US dollars
GOODS = {
    "industrial": [
        ("Deep groove ball bearing 6205-2RS", "EA", 3.5, 12),
        ("Hex bolt M10x40, zinc plated, box of 100", "BOX", 9, 28),
        ("Nitrile gloves, size L, box of 100", "BOX", 6, 15),
        ("Hydraulic hose 1/2in, per metre", "M", 4, 14),
        ("Safety glasses, clear lens", "EA", 3, 11),
        ("Cable ties 300mm, pack of 100", "PK", 4, 12),
        ("Cutting discs 125mm, pack of 10", "PK", 14, 40),
        ("Lithium grease, 400g cartridge", "EA", 5, 16),
        ("Absorbent pads, bale of 200", "BALE", 45, 120),
        ("Hi-vis vest, size XL", "EA", 4, 12),
    ],
    "office_it": [
        ("Laptop 14in, 16GB RAM, 512GB SSD", "EA", 650, 1400),
        ("Monitor 27in QHD", "EA", 180, 420),
        ("USB-C docking station", "EA", 120, 260),
        ("Wireless keyboard and mouse set", "SET", 35, 90),
        ("Toner cartridge, black, high yield", "EA", 60, 190),
        ("A4 copy paper 80gsm, box of 5 reams", "BOX", 18, 42),
        ("Ergonomic mesh office chair", "EA", 160, 480),
        ("Network switch, 24 port", "EA", 140, 650),
        ("Headset with noise-cancelling microphone", "EA", 40, 150),
        ("USB-C charger 65W", "EA", 25, 70),
    ],
    "laboratory": [
        ("Nitrile gloves, size M, box of 100", "BOX", 6, 15),
        ("Pipette tips 200uL, rack of 96", "RACK", 6, 18),
        ("Centrifuge tubes 50mL, pack of 500", "PK", 70, 180),
        ("Petri dishes 90mm, sleeve of 20", "SLV", 5, 14),
        ("Ethanol 70%, 5 L", "CAN", 18, 45),
        ("Microscope slides, box of 72", "BOX", 6, 20),
        ("Lab coat, size L", "EA", 18, 45),
        ("Transfer pipettes 3mL, pack of 500", "PK", 25, 60),
    ],
    "packaging": [
        ("Corrugated boxes 400x300x300, bundle of 25", "BDL", 18, 45),
        ("Packing tape 48mm x 66m", "ROLL", 1.5, 4),
        ("Bubble wrap 750mm x 100m", "ROLL", 25, 60),
        ("Void fill paper, 5kg", "BOX", 20, 45),
        ("Shipping labels 100x150, roll of 500", "ROLL", 9, 25),
        ("Stretch film 500mm x 300m", "ROLL", 12, 28),
        ("Wooden pallet 1200x800", "EA", 9, 18),
    ],
    "food_service": [
        ("Arabica coffee beans, 1 kg", "KG", 14, 32),
        ("Basmati rice, 25 kg sack", "SACK", 25, 60),
        ("Extra virgin olive oil, 5 L tin", "TIN", 28, 70),
        ("Plain flour, 25 kg sack", "SACK", 12, 28),
        ("Cane sugar, 25 kg sack", "SACK", 18, 40),
        ("Takeaway cups 12oz, case of 1000", "CS", 60, 140),
        ("Paper napkins 2-ply, case of 3000", "CS", 25, 60),
    ],
}
SERVICES = [
    ("Consulting services, phase 1", "HR", 90, 220),
    ("On-site installation and commissioning", "DAY", 600, 1400),
    ("Preventive maintenance visit", "EA", 250, 900),
    ("Software implementation support", "HR", 80, 180),
    ("Annual calibration service", "EA", 300, 1200),
    ("Training workshop, one day", "DAY", 800, 2400),
    ("Translation of technical manual, per page", "PAGE", 15, 45),
    ("Office cleaning, monthly", "MO", 400, 1800),
]
SCALE = {"USD": 1.0, "GBP": 0.8, "EUR": 0.92, "INR": 80.0, "CAD": 1.35, "AUD": 1.5, "SGD": 1.35}
PORTS = {
    "US": ["Los Angeles", "Savannah", "Houston", "New York"],
    "UK": ["Felixstowe", "Southampton", "London Gateway"],
    "DE": ["Hamburg", "Bremerhaven"],
    "FR": ["Le Havre", "Marseille-Fos"],
    "NL": ["Rotterdam", "Amsterdam"],
    "IN": ["Nhava Sheva", "Chennai", "Mundra"],
    "CA": ["Vancouver", "Montreal", "Halifax"],
    "AU": ["Port Botany", "Melbourne", "Brisbane"],
    "SG": ["Singapore"],
}
TAX = {
    "US": (("Sales tax",), (6.25, 7.0, 7.25, 8.25, 8.875)),
    "UK": (("VAT",), (20.0,)),
    "DE": (("VAT", "USt."), (19.0,)),
    "FR": (("VAT", "TVA"), (20.0,)),
    "NL": (("VAT", "BTW"), (21.0,)),
    "IN": (("IGST",), (18.0, 12.0)),
    "CA": (("HST",), (13.0,)),
    "AU": (("GST",), (10.0,)),
    "SG": (("GST",), (9.0,)),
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
SHIP_SURFACES = {
    "ground": ("Ground", "Road freight", "Truck (LTL)", "Ground freight", "Road haulage"),
    "air": ("Air freight", "Air cargo", "Airfreight"),
    "sea": ("Sea freight", "Ocean freight (FCL)", "Ocean freight (LCL)", "Sea freight, 20ft container"),
    "courier": ("Courier", "Express courier", "Courier, next day", "Parcel courier"),
}
TERMS = [
    "Net 30",
    "Net 45",
    "Net 60",
    "Net 30 days",
    "30 days net",
    "45 days from invoice date",
    "60 days end of month",
    "2% 10, Net 30",
    "Payment within 30 days of receipt of invoice",
    "Net 14",
]
TERMS_IN = ["30 days credit", "45 days from date of invoice", "100% within 30 days of delivery"]
PO_PATTERNS = ["4500999999", "PO-{y}-99999", "PO{y}9999", "AA-PO-99999", "99999999"]
QUOTE_PATTERNS = ["Q-{y}-9999", "QT99999", "SQ/999/{y}", "QUO-99999", "{y}-Q999"]
VENDOR_PATTERNS = ["V-99999", "1000999", "SUP-9999", "70999", "VEND99999"]
CC_PATTERNS = ["CC-9999", "9999", "99999", "CC9999", "KST 9999"]
PART_PATTERNS = ["AA-9999-99", "999-9999", "AAA9999", "99-AA-999"]
CONTACT_TITLES = ["Buyer", "Senior Buyer", "Purchasing Officer", "Procurement Specialist", "Category Buyer"]
APPROVER_TITLES = [
    "Procurement Manager",
    "Head of Purchasing",
    "Finance Director",
    "Operations Manager",
    "Plant Manager",
    "Chief Financial Officer",
]


def _city(lines: list[str], code: str) -> str:
    """The town of an address made by `values.address`."""
    last = lines[-1]
    if code in ("US", "CA", "IN"):
        return last.split(",")[0]
    if code in ("DE", "FR"):
        return last.split(" ", 1)[1]
    if code == "NL":
        return last.split(" ", 2)[2]
    if code in ("UK", "AU"):
        return last.split(" ")[0]
    return "Singapore"


def _domain(company: str) -> str:
    return "".join(ch for ch in company.split(" ")[0].lower() if ch.isalnum())


def _qty_choices(uom: str, hi: float) -> list[int]:
    if uom == "HR":
        return [8, 12, 16, 20, 24, 32, 40, 60, 80, 120]
    if uom in ("DAY", "MO", "EA") and hi >= 250:
        return [1, 1, 2, 3, 4, 5, 6, 10, 12]
    if hi >= 100:
        return [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25]
    return [10, 12, 20, 24, 25, 40, 48, 50, 60, 100, 120, 200, 250, 500]


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    foreign = rng.random() < 0.3
    sc = V.COUNTRIES[rng.choice([k for k in V.COUNTRIES if k != c.code])] if foreign else c
    plain = rng.random() < 0.3
    money_style = rng.choice(c.money_styles)
    date_style = rng.choice(c.date_styles)
    block = rng.random() < 0.6

    def fmt(x: float) -> str:
        return V.money_text(x, c, money_style, plain=plain)

    def money(x: float) -> Value:
        return Value(round(x, 2), fmt(x))

    def date(d: dt.date) -> Value:
        return Value(d.isoformat(), V.fmt_date(d, date_style))

    def addr(lines: list[str]) -> Value:
        return Value(", ".join(lines), ("\n" if block else ", ").join(lines))

    people: list[str] = []

    def person() -> str:
        name = V.person_name(rng)
        while any(name.split(" ", 1)[1] == p.split(" ", 1)[1] for p in people):
            name = V.person_name(rng)
        people.append(name)
        return name

    v: dict[str, Value] = {}
    services = rng.random() < 0.15
    y = rng.randint(2023, 2026)
    po_day = V.date_between(rng, dt.date(y, 1, 4), dt.date(y, 12, 8))
    if c.code == "IN" and rng.random() < 0.5:
        fy = po_day.year if po_day.month >= 4 else po_day.year - 1
        number = V.ident(rng, f"PO/{fy % 100:02d}-{(fy + 1) % 100:02d}/9999")
    else:
        number = V.ident(rng, rng.choice(PO_PATTERNS).replace("{y}", str(y)))
    v["po_number"] = Value(number, number)
    v["po_date"] = date(po_day)
    buyer = V.company_name(rng, c)
    supplier = V.company_name(rng, sc)
    while supplier.split(" ")[0] == buyer.split(" ")[0]:
        supplier = V.company_name(rng, sc)
    v["buyer_company"] = Value(buyer, buyer)
    v["supplier_name"] = Value(supplier, supplier)
    contact = person()
    if rng.random() < 0.9:
        v["buyer_contact"] = Value(contact, contact)
        if rng.random() < 0.65:
            mail = V.email_for(rng, contact, buyer)
            v["buyer_email"] = Value(mail, mail)
    s_addr = V.address(rng, sc)
    if rng.random() < 0.9:
        v["supplier_address"] = addr(s_addr)
    if rng.random() < 0.6:
        vn = V.ident(rng, rng.choice(VENDOR_PATTERNS))
        v["vendor_number"] = Value(vn, vn)
    hq = V.address(rng, c)
    ship = V.address(rng, c)
    inco = None
    if not services:
        v["ship_to_address"] = addr(ship)
        if rng.random() < 0.8:
            v["requested_delivery_date"] = date(po_day + dt.timedelta(days=rng.randint(5, 75)))
        if foreign:
            if rng.random() < 0.9:
                inco = rng.choices(INCOTERMS, weights=[1, 2, 3, 3, 2, 1])[0]
        elif rng.random() < 0.5:
            inco = rng.choice(["exw", "fca", "dap", "dap", "ddp"])
        method = None
        land = {c.code, sc.code} <= {"DE", "FR", "NL"} or {c.code, sc.code} <= {"US", "CA"}
        if inco in ("fob", "cif"):
            method = "sea"  # sea-only rules: the mode is always stated with them
        elif foreign:
            if rng.random() < 0.85:
                method = rng.choice(["sea", "air", "courier"] + (["ground", "ground"] if land else []))
        elif rng.random() < 0.7:
            big = c.code in ("US", "CA", "AU", "IN")
            method = rng.choice(["ground", "ground", "courier", "courier"] + (["air"] if big else []))
        if inco:
            place = {
                "exw": _city(s_addr, sc.code),
                "fca": _city(s_addr, sc.code),
                "fob": rng.choice(PORTS[sc.code]),
                "cif": rng.choice(PORTS[c.code]),
                "dap": _city(ship, c.code),
                "ddp": _city(ship, c.code),
            }[inco]
            text = inco.upper() if rng.random() < 0.15 else f"{inco.upper()} {place}"
            text += rng.choice(["", "", " (Incoterms 2020)", ", Incoterms 2020", " (Incoterms® 2020)"])
            v["incoterm"] = Value(inco, text)
        if method:
            v["shipping_method"] = Value(method, rng.choice(SHIP_SURFACES[method]))
    if rng.random() < 0.85:
        terms = rng.choice(TERMS + (TERMS_IN if c.code == "IN" else []))
        v["payment_terms"] = Value(terms, terms)
    quote_date = None
    if rng.random() < 0.55:
        q = V.ident(rng, rng.choice(QUOTE_PATTERNS).replace("{y}", str(y)))
        v["quote_reference"] = Value(q, q)
        if rng.random() < 0.7:
            quote_date = V.fmt_date(po_day - dt.timedelta(days=rng.randint(2, 40)), date_style)
    if rng.random() < 0.55:
        cc = V.ident(rng, rng.choice(CC_PATTERNS))
        v["cost_center"] = Value(cc, cc)
    approver = person()
    approval_date = None
    if rng.random() < 0.7:
        v["approver_name"] = Value(approver, approver)
        if rng.random() < 0.5:
            approval_date = V.fmt_date(po_day - dt.timedelta(days=rng.randint(1, 3)), date_style)

    scale = SCALE[c.currency]
    pool = SERVICES if services else GOODS[rng.choice(list(GOODS))]
    n = rng.randint(1, 4) if services else rng.randint(1, min(7, len(pool)))
    numbering = rng.choice(["sap", "tens", "seq"])
    lines = []
    for k, (desc, uom, lo, hi) in enumerate(rng.sample(pool, n)):
        qty = rng.choice(_qty_choices(uom, hi))
        unit = round(rng.uniform(lo, hi) * scale, 0 if c.currency == "INR" else 2)
        no = {"sap": f"{(k + 1) * 10:05d}", "tens": str((k + 1) * 10), "seq": str(k + 1)}[numbering]
        part = "-" if services else V.ident(rng, rng.choice(PART_PATTERNS))
        lines.append(
            {"no": no, "part": part, "desc": desc, "qty": qty, "uom": uom, "unit": unit, "total": round(qty * unit, 2)}
        )
    subtotal = round(sum(x["total"] for x in lines), 2)
    shipping = 0.0
    if not services and inco not in ("exw", "fob") and rng.random() < 0.35:
        shipping = round(rng.uniform(25, 650) * scale, 2)
        v["shipping_cost"] = money(shipping)
    names, rates = TAX[c.code]
    rate = rng.choice(rates)
    split, half, tax = False, 0.0, 0.0
    if not foreign and rng.random() < 0.7:
        base = subtotal + shipping
        if c.code == "IN" and rng.random() < 0.6:
            split = True
            half = round(base * rate / 200, 2)
            tax = round(2 * half, 2)
        else:
            tax = round(base * rate / 100, 2)
        v["tax_amount"] = money(tax)
    v["subtotal"] = money(subtotal)
    v["total_amount"] = money(subtotal + shipping + tax)

    tax_label, tax_pattern = TAX_ID[c.code]
    requisition = V.ident(rng, rng.choice(["REQ-999999", "PR-99999", "001009999"])) if rng.random() < 0.5 else None
    ctx = {
        "country": c,
        "supplier_country": sc,
        "fmt": fmt,
        "plain": plain,
        "services": services,
        "lines": lines,
        "hq": hq,
        "bill": hq if rng.random() < 0.6 else V.address(rng, c),
        "block": block,
        "buyer_phone": V.phone(rng, c),
        "buyer_tax": (tax_label, V.ident(rng, tax_pattern)) if rng.random() < 0.5 else None,
        "supplier_contact": person() if rng.random() < 0.6 else None,
        "supplier_phone": V.phone(rng, sc) if rng.random() < 0.4 else None,
        "supplier_email": f"{rng.choice(['sales', 'orders', 'info'])}@{_domain(supplier)}.com",
        "receiving": person() if not services and rng.random() < 0.35 else None,
        "requisition": requisition,
        "requisitioner": person() if requisition and rng.random() < 0.6 else None,
        "gl": V.ident(rng, rng.choice(["999999", "6400999", "5999-99"])) if rng.random() < 0.35 else None,
        "project": V.ident(rng, f"PRJ-{y}-99") if rng.random() < 0.25 else None,
        "customer_no": V.ident(rng, rng.choice(["C-99999", "CUST-9999", "K-99999"])) if rng.random() < 0.3 else None,
        "revision": rng.choice([0, 0, 1, 2]) if rng.random() < 0.3 else None,
        "quote_date": quote_date,
        "approval_date": approval_date,
        "contact_title": rng.choice(CONTACT_TITLES),
        "approver_title": rng.choice(APPROVER_TITLES),
        "ap_email": (
            f"{rng.choice(['ap', 'invoices', 'accounts.payable'])}@{_domain(buyer)}.{rng.choice(['com', 'co', 'net'])}"
        )
        if rng.random() < 0.5
        else None,
        "tax_name": rng.choice(names),
        "tax_rate": rate,
        "gst_split": split,
        "gst_half": half,
        "sent": po_day + dt.timedelta(days=rng.randint(1, 3)),
        "sent_time": f"{rng.randint(7, 18):02d}:{rng.randint(0, 59):02d}",
        "printed": V.fmt_date(po_day + dt.timedelta(days=rng.randint(1, 4)), "iso"),
        "erp_user": V.ident(rng, "AAAAAA99"),
    }
    return Record(v, ctx)


# ---------- shared pieces ----------


def _present(r: Record, spec: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """(label, marked value) for the fields of `spec` that this record states."""
    return [(label, r.m(key)) for key, label in spec if r.has(key)]


def _known(pairs: list[tuple[str, str | None]]) -> list[tuple[str, str]]:
    """Context pairs (decoys, people who are not fields) that this record has."""
    return [(label, val) for label, val in pairs if val]


def _rows(r: Record) -> list[list[str]]:
    fmt = r.context["fmt"]
    return [
        [x["no"], x["part"], x["desc"], str(x["qty"]), x["uom"], fmt(x["unit"]), fmt(x["total"])]
        for x in r.context["lines"]
    ]


def _tax_pairs(r: Record, rng: random.Random, at: str = "") -> list[tuple[str, str]]:
    """The tax line, or India's CGST and SGST halves followed by their stated total."""
    if not r.has("tax_amount"):
        return []
    rate = r.context["tax_rate"]
    if r.context["gst_split"]:
        half = r.context["fmt"](r.context["gst_half"])
        return [
            (f"CGST {at}{rate / 2:g}%", half),
            (f"SGST {at}{rate / 2:g}%", half),
            (pick(rng, "Total GST", "GST total", "Total tax"), r.m("tax_amount")),
        ]
    return [(f"{r.context['tax_name']} {at}{rate:g}%", r.m("tax_amount"))]


def _totals(r: Record, rng: random.Random, sub: str, freight: str, total: str, at: str = "") -> list[tuple[str, str]]:
    out = [(sub, r.m("subtotal"))] + _present(r, [("shipping_cost", freight)])
    return out + _tax_pairs(r, rng, at) + [(total, r.m("total_amount"))]


def _quote(r: Record, word: str) -> str:
    """The supplier's quotation number, followed by its date when the order gives one."""
    q = r.m("quote_reference")
    return f"{q} {word} {r.context['quote_date']}" if r.context["quote_date"] else q


def _revision(r: Record) -> str | None:
    rev = r.context["revision"]
    return None if rev is None else str(rev)


# ---------- train skins ----------

_FORM_TERMS = [
    "Quote the PO number on every invoice, delivery note and parcel label.",
    "This order is placed under our general terms and conditions of purchase, which prevail over any supplier terms.",
    "Goods that do not match the specification will be returned at the supplier's cost.",
    "Partial deliveries and substitutions need the buyer's written consent.",
    "Please confirm acceptance of this order within two working days.",
    "Invoices without a valid PO number will be returned unpaid.",
]


def po_form(r: Record, rng: random.Random) -> str:
    """A formal purchase order form: letterhead, header fields, party blocks, a line-item table and totals."""
    ctx, us = r.context, r.context["country"].code == "US"
    out = [r.m("buyer_company"), *ctx["hq"]]
    tel = f"{pick(rng, 'Tel', 'Phone', 'T')}: {ctx['buyer_phone']}"
    if ctx["buyer_tax"]:
        tel += "  |  {}: {}".format(*ctx["buyer_tax"])
    out += [tel, "", pick(rng, "PURCHASE ORDER", "Purchase Order", "PURCHASE ORDER - ORIGINAL"), ""]
    cc = "Cost Center" if us else "Cost Centre"
    meta = [
        (pick(rng, "PO Number", "PO No.", "Purchase Order No."), r.m("po_number")),
        (pick(rng, "PO Date", "Order Date", "Date of Order"), r.m("po_date")),
    ]
    meta += _known(
        [
            ("Revision", _revision(r)),
            (pick(rng, "Requisition No.", "Req. No."), ctx["requisition"]),
            ("Requested by", ctx["requisitioner"]),
        ]
    )
    if r.has("quote_reference"):
        meta.append(
            (pick(rng, "Your Quotation", "Quote Ref.", "Supplier Quote No."), _quote(r, pick(rng, "dated", "of")))
        )
    meta += _present(r, [("vendor_number", pick(rng, "Vendor No.", "Supplier No.", "Vendor ID"))])
    meta += _known([(pick(rng, "Our Customer No. with you", "Our Account No. at Supplier"), ctx["customer_no"])])
    if r.has("buyer_contact"):
        meta.append((pick(rng, "Buyer", "Purchasing Contact"), f"{r.m('buyer_contact')}, {ctx['contact_title']}"))
    meta += _present(
        r,
        [
            ("buyer_email", pick(rng, "Buyer Email", "Buyer E-mail")),
            ("payment_terms", pick(rng, "Payment Terms", "Terms of Payment")),
            ("incoterm", pick(rng, "Incoterms", "Delivery Terms")),
            ("shipping_method", pick(rng, "Ship Via", "Shipping Method")),
            (
                "requested_delivery_date",
                pick(rng, "Required Delivery Date", "Delivery Date Requested", "Need-By Date"),
            ),
            ("cost_center", pick(rng, cc, f"Charge to {cc}")),
        ],
    )
    meta += _known([("GL Account", ctx["gl"]), ("Project", ctx["project"])])
    out += kv_lines(rng, meta) + [""]
    out += [pick(rng, "Vendor:", "Supplier:", "To (Supplier):"), r.m("supplier_name")]
    out += [f"Attn: {ctx['supplier_contact']}"] if ctx["supplier_contact"] else []
    out += [r.m("supplier_address")] if r.has("supplier_address") else []
    out += [f"Tel: {ctx['supplier_phone']}"] if ctx["supplier_phone"] else []
    if r.has("ship_to_address"):
        out += ["", pick(rng, "Ship To:", "Deliver To:", "Delivery Address:")]
        out += [f"Attn: {ctx['receiving']}, Goods Receiving"] if ctx["receiving"] else []
        out += [r.m("ship_to_address")]
    out += ["", pick(rng, "Bill To:", "Invoice To:"), "Accounts Payable", *ctx["bill"]]
    out += [ctx["ap_email"]] if ctx["ap_email"] else []
    out += [""] + ([f"All prices in {ctx['country'].currency}."] if ctx["plain"] else [])
    out += table(
        rng,
        ["Line", "Item No.", "Description", "Qty", "UoM", "Unit Price", "Amount"],
        _rows(r),
        style=rng.choice(["pipe", "spaces"]),
    )
    out += [""] + kv_lines(
        rng,
        _totals(
            r,
            rng,
            pick(rng, "Subtotal", "Goods Total"),
            pick(rng, "Freight", "Shipping"),
            pick(rng, "Total", "PO Total", "Order Total"),
            pick(rng, "", "@ "),
        ),
        style=rng.choice(["aligned", "colon"]),
    )
    out += ["", "Terms:"] + [f"{i + 1}. {t}" for i, t in enumerate(rng.sample(_FORM_TERMS, rng.randint(2, 4)))]
    if r.has("approver_name"):
        sign = f"{pick(rng, 'Approved by', 'Authorized by' if us else 'Authorised by')}: {r.m('approver_name')}"
        sign += f", {ctx['approver_title']}"
        out += ["", sign + (f" on {ctx['approval_date']}" if ctx["approval_date"] else "")]
    else:
        out += ["", f"{'Authorized' if us else 'Authorised'} signature: ______________________"]
    return "\n".join(out)


_PORTALS = ["ProcureDesk", "BuyStream", "OrderBridge", "SupplyLoop"]
_MAIL_FOOTERS = [
    "This message was generated automatically by the {p} purchasing portal; replies to this address are not read.",
    "To acknowledge, reject or propose changes to this order, sign in to the {p} supplier portal.",
    "You receive this email because your company is registered as a supplier in {p}.",
]


def portal_email(r: Record, rng: random.Random) -> str:
    """An e-procurement notification that sends the order to the supplier as prose and a short item list."""
    ctx = r.context
    p = rng.choice(_PORTALS)
    d = ctx["sent"]
    sent = f"{V.WEEKDAYS[d.weekday()][:3]}, {d.day:02d} {V.MONTHS[d.month - 1][:3]} {d.year} {ctx['sent_time']}"
    out = [
        f"From: {p} Notifications <no-reply@{p.lower()}-mail.net>",
        f"To: {ctx['supplier_email']}",
        f"Date: {sent}",
        f"Subject: {pick(rng, 'New purchase order', 'Purchase order', 'PO')} {r.m('po_number')}"
        f" from {r.m('buyer_company')}",
        "",
    ]
    out += [f"{pick(rng, 'Dear', 'Hello')} {ctx['supplier_contact'] or pick(rng, 'Supplier', 'Sales Team')},", ""]
    body = [
        f"{r.m('buyer_company')} has issued purchase order {r.m('po_number')} to {r.m('supplier_name')}, "
        f"with an order date of {r.m('po_date')}."
    ]
    if ctx["revision"]:
        body.append(f"This is revision {ctx['revision']} and replaces all earlier versions of the order.")
    if r.has("quote_reference"):
        body.append(f"It is based on your quotation {_quote(r, 'of')}.")
    if r.has("vendor_number"):
        body.append(f"Your vendor number in our system is {r.m('vendor_number')}.")
    if ctx["customer_no"]:
        body.append(f"Our customer number in your records is {ctx['customer_no']}.")
    out += [" ".join(body), ""]
    plan = []
    if r.has("requested_delivery_date"):
        plan.append(f"We need the goods delivered by {r.m('requested_delivery_date')}.")
    if r.has("incoterm"):
        plan.append(f"Delivery terms are {r.m('incoterm')}.")
    if r.has("shipping_method"):
        plan.append(f"Requested shipping method: {r.m('shipping_method')}.")
    if r.has("payment_terms"):
        plan.append(f"Payment terms: {r.m('payment_terms')}.")
    if r.has("cost_center"):
        plan.append(f"The purchase is charged to cost centre {r.m('cost_center')}.")
    if ctx["project"]:
        plan.append(f"Project code: {ctx['project']}.")
    if plan:
        out += [" ".join(plan), ""]
    if r.has("ship_to_address"):
        out += ["Delivery address:", r.m("ship_to_address")]
        out += [f"Goods receiving contact: {ctx['receiving']}"] if ctx["receiving"] else []
        out += [""]
    out += [pick(rng, "Order lines:", "Items ordered:")]
    for i, x in enumerate(_rows(r)):
        part = "" if x[1] == "-" else f" [{x[1]}]"
        out.append(f"{i + 1}. {x[2]}{part}: {x[3]} {x[4]} x {x[5]} = {x[6]}")
    out += [""] + ([f"Amounts are in {ctx['country'].currency}."] if ctx["plain"] else [])
    out += [
        f"{a}: {b}"
        for a, b in _totals(
            r, rng, pick(rng, "Order subtotal", "Lines total"), pick(rng, "Freight charge", "Shipping"), "Order total"
        )
    ]
    out += [""]
    if r.has("buyer_contact"):
        ask = f"Questions about this order go to {r.m('buyer_contact')} ({ctx['contact_title']})"
        out.append(ask + (f" at {r.m('buyer_email')}." if r.has("buyer_email") else "."))
    if ctx["requisitioner"]:
        out.append(f"The items were requested by {ctx['requisitioner']}.")
    if r.has("approver_name"):
        appr = f"The order was approved by {r.m('approver_name')}, {ctx['approver_title']}"
        out.append(appr + (f", on {ctx['approval_date']}." if ctx["approval_date"] else "."))
    if ctx["ap_email"]:
        out.append(f"Send invoices to {ctx['ap_email']} and quote the PO number.")
    sup = [r.m("supplier_name")] + ([r.m("supplier_address")] if r.has("supplier_address") else [])
    out += ["", "Supplier record:", *sup, ""]
    out += [t.format(p=p) for t in rng.sample(_MAIL_FOOTERS, rng.randint(1, 2))]
    return "\n".join(out)


_ERP_NAMES = ["NAVIRO", "SAPHYR", "ORDOS ERP", "KARBON"]


def erp_printout(r: Record, rng: random.Random) -> str:
    """An ERP print preview: system header, upper-case coded labels, a fixed-width item list and value totals."""
    ctx, c = r.context, r.context["country"]
    rev = f"  REV {ctx['revision']}" if ctx["revision"] is not None else ""
    out = [
        f"{rng.choice(_ERP_NAMES)} MM / PURCHASING        PRINTED {ctx['printed']}   USER {ctx['erp_user']}",
        f"PURCHASE ORDER {r.m('po_number')}{rev}        PAGE 1 OF 1",
        "=" * 70,
    ]
    pairs = [("COMPANY", f"{r.m('buyer_company')}  [CODE {rng.randint(1, 9)}000]"), ("DOCUMENT DATE", r.m("po_date"))]
    if r.has("buyer_contact"):
        pairs.append(("BUYER", f"{r.m('buyer_contact')}  (PURCHASING GROUP {V.ident(rng, 'A99')})"))
    pairs += _present(r, [("buyer_email", "BUYER E-MAIL")])
    vend = r.m("supplier_name")
    if r.has("vendor_number"):
        vend = f"{r.m('vendor_number')}  {vend}"
    pairs.append(("VENDOR", vend))
    pairs += _present(r, [("supplier_address", "VENDOR ADDRESS")])
    pairs += _known([("VENDOR CONTACT", ctx["supplier_contact"]), ("OUR CUST NO AT VENDOR", ctx["customer_no"])])
    pairs += _present(r, [("ship_to_address", "SHIP-TO ADDRESS")])
    pairs += _known([("RECEIVING CONTACT", ctx["receiving"]), ("INVOICE ADDRESS", ", ".join(ctx["bill"]))])
    pairs += _present(
        r,
        [
            ("requested_delivery_date", "REQ DELIVERY DATE"),
            ("payment_terms", "PAYMENT TERMS"),
            ("incoterm", "INCOTERMS"),
            ("shipping_method", "SHIPPING CONDITION"),
        ],
    )
    if r.has("quote_reference"):
        pairs.append(("QUOTATION", _quote(r, "OF")))
    pairs += _present(r, [("cost_center", "COST CENTER")])
    pairs += _known(
        [
            ("G/L ACCOUNT", ctx["gl"]),
            ("WBS ELEMENT", ctx["project"]),
            ("PURCHASE REQ NO", ctx["requisition"]),
            ("REQUISITIONER", ctx["requisitioner"]),
            ("CURRENCY", c.currency),
        ]
    )
    out += [f"{label:<24}: {val}" for label, val in pairs] + [""]
    out += table(
        rng,
        ["ITEM", "MATERIAL", "SHORT TEXT", "QTY", "UN", "NET PRICE", "NET VALUE"],
        [[x[0], x[1], upper_unmarked(x[2]), *x[3:]] for x in _rows(r)],
        style="spaces",
    )
    out += ["-" * 70]
    tot = _totals(r, rng, "TOTAL NET VALUE", "FREIGHT", "TOTAL ORDER VALUE", "")
    out += [pad(upper_unmarked(a), 40) + b for a, b in tot]
    if r.has("approver_name"):
        rel = f"RELEASED BY {r.m('approver_name')} ({upper_unmarked(ctx['approver_title'])})"
        out += ["", rel + (f" ON {ctx['approval_date']}" if ctx["approval_date"] else "")]
    else:
        out += ["", "RELEASE STATUS: RELEASED"]
    out += ["*** COMPUTER-GENERATED DOCUMENT - VALID WITHOUT SIGNATURE ***"]
    return "\n".join(out)


# ---------- eval skins (layouts never trained on) ----------

_SCAN_CONDITIONS = [
    "Acceptance: confirming this order or making the first delivery against it constitutes acceptance of our conditions.",
    "Each package must show the order number and our article number on its outer label.",
    "Quantities not delivered within the agreed window may be cancelled without charge.",
    "A certificate of conformity must travel with every consignment.",
    "Price changes are binding only once our purchasing department has confirmed them in writing.",
]


def two_column_scan(r: Record, rng: random.Random) -> str:
    """Text pulled from a two-column PDF order: the letterhead and the order data interleave line by line."""
    ctx, c = r.context, r.context["country"]
    left = [r.m("buyer_company"), *ctx["hq"], f"Phone {ctx['buyer_phone']}"]
    left += ["{} {}".format(*ctx["buyer_tax"])] if ctx["buyer_tax"] else []
    right = [pick(rng, "PURCHASE ORDER", "ORDER"), f"Order number {r.m('po_number')}", f"Order date {r.m('po_date')}"]
    right += [f"{a} {b}" for a, b in _known([("Revision no.", _revision(r)), ("Requisition", ctx["requisition"])])]
    right += [
        f"{a} {b}"
        for a, b in _present(
            r,
            [
                ("buyer_contact", "Contact person"),
                ("buyer_email", "Contact e-mail"),
                ("vendor_number", "Supplier no. (our ref.)"),
            ],
        )
    ]
    right += [f"Our customer no. at your company {ctx['customer_no']}"] if ctx["customer_no"] else []
    right += [f"Your quotation {_quote(r, 'of')}"] if r.has("quote_reference") else []
    out = two_columns(left, right, gap=rng.randint(6, 14)) + [""]
    vend = ["SUPPLIER", r.m("supplier_name")] + ([r.m("supplier_address")] if r.has("supplier_address") else [])
    vend += [f"Attn. {ctx['supplier_contact']}"] if ctx["supplier_contact"] else []
    ship = []
    if r.has("ship_to_address"):
        ship = ["DELIVERY ADDRESS", r.m("ship_to_address")]
        ship += [f"Receiving: {ctx['receiving']}"] if ctx["receiving"] else []
    if ship and not ctx["block"]:
        out += two_columns(vend, ship, gap=rng.randint(4, 10))
    else:
        out += vend + ([""] + ship if ship else [])
    lt = [
        f"{a}: {b}" for a, b in _present(r, [("payment_terms", "Terms of payment"), ("incoterm", "Terms of delivery")])
    ]
    rt = [
        f"{a}: {b}"
        for a, b in _present(
            r,
            [
                ("shipping_method", "Mode of dispatch"),
                ("requested_delivery_date", "Delivery date required"),
                ("cost_center", "Cost centre"),
            ],
        )
    ]
    rt += [f"{a}: {b}" for a, b in _known([("G/L", ctx["gl"]), ("Project", ctx["project"])])]
    if lt or rt:
        out += [""] + two_columns(lt, rt, gap=rng.randint(5, 12))
    out += [""] + ([f"Currency: {c.currency}"] if ctx["plain"] else [])
    out += table(rng, ["Pos.", "Article", "Description", "Quantity", "Unit", "Price", "Net"], _rows(r), style="ragged")
    tot = _totals(
        r,
        rng,
        pick(rng, "Net value", "Goods value"),
        pick(rng, "Carriage", "Freight costs"),
        pick(rng, "Total order value", "Total amount"),
        "at ",
    )
    indent = " " * rng.randint(24, 40)
    out += [""] + [f"{indent}{upper_unmarked(a)} {b}" for a, b in tot] + [""]
    if r.has("approver_name"):
        sig = f"Authorised signatory: {r.m('approver_name')}, {ctx['approver_title']}"
        out.append(sig + (f", {ctx['approval_date']}" if ctx["approval_date"] else ""))
    out.append(f"Invoice address: {', '.join(ctx['bill'])}")
    out += [f"Invoices by e-mail only to {ctx['ap_email']}"] if ctx["ap_email"] else []
    out += ["", " ".join(rng.sample(_SCAN_CONDITIONS, rng.randint(2, 4)))]
    return "\n".join(out)


def edi_export(r: Record, rng: random.Random) -> str:
    """A terse EDI-style ORDERS export: one qualified segment per line, fields between pipes."""
    ctx, c = r.context, r.context["country"]

    def adr(tag: str, key: str) -> list[str]:
        if ctx["block"]:
            return [f"ADR|{tag}|BEGIN", r.m(key), f"ADR|{tag}|END"]
        return [f"ADR|{tag}|{r.m(key)}"]

    s = [
        f"UNB|SENDER={V.ident(rng, 'AAA99999')}|RECEIVER={V.ident(rng, 'AAA99999')}|CREATED={ctx['printed']}",
        f"UNH|{rng.randint(1, 9999):04d}|ORDERS:D:96A",
        f"BGM|ORDER_NO|{r.m('po_number')}|{'CHANGE' if ctx['revision'] else 'ORIGINAL'}",
        f"DTM|ORDER_DATE|{r.m('po_date')}",
    ]
    s += [f"DTM|DELIVERY_REQUESTED|{r.m('requested_delivery_date')}"] if r.has("requested_delivery_date") else []
    if r.has("quote_reference"):
        q = f"RFF|SUPPLIER_QUOTE|{r.m('quote_reference')}"
        s.append(q + (f"|QUOTE_DATE={ctx['quote_date']}" if ctx["quote_date"] else ""))
    s += [f"RFF|COST_CENTRE|{r.m('cost_center')}"] if r.has("cost_center") else []
    s += [
        f"RFF|{a}|{b}"
        for a, b in _known(
            [
                ("REQUISITION", ctx["requisition"]),
                ("GL_ACCOUNT", ctx["gl"]),
                ("PROJECT", ctx["project"]),
                ("BUYER_ACCOUNT_AT_SUPPLIER", ctx["customer_no"]),
            ]
        )
    ]
    s.append(f"NAD|BUYER|{r.m('buyer_company')}|{', '.join(ctx['hq'])}")
    if r.has("buyer_contact"):
        cta = f"CTA|PURCHASING_CONTACT|{r.m('buyer_contact')}"
        s.append(cta + (f"|EMAIL={r.m('buyer_email')}" if r.has("buyer_email") else ""))
    s += [f"CTA|REQUISITIONER|{ctx['requisitioner']}"] if ctx["requisitioner"] else []
    sup = f"NAD|SUPPLIER|{r.m('supplier_name')}"
    s.append(sup + (f"|VENDOR_NO={r.m('vendor_number')}" if r.has("vendor_number") else ""))
    s += adr("SUPPLIER", "supplier_address") if r.has("supplier_address") else []
    if r.has("ship_to_address"):
        s.append("NAD|DELIVERY_POINT" + (f"|ATTN={ctx['receiving']}" if ctx["receiving"] else ""))
        s += adr("DELIVERY_POINT", "ship_to_address")
    s.append(f"NAD|INVOICEE|ACCOUNTS PAYABLE|{', '.join(ctx['bill'])}")
    s += [f"COM|INVOICEE_EMAIL|{ctx['ap_email']}"] if ctx["ap_email"] else []
    s += [
        f"{seg}|{r.m(key)}"
        for key, seg in [
            ("payment_terms", "PAT|PAYMENT_TERMS"),
            ("incoterm", "TOD|INCOTERMS"),
            ("shipping_method", "TDT|TRANSPORT_MODE"),
        ]
        if r.has(key)
    ]
    s.append(f"CUX|CURRENCY|{c.currency}")
    s += [f"LIN|{x[0]}|{x[1]}|{x[2]}|QTY={x[3]} {x[4]}|PRICE={x[5]}|LINE_AMOUNT={x[6]}" for x in _rows(r)]
    s.append(f"MOA|LINES_TOTAL|{r.m('subtotal')}")
    s += [f"MOA|FREIGHT_CHARGE|{r.m('shipping_cost')}"] if r.has("shipping_cost") else []
    if r.has("tax_amount"):
        rate = ctx["tax_rate"]
        if ctx["gst_split"]:
            half = ctx["fmt"](ctx["gst_half"])
            s += [f"TAX|CGST|{rate / 2:g}%|{half}", f"TAX|SGST|{rate / 2:g}%|{half}"]
        else:
            s.append(f"TAX|{ctx['tax_name'].upper()}|{rate:g}%")
        s.append(f"MOA|TAX_TOTAL|{r.m('tax_amount')}")
    s.append(f"MOA|ORDER_TOTAL|{r.m('total_amount')}")
    if r.has("approver_name"):
        aut = f"AUT|APPROVED_BY|{r.m('approver_name')}"
        s.append(aut + (f"|APPROVAL_DATE={ctx['approval_date']}" if ctx["approval_date"] else ""))
    s.append(f"UNT|{len(s)}")
    return "\n".join(s)


FAMILY = Family(
    "purchase_order",
    FIELDS,
    sample,
    train_skins=(po_form, portal_email, erp_printout),
    eval_skins=(two_column_scan, edi_export),
)
