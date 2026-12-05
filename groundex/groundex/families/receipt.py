"""Receipts: short till slips from shops, cafes and restaurants, with totals, tender lines and the odd loyalty line."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import pad, pick, table, two_columns, upper_unmarked, vlen

METHODS = ("cash", "card", "mobile_wallet", "gift_card")

FIELDS = (
    FieldSpec(
        "merchant_name",
        "string",
        ("merchant_name", "store_name", "business_name"),
        ("Name of the shop, cafe or restaurant that issued the receipt.", "Who the receipt is from."),
    ),
    FieldSpec(
        "merchant_address",
        "string",
        ("merchant_address", "store_address", "business_address"),
        ("Full postal address of the shop or restaurant (street, town and postcode) as printed on the receipt.",),
    ),
    FieldSpec(
        "merchant_phone",
        "string",
        ("merchant_phone", "store_phone", "business_telephone"),
        ("Telephone number of the shop or restaurant.",),
    ),
    FieldSpec(
        "merchant_tax_id",
        "string",
        ("merchant_tax_id", "vat_number", "gst_registration"),
        (
            "The merchant's VAT, GST or tax registration number, without its label (not a store, terminal or "
            "merchant ID).",
        ),
    ),
    FieldSpec(
        "transaction_date",
        "date",
        ("transaction_date", "purchase_date", "receipt_date"),
        ("Date of the purchase (not a return-by or other later date).",),
    ),
    FieldSpec(
        "transaction_time",
        "string",
        ("transaction_time", "purchase_time", "time_of_sale"),
        ("Time of the purchase exactly as printed, e.g. '14:32' or '2:32 PM'.",),
    ),
    FieldSpec(
        "receipt_number",
        "string",
        ("receipt_number", "receipt_no", "bill_number"),
        (
            "The receipt's, bill's or check's own number as printed (not a store, till, terminal, order, "
            "authorisation or table number).",
        ),
    ),
    FieldSpec(
        "cashier_name",
        "string",
        ("cashier_name", "server_name", "served_by"),
        ("Name of the cashier or server who handled the sale, as printed (often a first name).",),
    ),
    FieldSpec(
        "table_number",
        "integer",
        ("table_number", "table_no", "table"),
        ("Number of the restaurant table the bill is for.",),
    ),
    FieldSpec(
        "guest_count",
        "integer",
        ("guest_count", "number_of_guests", "covers"),
        ("Number of guests (covers) on a restaurant bill.",),
    ),
    FieldSpec(
        "subtotal",
        "number",
        ("subtotal", "sub_total", "items_total"),
        (
            "The printed subtotal: the items before discount, service charge, tip and any tax added on top "
            "(not the net-of-tax amount in a VAT summary).",
        ),
    ),
    FieldSpec(
        "discount_amount",
        "number",
        ("discount_amount", "discount", "savings"),
        ("Discount or coupon savings deducted from the receipt, as a positive number.",),
    ),
    FieldSpec(
        "tax_amount",
        "number",
        ("tax_amount", "total_tax", "tax"),
        (
            "Total tax on the receipt: sales tax added on top, or the VAT/GST included in the prices; when it "
            "is split over several lines or rates, their stated total.",
        ),
    ),
    FieldSpec(
        "tip_amount",
        "number",
        ("tip_amount", "tip", "gratuity"),
        ("Tip added by the customer (not a service charge added by the restaurant).",),
    ),
    FieldSpec(
        "total_amount",
        "number",
        ("total_amount", "grand_total", "receipt_total"),
        ("Final total of the receipt, including tax, any service charge and tip.",),
    ),
    FieldSpec(
        "payment_method",
        "enum",
        ("payment_method", "tender_type", "paid_with"),
        ("How the receipt was paid.",),
        options=METHODS,
    ),
    FieldSpec(
        "card_last_four",
        "string",
        ("card_last_four", "card_last4", "last_four_digits"),
        ("Last four digits of the payment card as printed after the masking, digits only.",),
    ),
    FieldSpec(
        "change_given",
        "number",
        ("change_given", "change_due", "change"),
        ("Change handed back after a cash payment.",),
    ),
    FieldSpec(
        "loyalty_points_earned",
        "integer",
        ("loyalty_points_earned", "points_earned", "reward_points"),
        ("Loyalty points earned on this purchase (not the points balance).",),
    ),
)

# store words and items: name, lowest and highest price in US dollars, reduced tax rate (food, books)
SHOPS = {
    "grocery": (
        ("Market", "Fresh Foods", "Grocers", "Supermarket"),
        [
            ("Whole milk 1L", 1.0, 1.9, True),
            ("Sourdough loaf", 2.5, 5.5, True),
            ("Free-range eggs x12", 3.0, 6.0, True),
            ("Bananas 1kg", 1.0, 2.2, True),
            ("Cheddar 400g", 3.5, 7.0, True),
            ("Coffee beans 500g", 6.0, 14.0, True),
            ("Penne pasta 500g", 0.9, 2.5, True),
            ("Olive oil 750ml", 5.0, 11.0, True),
            ("Greek yoghurt 500g", 1.8, 4.0, True),
            ("Dish soap 500ml", 1.5, 3.5, False),
            ("Paper towels x4", 3.0, 7.0, False),
            ("Laundry liquid 2L", 6.0, 14.0, False),
            ("Kitchen foil 30m", 2.0, 5.0, False),
        ],
    ),
    "pharmacy": (
        ("Pharmacy", "Chemist", "Health & Beauty"),
        [
            ("Ibuprofen 200mg x24", 2.5, 6.0, False),
            ("Toothpaste 75ml", 1.8, 4.5, False),
            ("Plasters x20", 2.0, 5.0, False),
            ("Hand cream 100ml", 3.0, 9.0, False),
            ("Vitamin D3 x60", 5.0, 12.0, False),
            ("Shampoo 250ml", 3.0, 8.0, False),
            ("Sunscreen SPF50 200ml", 8.0, 18.0, False),
            ("Cotton pads x100", 1.5, 3.5, False),
        ],
    ),
    "hardware": (
        ("Hardware", "DIY", "Tools & Garden"),
        [
            ("Wood screws 4x40 x100", 4.0, 9.0, False),
            ("Masking tape 25m", 2.5, 6.0, False),
            ("LED bulb E27 9W", 3.0, 8.0, False),
            ("Paint brush 50mm", 3.0, 9.0, False),
            ("Extension lead 3m", 9.0, 20.0, False),
            ("Cable ties x100", 3.0, 7.0, False),
            ("Sandpaper P120 x5", 2.0, 5.0, False),
            ("Wall plugs x50", 2.0, 4.5, False),
        ],
    ),
    "books": (
        ("Books", "Bookshop", "Books & Stationery"),
        [
            ("Paperback novel", 8.0, 16.0, True),
            ("Hardback cookbook", 18.0, 35.0, True),
            ("Notebook A5 ruled", 3.0, 9.0, False),
            ("Ballpoint pens x10", 3.0, 7.0, False),
            ("Greeting card", 2.5, 5.0, False),
            ("Gift wrap roll", 2.0, 5.0, False),
        ],
    ),
    "cafe": (
        ("Coffee", "Coffee House", "Espresso Bar", "Bakery"),
        [
            ("Flat white", 3.2, 4.8, False),
            ("Cappuccino", 3.0, 4.6, False),
            ("Croissant", 2.2, 3.8, False),
            ("Banana bread slice", 2.8, 4.2, False),
            ("Iced latte", 3.8, 5.5, False),
            ("Bagel, cream cheese", 3.5, 6.0, False),
            ("Hot chocolate", 3.0, 4.5, False),
            ("Orange juice 330ml", 2.5, 4.0, False),
        ],
    ),
}
DISHES = [
    ("Garlic bread", 4.0, 7.0),
    ("Caesar salad", 9.0, 15.0),
    ("Margherita pizza", 11.0, 17.0),
    ("Grilled salmon", 18.0, 28.0),
    ("Ribeye steak", 24.0, 38.0),
    ("Chicken curry", 12.0, 19.0),
    ("Mushroom risotto", 13.0, 20.0),
    ("Fish and chips", 13.0, 19.0),
    ("House red, glass", 6.0, 11.0),
    ("Draught beer, pint", 5.0, 8.0),
    ("Sparkling water 750ml", 3.0, 6.0),
    ("Espresso", 2.0, 3.5),
    ("Tiramisu", 6.0, 9.0),
    ("Lemonade", 3.0, 5.0),
    ("Veggie burger", 12.0, 17.0),
    ("Soup of the day", 6.0, 9.0),
]
RESTAURANT_NAMES = [
    "The {a} Grill",
    "{a} Kitchen",
    "{a} Bistro",
    "{a} Tandoor",
    "Trattoria {a}",
    "The {a} Arms",
    "{a} Noodle Bar",
    "Café {a}",
]
SCALE = {"USD": 1.0, "GBP": 0.8, "EUR": 0.92, "INR": 60.0, "CAD": 1.35, "AUD": 1.5, "SGD": 1.35}
DATE_STYLES = {
    "US": ("slash_us", "slash_us", "short_us", "iso"),
    "CA": ("iso", "short_us", "slash_us"),
    "UK": ("slash_eu", "slash_eu", "dash_mon", "iso"),
    "DE": ("dotted", "dotted", "iso"),
    "FR": ("slash_eu", "slash_eu", "iso"),
    "NL": ("dash_mon", "iso", "long_eu"),
    "IN": ("slash_eu", "dash_mon"),
    "AU": ("slash_eu", "iso"),
    "SG": ("slash_eu", "dash_mon"),
}
# prices include tax: tax name, standard rate, reduced rate (None: one rate), restaurant rate
INCLUDED = {
    "UK": ("VAT", 20.0, 0.0, 20.0),
    "DE": ("MwSt", 19.0, 7.0, 19.0),
    "FR": ("TVA", 20.0, 5.5, 10.0),
    "NL": ("BTW", 21.0, 9.0, 9.0),
    "AU": ("GST", 10.0, 0.0, 10.0),
    "SG": ("GST", 9.0, None, 9.0),
    "IN": ("GST", 18.0, None, 5.0),
}
TAX_ID = {
    "UK": ("VAT No.", "GB 999 9999 99"),
    "DE": ("USt-IdNr", "DE999999999"),
    "FR": ("N° TVA", "FR99999999999"),
    "NL": ("BTW-nr", "NL999999999B01"),
    "IN": ("GSTIN", "99AAAAA9999A1Z9"),
    "CA": ("GST/HST #", "999999999 RT0001"),
    "AU": ("ABN", "99 999 999 999"),
    "SG": ("GST Reg No", "M9-9999999-9"),
}
CARDS = ["VISA", "Visa Debit", "MASTERCARD", "Mastercard", "AMEX", "Debit card", "Credit card"]
LOCAL_CARDS = {"AU": "EFTPOS", "CA": "Interac debit", "IN": "RuPay Debit", "DE": "girocard", "FR": "Carte bancaire"}
WALLETS = {"IN": ("Paytm Wallet", "Google Pay"), "SG": ("GrabPay", "Apple Pay")}
RECEIPT_PATTERNS = ["9999", "99999", "999999", "9999-99999", "R-999999", "A99999"]


def _tender(rng: random.Random, total: float, inr: bool, taken: set[float]) -> float:
    """Cash handed over: a round amount strictly above the total that repeats no other amount on the receipt."""
    opts: list[int] = []
    for step in (10, 50, 100, 500, 2000, 5000) if inr else (1, 5, 10, 20, 50, 100, 200, 500):
        t = (int(total // step) + 1) * step
        if t not in opts and t not in taken:
            opts.append(t)
    return float(rng.choice(opts[:3]))


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    restaurant = rng.random() < 0.4
    kind = "restaurant" if restaurant else rng.choice(list(SHOPS))
    plain = rng.random() < 0.7
    money_style = rng.choice(c.money_styles)
    inr = c.currency == "INR"

    def fmt(x: float) -> str:
        return V.money_text(x, c, money_style, plain=plain)

    def money(x: float) -> Value:
        return Value(round(x, 2), fmt(x))

    v: dict[str, Value] = {}
    a = rng.choice(V.COMPANY_A)
    name = rng.choice(RESTAURANT_NAMES).format(a=a) if restaurant else f"{a} {rng.choice(SHOPS[kind][0])}"
    v["merchant_name"] = Value(name, name)
    addr = V.address(rng, c)
    block = rng.random() < 0.5
    if rng.random() < 0.85:
        v["merchant_address"] = Value(", ".join(addr), ("\n" if block else ", ").join(addr))
    if rng.random() < 0.6:
        tel = V.phone(rng, c)
        v["merchant_phone"] = Value(tel, tel)
    day = V.date_between(rng, dt.date(2023, 1, 2), dt.date(2026, 11, 28))
    date_style = rng.choice(DATE_STYLES[c.code])
    v["transaction_date"] = Value(day.isoformat(), V.fmt_date(day, date_style))
    hour, minute = (rng.randint(11, 22) if restaurant else rng.randint(7, 21)), rng.randint(0, 59)
    if rng.random() < 0.85:
        if (c.code in ("US", "CA") and rng.random() < 0.7) or rng.random() < 0.08:
            h12 = (hour - 1) % 12 + 1
            t = f"{h12:02d}:{minute:02d}" if rng.random() < 0.3 else f"{h12}:{minute:02d}"
            t += rng.choice([" PM", " PM", "PM", " pm"]) if hour >= 12 else rng.choice([" AM", " AM", "AM", " am"])
        else:
            t = f"{hour:02d}:{minute:02d}" + (f":{rng.randint(0, 59):02d}" if rng.random() < 0.3 else "")
        v["transaction_time"] = Value(t, t)
    if rng.random() < 0.85:
        no = V.ident(rng, rng.choice(RECEIPT_PATTERNS))
        v["receipt_number"] = Value(no, no)
    if rng.random() < 0.65:
        first, last = V.person_name(rng).split(" ", 1)
        shown = rng.choice([first, first, f"{first} {last[0]}", f"{first} {last}"])
        v["cashier_name"] = Value(shown, shown)
    guests = rng.choice([1, 2, 2, 2, 3, 4, 4, 5, 6]) if restaurant else 1
    if restaurant:
        if rng.random() < 0.75:
            tn = rng.randint(1, 48)
            v["table_number"] = Value(tn, str(tn))
        if rng.random() < 0.6:
            v["guest_count"] = Value(guests, str(guests))

    scale = SCALE[c.currency]
    lines = []
    pool = [(d, lo, hi, False) for d, lo, hi in DISHES] if restaurant else SHOPS[kind][1]
    for desc, lo, hi, reduced in rng.sample(pool, rng.randint(2, min(6, len(pool)))):
        qty = rng.randint(1, max(1, guests)) if restaurant else rng.choice([1, 1, 1, 2, 2, 3])
        unit = float(round(rng.uniform(lo, hi) * scale)) if inr else round(rng.uniform(lo, hi) * scale, 2)
        lines.append({"desc": desc, "qty": qty, "unit": unit, "total": round(qty * unit, 2), "reduced": reduced})
    subtotal = round(sum(x["total"] for x in lines), 2)
    discount, disc_item = 0.0, None
    if not restaurant and rng.random() < 0.25:
        disc_item = rng.choice(lines)
        discount = round(disc_item["total"] * rng.choice([0.1, 0.15, 0.2, 0.25, 0.3]), 2)
        while discount in {y for x in lines for y in (x["unit"], x["total"])}:
            discount = round(discount + 0.01, 2)
    service, svc_rate = 0.0, None
    if restaurant:
        svc_rate = {"SG": 10.0, "IN": rng.choice([None, 5.0, 10.0]), "UK": rng.choice([None, None, 12.5])}.get(c.code)
        if svc_rate:
            service = round(subtotal * svc_rate / 100, 2)

    # tax: added on top (US, CA, restaurants in SG and IN) or included in the prices, then summarised
    groups: list[list] = []  # [code, rate, net, tax] for a VAT summary
    half = None
    if c.code in ("US", "CA") or (restaurant and c.code in ("SG", "IN")):
        mode = "added"
        us_rate = rng.choice([6.25, 7.0, 7.25, 8.25, 8.875, 9.5])
        tax_name, rate = {
            "US": (rng.choice(["Sales Tax", "Tax", "TAX"]), us_rate),
            "CA": rng.choice([("HST", 13.0), ("HST", 15.0), ("GST", 5.0)]),
            "SG": ("GST", 9.0),
            "IN": ("GST", 5.0),
        }[c.code]
        taxable = subtotal - discount + service
        if c.code == "IN":
            half = round(taxable * rate / 200, 2)
            tax = round(2 * half, 2)
        else:
            tax = round(taxable * rate / 100, 2)
    else:
        mode = "included"
        tax_name, std, red, rest_rate = INCLUDED[c.code]
        rate = rest_rate if restaurant else (rng.choice([18.0, 12.0, 5.0]) if c.code == "IN" else std)
        two = red is not None and kind in ("grocery", "books") and len({x["reduced"] for x in lines}) == 2
        for code, grp_rate, reduced in [("A", rate, False), ("B", red, True)] if two else [("A", rate, None)]:
            gross = sum(x["total"] for x in lines if reduced is None or x["reduced"] == reduced)
            if disc_item is not None and (reduced is None or disc_item["reduced"] == reduced):
                gross -= discount
            g_tax = round(gross * grp_rate / (100 + grp_rate), 2)
            groups.append([code, grp_rate, round(gross - g_tax, 2), g_tax])
        if c.code == "IN":
            half = round((subtotal - discount) * rate / (2 * (100 + rate)), 2)
            groups[0][3] = round(2 * half, 2)
        tax = round(sum(g[3] for g in groups), 2)
    v["subtotal"] = money(subtotal)
    if discount:
        v["discount_amount"] = money(discount)
    stated_tax = mode == "added" or rng.random() < 0.85
    if stated_tax:
        v["tax_amount"] = money(tax)
        if c.code in TAX_ID and rng.random() < 0.7:
            tid = V.ident(rng, TAX_ID[c.code][1])
            v["merchant_tax_id"] = Value(tid, tid)

    method = None
    if not restaurant or rng.random() < 0.88:
        method = rng.choices(METHODS, weights=[25, 50, 15, 3 if restaurant else 10])[0]
        surface = {
            "cash": pick(rng, "Cash", "CASH"),
            "card": rng.choice(CARDS + [LOCAL_CARDS[c.code]] * 2 if c.code in LOCAL_CARDS else CARDS),
            "mobile_wallet": rng.choice(WALLETS.get(c.code, ("Apple Pay", "Google Pay", "Samsung Pay"))),
            "gift_card": pick(rng, "Gift card", "GIFT CARD", "Store gift card"),
        }[method]
        v["payment_method"] = Value(method, surface)
    tip = 0.0
    # one condition: the draw happens only for a restaurant card payment without a service charge, as before
    if (
        restaurant
        and method in ("card", "mobile_wallet")
        and not svc_rate
        and rng.random() < (0.7 if c.code in ("US", "CA") else 0.25)
    ):
        if c.code in ("US", "CA"):
            tip = round((subtotal + tax) * rng.choice([0.15, 0.18, 0.2, 0.22]), rng.choice([0, 2]))
        else:
            tip = float(rng.choice([1, 2, 3, 5, 10]) * (50 if inr else 1))
        v["tip_amount"] = money(tip)
    total = round(subtotal - discount + service + (tax if mode == "added" else 0.0) + tip, 2)
    round_off = 0.0
    if inr:
        round_off = round(round(total) - total, 2)
        total = float(round(total))
    v["total_amount"] = money(total)
    tendered = gift_left = None
    if method == "cash":
        tendered = _tender(rng, total, inr, {x.value for x in v.values() if isinstance(x.value, float)})
        v["change_given"] = money(tendered - total)
    if method == "card" and rng.random() < 0.8:
        d4 = V.ident(rng, "9999")
        v["card_last_four"] = Value(d4, d4)
    taken = {
        round(x.value, 2)
        for k, x in v.items()
        if k in ("subtotal", "discount_amount", "tax_amount", "tip_amount", "total_amount", "change_given")
    }
    if method == "gift_card":
        gift_left = round(rng.uniform(1, 60) * scale, 2)
        while gift_left in taken:
            gift_left = round(gift_left + 1.0, 2)
    tip_hint = None
    if restaurant and c.code in ("US", "CA") and not v.get("tip_amount") and rng.random() < 0.6:
        tip_hint = [(p, round(subtotal * p / 100, 2)) for p in (18, 20, 22)]
        if any(x in taken for _, x in tip_hint):
            tip_hint = None
    points = None
    if not restaurant and rng.random() < 0.3:
        earned = max(1, int(total / scale) * rng.choice([1, 1, 2, 10]))
        v["loyalty_points_earned"] = Value(earned, str(earned))
        points = (earned + rng.randint(40, 4000), V.ident(rng, "9999 9999 99"))

    ctx = {
        "country": c,
        "brand": a.lower(),
        "fmt": fmt,
        "plain": plain,
        "restaurant": restaurant,
        "kind": kind,
        "lines": lines,
        "block": block,
        "disc_label": rng.choice(["Member savings", "Coupon", "Promo discount", "Multi-buy saving"]),
        "service": service,
        "svc_rate": svc_rate,
        "mode": mode,
        "tax_name": tax_name,
        "tax_rate": rate,
        "groups": groups if len(groups) > 1 else [],
        "half": half,
        "round_off": round_off,
        "tax_label": TAX_ID.get(c.code, ("Tax ID", ""))[0],
        "tendered": tendered,
        "gift_left": gift_left,
        "tip_hint": tip_hint,
        "points": points,
        "store_no": V.ident(rng, "9999") if not restaurant and rng.random() < 0.6 else None,
        "till": rng.choice(["Till", "Reg", "POS"]) + f" {rng.randint(1, 12):02d}" if rng.random() < 0.6 else None,
        "order_no": str(rng.randint(10, 199)) if kind == "cafe" and rng.random() < 0.6 else None,
        "tid": V.ident(rng, "99999999") if method in ("card", "mobile_wallet") and rng.random() < 0.6 else None,
        "auth": V.ident(rng, "999999") if method in ("card", "mobile_wallet") and rng.random() < 0.6 else None,
        "mask": rng.choice(["************", "**** **** **** ", "XXXXXXXXXXXX", "xxxx xxxx xxxx "]),
        "return_by": V.fmt_date(day + dt.timedelta(days=rng.choice([14, 28, 30])), date_style)
        if kind in ("grocery", "pharmacy", "hardware", "books") and rng.random() < 0.35
        else None,
    }
    return Record(v, ctx)


# ---------- shared pieces ----------


def _lr(left: str, right: str, width: int) -> str:
    """A till line: text on the left, the amount flush right."""
    return pad(left, max(vlen(left) + 2, width - vlen(right))) + right


def _items(r: Record) -> list[tuple[str, str, str, str]]:
    """Quantity, description, unit price and line amount (with its VAT code when a VAT summary follows)."""
    fmt, coded = r.context["fmt"], bool(r.context["groups"]) and r.has("tax_amount")
    return [
        (
            str(x["qty"]),
            x["desc"],
            fmt(x["unit"]),
            fmt(x["total"]) + ((" B" if x["reduced"] else " A") if coded else ""),
        )
        for x in r.context["lines"]
    ]


def _groups(r: Record) -> list[tuple[str, str, str, str]]:
    """VAT summary rows (code, rate, net, tax); a row whose tax is the whole tax states the field."""
    if not r.has("tax_amount"):
        return []
    fmt, whole = r.context["fmt"], r.values["tax_amount"].value
    return [
        (code, f"{rate:g}%", fmt(net), r.m("tax_amount") if tax == whole else fmt(tax))
        for code, rate, net, tax in r.context["groups"]
    ]


def _tax_lines(r: Record, rng: random.Random, incl: str) -> list[tuple[str, str]]:
    """Tax lines when there is no VAT summary: one line, or India's CGST and SGST halves and their total."""
    ctx = r.context
    if not r.has("tax_amount") or ctx["groups"]:
        return []
    name, rate = ctx["tax_name"], ctx["tax_rate"]
    pre = f"{incl} " if ctx["mode"] == "included" else ""
    if ctx["half"] is not None:
        h = ctx["fmt"](ctx["half"])
        return [
            (f"{pre}CGST {rate / 2:g}%", h),
            (f"{pre}SGST {rate / 2:g}%", h),
            (pick(rng, "Total GST", "GST total"), r.m("tax_amount")),
        ]
    return [(f"{pre}{name} {rate:g}%" if pre or rng.random() < 0.6 else name, r.m("tax_amount"))]


def _totals(
    r: Record, rng: random.Random, sub: str, total: str, tip: str = "Tip", service: str = "Service charge"
) -> list[tuple[str, str]]:
    """Subtotal down to the total; tax that is added on top sits between them."""
    ctx = r.context
    out = [(sub, r.m("subtotal"))]
    if r.has("discount_amount"):
        out.append((ctx["disc_label"], "-" + r.m("discount_amount")))
    if ctx["service"]:
        out.append((f"{service} {ctx['svc_rate']:g}%", ctx["fmt"](ctx["service"])))
    if ctx["mode"] == "added":
        out += _tax_lines(r, rng, "")
    if r.has("tip_amount"):
        out.append((tip, r.m("tip_amount")))
    if ctx["round_off"]:
        out.append(("Round off", ctx["fmt"](ctx["round_off"])))
    return out + [(total, r.m("total_amount"))]


def _tender_lines(r: Record, change: str, card: str) -> list[tuple[str, str]]:
    """Payment lines: the tender with its amount, the masked card, the change or the gift card balance."""
    ctx = r.context
    if not r.has("payment_method"):
        return []
    if r.values["payment_method"].value == "cash":
        return [(r.m("payment_method"), ctx["fmt"](ctx["tendered"])), (change, r.m("change_given"))]
    out = [(r.m("payment_method"), r.m("total_amount"))]
    if r.has("card_last_four"):
        out.append((card, ctx["mask"] + r.m("card_last_four")))
    if ctx["gift_left"] is not None:
        out.append(("Remaining balance", ctx["fmt"](ctx["gift_left"])))
    return out


def _hint(r: Record) -> str | None:
    tips = r.context["tip_hint"]
    return " / ".join(f"{p}% = {r.context['fmt'](x)}" for p, x in tips) if tips else None


def _staff(r: Record, rng: random.Random) -> str:
    return "Server" if r.context["restaurant"] else pick(rng, "Cashier", "Operator", "Served by")


# ---------- train skins ----------

_THERMAL_BYE = [
    "Thank you for shopping with us!",
    "Please keep your receipt.",
    "Thank you, come again!",
    "Have a nice day!",
    "Follow us online for weekly offers.",
]
_THERMAL_BYE_DINING = [
    "Thank you for dining with us!",
    "We hope to see you again soon.",
    "Enjoy the rest of your day!",
]


def thermal(r: Record, rng: random.Random) -> str:
    """A narrow thermal till slip: centred header, amounts flush right, tender and tax summary at the foot."""
    ctx, w = r.context, rng.choice([32, 36, 40, 42])

    def centre(s: str) -> str:
        return s if ctx["block"] else " " * max(0, (w - vlen(s)) // 2) + s

    head = [r.m("merchant_name")] + ([r.m("merchant_address")] if r.has("merchant_address") else [])
    head += [f"Tel {r.m('merchant_phone')}"] if r.has("merchant_phone") else []
    head += [f"{ctx['tax_label']} {r.m('merchant_tax_id')}"] if r.has("merchant_tax_id") else []
    out = [centre(h) for h in head] + ["=" * w]
    ids = [x for x in (f"Store {ctx['store_no']}" if ctx["store_no"] else None, ctx["till"]) if x]
    ids += [f"{_staff(r, rng)}: {r.m('cashier_name')}"] if r.has("cashier_name") else []
    out += ["  ".join(ids)] if ids else []
    when = r.m("transaction_date") + (f" {r.m('transaction_time')}" if r.has("transaction_time") else "")
    if r.has("receipt_number"):
        label = (
            pick(rng, "Check #", "Bill No.") if ctx["restaurant"] else pick(rng, "Receipt #", "Trans #", "Rcpt No.")
        )
        out.append(_lr(when, f"{label} {r.m('receipt_number')}", w))
    else:
        out.append(when)
    seat = [f"Table {r.m('table_number')}"] if r.has("table_number") else []
    seat += [f"{pick(rng, 'Guests', 'Covers')} {r.m('guest_count')}"] if r.has("guest_count") else []
    seat += [f"Order #{ctx['order_no']}"] if ctx["order_no"] else []
    out += (["   ".join(seat)] if seat else []) + ["-" * w]
    two_line = rng.random() < 0.4
    for qty, desc, unit, amount in _items(r):
        if qty == "1":
            out.append(_lr(desc, amount, w))
        elif two_line:
            out += [desc, _lr(f"  {qty} @ {unit}", amount, w)]
        else:
            out.append(_lr(f"{qty} x {desc}", amount, w))
    out.append("-" * w)
    out += [
        _lr(a, b, w)
        for a, b in _totals(
            r, rng, pick(rng, "SUBTOTAL", "Subtotal", "Sub-total"), pick(rng, "TOTAL", "Total", "TOTAL DUE")
        )
    ]
    if ctx["restaurant"] and not r.has("payment_method"):
        out.append("Tip: ____________")
    out += [_lr(a, b, w) for a, b in _tender_lines(r, pick(rng, "CHANGE", "Change"), "Card")]
    codes = [f"AUTH {ctx['auth']}"] if ctx["auth"] else []
    codes += [f"TID {ctx['tid']}"] if ctx["tid"] else []
    out += ["  ".join(codes)] if codes else []
    groups = _groups(r)
    if groups:
        out += ["-" * w, _lr(f"{ctx['tax_name']}  rate  net", "tax", w)]
        out += [_lr(f"{code}  {rate}  {net}", tax, w) for code, rate, net, tax in groups]
        out.append(_lr(f"Total {ctx['tax_name']}", r.m("tax_amount"), w))
    elif ctx["mode"] == "included":
        out += [_lr(a, b, w) for a, b in _tax_lines(r, rng, pick(rng, "Included", "Includes"))]
    if _hint(r):
        out.append(f"Suggested tip: {_hint(r)}")
    if r.has("loyalty_points_earned"):
        out.append(f"Points earned: {r.m('loyalty_points_earned')}")
    if ctx["points"]:
        out += [f"Points balance: {ctx['points'][0]:,}", f"Member {ctx['points'][1]}"]
    out += [f"Returns accepted until {ctx['return_by']}"] if ctx["return_by"] else []
    bye = _THERMAL_BYE_DINING if ctx["restaurant"] else _THERMAL_BYE
    out += ["", centre(rng.choice(bye))]
    return "\n".join(out)


_MAIL_LINES = [
    "You are receiving this email because you asked for a digital receipt at checkout.",
    "Manage your receipt preferences in your account settings.",
    "Questions about your purchase? Simply reply to this email.",
]


def e_receipt(r: Record, rng: random.Random) -> str:
    """A receipt sent by email after the purchase: a few sentences, an item table and a summary."""
    ctx = r.context
    out = [
        f"From: {r.m('merchant_name')} <receipts@{ctx['brand']}.com>",
        f"Subject: {pick(rng, 'Your receipt from', 'Receipt for your visit to', 'Thanks for visiting')} "
        f"{r.m('merchant_name')}",
        "",
    ]
    visit = "dining with us" if ctx["restaurant"] else pick(rng, "shopping with us", "your visit")
    when = f"Thanks for {visit} on {r.m('transaction_date')}"
    when += f" at {r.m('transaction_time')}." if r.has("transaction_time") else "."
    below = " Your receipt is below." if r.has("payment_method") else " Your bill is below."
    out += [f"{pick(rng, 'Hi there,', 'Hello,')}", "", when + below, ""]
    meta = [("Receipt number", r.m("receipt_number"))] if r.has("receipt_number") else []
    meta += (
        [("Served by" if ctx["restaurant"] else pick(rng, "Cashier", "Served by"), r.m("cashier_name"))]
        if r.has("cashier_name")
        else []
    )
    meta += [("Table", r.m("table_number"))] if r.has("table_number") else []
    meta += [("Guests", r.m("guest_count"))] if r.has("guest_count") else []
    meta += [("Order number", ctx["order_no"])] if ctx["order_no"] else []
    meta += [("Store number", ctx["store_no"])] if ctx["store_no"] else []
    out += [f"{a}: {b}" for a, b in meta] + [""]
    out += table(rng, ["Item", "Qty", "Price", "Amount"], [[d, q, u, a] for q, d, u, a in _items(r)], style="pipe")
    out += [""] + [
        f"{a}: {b}"
        for a, b in _totals(
            r, rng, "Subtotal", pick(rng, "Total", "Total paid", "Order total"), tip=pick(rng, "Tip", "Gratuity")
        )
    ]
    if r.has("tax_amount") and ctx["mode"] == "included":
        if ctx["groups"]:
            out += [f"{ctx['tax_name']} {rate} on {net}: {tax}" for _, rate, net, tax in _groups(r)]
            out.append(f"This total includes {ctx['tax_name']} of {r.m('tax_amount')}.")
        else:
            out += [f"{a}: {b}" for a, b in _tax_lines(r, rng, "Included")]
    out.append("")
    if r.has("payment_method"):
        paid = f"Paid with {r.m('payment_method')}"
        if r.values["payment_method"].value == "cash":
            out += [f"{paid}, amount tendered: {ctx['fmt'](ctx['tendered'])}", f"Change given: {r.m('change_given')}"]
        else:
            if r.has("card_last_four"):
                paid += f" ending in {r.m('card_last_four')}"
            out.append(f"{paid}: {r.m('total_amount')}")
            if ctx["gift_left"] is not None:
                out.append(f"Balance left on your card: {ctx['fmt'](ctx['gift_left'])}")
            if ctx["auth"]:
                out.append(f"Authorisation code: {ctx['auth']}")
    elif ctx["restaurant"]:
        out.append("Not yet paid: please settle this bill with your server.")
    if _hint(r):
        out.append(f"Tip guide: {_hint(r)}")
    if r.has("loyalty_points_earned"):
        pts = f"You earned {r.m('loyalty_points_earned')} points with this purchase."
        out.append(pts + (f" Your balance is now {ctx['points'][0]:,} points." if ctx["points"] else ""))
    if ctx["return_by"]:
        out.append(f"Returns are accepted until {ctx['return_by']} with this receipt.")
    store = [r.m("merchant_address")] if r.has("merchant_address") else []
    store += [f"Phone: {r.m('merchant_phone')}"] if r.has("merchant_phone") else []
    store += [f"{ctx['tax_label']}: {r.m('merchant_tax_id')}"] if r.has("merchant_tax_id") else []
    out += (["", "Where to find us:", *store] if store else []) + [""]
    out += rng.sample(_MAIL_LINES, rng.randint(1, 2))
    return "\n".join(out)


def ocr_photo(r: Record, rng: random.Random) -> str:
    """OCR of a phone photo of a receipt: upper-case labels, uneven spacing, several values run into one line."""
    ctx = r.context

    def sp() -> str:
        return " " * rng.randint(1, 2)

    out = [r.m("merchant_name")] + ([r.m("merchant_address")] if r.has("merchant_address") else [])
    contact = [f"TEL{sp()}{r.m('merchant_phone')}"] if r.has("merchant_phone") else []
    contact += [f"{ctx['tax_label'].upper()}{sp()}{r.m('merchant_tax_id')}"] if r.has("merchant_tax_id") else []
    out += [sp().join(contact)] if contact else []
    meta = [f"DATE{sp()}{r.m('transaction_date')}"]
    meta += [f"TIME{sp()}{r.m('transaction_time')}"] if r.has("transaction_time") else []
    if r.has("receipt_number"):
        meta.append(f"{pick(rng, 'RCPT NO', 'BILL NO', 'TRANS NO')}{sp()}{r.m('receipt_number')}")
    out += [sp().join(meta[:2])] + ([meta[2]] if len(meta) > 2 else [])
    staff = [f"{_staff(r, rng).upper()}{sp()}{r.m('cashier_name')}"] if r.has("cashier_name") else []
    staff += [f"TABLE{sp()}{r.m('table_number')}"] if r.has("table_number") else []
    staff += [f"GUESTS{sp()}{r.m('guest_count')}"] if r.has("guest_count") else []
    staff += [
        x
        for x in (
            ctx["till"].upper() if ctx["till"] else None,
            f"ORDER {ctx['order_no']}" if ctx["order_no"] else None,
        )
        if x
    ]
    out += [sp().join(staff)] if staff else []
    out.append(rng.choice(["* * * * * * * * *", "~~~~~~~~~~~~~~~~", ".................."]))
    for qty, desc, unit, amount in _items(r):
        out.append(
            f"{qty}{sp()}{desc.upper()}{sp()}{amount}"
            if qty == "1"
            else f"{qty} @ {unit}{sp()}{desc.upper()}{sp()}{amount}"
        )
    pairs = _totals(
        r, rng, "SUBTOTAL", pick(rng, "TOTAL", "BALANCE DUE", "AMOUNT DUE"), tip="TIP", service="SERVICE CHG"
    )
    pairs += _tender_lines(r, "CHANGE", "CARD NO")
    i = 0
    while i < len(pairs):  # the photo's OCR sometimes runs two lines into one
        take = 2 if i + 1 < len(pairs) and rng.random() < 0.3 else 1
        out.append(sp().join(f"{upper_unmarked(a)}{sp()}{b}" for a, b in pairs[i : i + take]))
        i += take
    out += [f"AUTH CODE{sp()}{ctx['auth']}"] if ctx["auth"] else []
    groups = _groups(r)
    if groups:
        name = upper_unmarked(ctx["tax_name"])
        out += [f"{code} {name} {rate}{sp()}NET {net}{sp()}TAX {tax}" for code, rate, net, tax in groups]
        out.append(f"TOTAL {upper_unmarked(ctx['tax_name'])}{sp()}{r.m('tax_amount')}")
    elif ctx["mode"] == "included":
        out += [f"{upper_unmarked(a)}{sp()}{b}" for a, b in _tax_lines(r, rng, "INCL")]
    if _hint(r):
        out.append(f"TIP GUIDE {_hint(r)}")
    if r.has("loyalty_points_earned"):
        pts = f"PTS EARNED{sp()}{r.m('loyalty_points_earned')}"
        out.append(pts + (f"{sp()}PTS BAL{sp()}{ctx['points'][0]}" if ctx["points"] else ""))
    out += [f"RETURN BY {ctx['return_by']}"] if ctx["return_by"] else []
    out.append(pick(rng, "THANK YOU", "THANK YOU!! PLEASE COME AGAIN", "** THANKS **"))
    return "\n".join(out)


# ---------- eval skins (layouts never trained on) ----------

_BILL_NOTES = [
    "This document serves as proof of purchase for warranty claims.",
    "Card payments are processed by our payment partner and appear on your statement under our name.",
    "Kindly check the items listed before you leave.",
    "Prices include all statutory charges unless stated otherwise.",
]
_BILL_NOTES_DINING = [
    "Allergen information is available from our staff on request.",
    "Card payments are processed by our payment partner and appear on your statement under our name.",
    "Tables can be reserved by phone or on our website.",
]


def wide_bill(r: Record, rng: random.Random) -> str:
    """A full-page bill extracted from a PDF: merchant and bill details side by side, then lines and totals."""
    ctx, fmt, rest = r.context, r.context["fmt"], r.context["restaurant"]
    left = [r.m("merchant_name")]
    left += [r.m("merchant_address")] if r.has("merchant_address") and not ctx["block"] else []
    left += [f"Telephone {r.m('merchant_phone')}"] if r.has("merchant_phone") else []
    left += [f"{ctx['tax_label']}: {r.m('merchant_tax_id')}"] if r.has("merchant_tax_id") else []
    right = [pick(rng, "BILL", "GUEST CHECK") if rest else pick(rng, "SALES RECEIPT", "PROOF OF PURCHASE")]
    right += [f"{'Bill no.' if rest else 'Receipt no.'} {r.m('receipt_number')}"] if r.has("receipt_number") else []
    right.append(f"Date of sale {r.m('transaction_date')}")
    right += [f"Time of sale {r.m('transaction_time')}"] if r.has("transaction_time") else []
    right += [f"Attended by {r.m('cashier_name')}"] if r.has("cashier_name") else []
    right += [f"Table no. {r.m('table_number')}"] if r.has("table_number") else []
    right += [f"Number of guests {r.m('guest_count')}"] if r.has("guest_count") else []
    right += [f"Branch {ctx['store_no']}"] if ctx["store_no"] else []
    right += [f"Workstation {ctx['till'].split(' ')[1]}"] if ctx["till"] else []
    out = two_columns(left, right, gap=rng.randint(8, 20))
    if r.has("merchant_address") and ctx["block"]:
        out += ["", "Address:", r.m("merchant_address")]
    out += [""] + table(
        rng, ["Description", "Qty", "Unit price", "Amount"], [[d, q, u, a] for q, d, u, a in _items(r)], style="ragged"
    )
    indent = " " * rng.randint(20, 34)
    pairs = _totals(
        r,
        rng,
        pick(rng, "Items total", "Sub total"),
        pick(rng, "Amount payable", "Bill total"),
        tip="Gratuity",
        service="Service",
    )
    out += [""] + [f"{indent}{a} {b}" for a, b in pairs]
    groups = _groups(r)
    if groups:
        out += ["", "Tax analysis"] + table(
            rng, ["Code", "Rate", "Net", "Tax"], [list(g) for g in groups], style="spaces"
        )
        out.append(f"Total tax included: {r.m('tax_amount')}")
    elif ctx["mode"] == "included":
        out += [""] + [f"{a}: {b}" for a, b in _tax_lines(r, rng, "Contains")]
    out.append("")
    if r.has("payment_method"):
        pay = f"Payment: {r.m('payment_method')}"
        if r.values["payment_method"].value == "cash":
            out.append(f"{pay}   tendered {fmt(ctx['tendered'])}   change returned {r.m('change_given')}")
        else:
            pay += f"   amount {r.m('total_amount')}"
            pay += f"   card {ctx['mask']}{r.m('card_last_four')}" if r.has("card_last_four") else ""
            out.append(pay)
            out += [f"Approval {ctx['auth']}"] if ctx["auth"] else []
            out += [f"Value left on card {fmt(ctx['gift_left'])}"] if ctx["gift_left"] is not None else []
    else:
        out.append("Payment pending")
    out += [f"Gratuity guide: {_hint(r)}"] if _hint(r) else []
    if r.has("loyalty_points_earned"):
        loy = f"Loyalty: {r.m('loyalty_points_earned')} points credited"
        out.append(loy + (f"; balance {ctx['points'][0]} points" if ctx["points"] else ""))
    out += [f"Exchange or refund possible until {ctx['return_by']}"] if ctx["return_by"] else []
    notes = _BILL_NOTES_DINING if rest else _BILL_NOTES
    out += ["", " ".join(rng.sample(notes, rng.randint(1, 2)))]
    return "\n".join(out)


def pos_journal(r: Record, rng: random.Random) -> str:
    """A till's electronic journal export: one tagged record per line, fields after pipes."""
    ctx, fmt = r.context, r.context["fmt"]
    s = [
        f"EJ|EXPORT|STORE={ctx['store_no'] or V.ident(rng, '999')}|TILL={(ctx['till'] or 'POS 01').split(' ')[1]}",
        f"TRX|BEGIN|DATE={r.m('transaction_date')}"
        + (f"|TIME={r.m('transaction_time')}" if r.has("transaction_time") else ""),
        f"HDR|MERCHANT={r.m('merchant_name')}",
    ]
    if r.has("merchant_address"):
        s += (
            ["HDR|ADDRESS|BEGIN", r.m("merchant_address"), "HDR|ADDRESS|END"]
            if ctx["block"]
            else [f"HDR|ADDRESS={r.m('merchant_address')}"]
        )
    s += [
        f"HDR|{k}={r.m(key)}"
        for key, k in [
            ("merchant_phone", "PHONE"),
            ("merchant_tax_id", "TAX_REG"),
            ("receipt_number", "RECEIPT_NO"),
            ("cashier_name", "SERVER" if ctx["restaurant"] else "CASHIER"),
            ("table_number", "TABLE"),
            ("guest_count", "COVERS"),
        ]
        if r.has(key)
    ]
    s += [f"HDR|ORDER_NO={ctx['order_no']}"] if ctx["order_no"] else []
    s += [f"ITM|{i + 1}|{d}|QTY={q}|UNIT={u}|AMT={a}" for i, (q, d, u, a) in enumerate(_items(r))]
    s.append(f"TTL|SUBTOTAL={r.m('subtotal')}")
    s += [f"TTL|DISCOUNT={r.m('discount_amount')}"] if r.has("discount_amount") else []
    s += [f"TTL|SERVICE_CHARGE|RATE={ctx['svc_rate']:g}%|AMT={fmt(ctx['service'])}"] if ctx["service"] else []
    if r.has("tax_amount"):
        how = "ADDED" if ctx["mode"] == "added" else "INCLUDED"
        if ctx["half"] is not None:
            s += [f"TAX|{n}|RATE={ctx['tax_rate'] / 2:g}%|{how}|AMT={fmt(ctx['half'])}" for n in ("CGST", "SGST")]
        s += [f"TAX|{code}|RATE={rate}|NET={net}|AMT={tax}" for code, rate, net, tax in _groups(r)]
        if ctx["half"] is None and not ctx["groups"]:
            s.append(f"TAX|{ctx['tax_name'].upper()}|RATE={ctx['tax_rate']:g}%|{how}")
        s.append(f"TAX|TOTAL={r.m('tax_amount')}")
    s += [f"TTL|TIP={r.m('tip_amount')}"] if r.has("tip_amount") else []
    s += [f"TTL|ROUND_OFF={fmt(ctx['round_off'])}"] if ctx["round_off"] else []
    s.append(f"TTL|GRAND_TOTAL={r.m('total_amount')}")
    if r.has("payment_method"):
        if r.values["payment_method"].value == "cash":
            s += [f"TND|{r.m('payment_method')}|AMT={fmt(ctx['tendered'])}", f"CHG|AMT={r.m('change_given')}"]
        else:
            tnd = f"TND|{r.m('payment_method')}|AMT={r.m('total_amount')}"
            tnd += f"|PAN={ctx['mask'].replace(' ', '')}{r.m('card_last_four')}" if r.has("card_last_four") else ""
            tnd += f"|AUTH={ctx['auth']}" if ctx["auth"] else ""
            tnd += f"|TID={ctx['tid']}" if ctx["tid"] else ""
            s.append(tnd + (f"|BAL={fmt(ctx['gift_left'])}" if ctx["gift_left"] is not None else ""))
    if r.has("loyalty_points_earned"):
        loy = f"LOY|EARNED={r.m('loyalty_points_earned')}"
        s.append(loy + (f"|BALANCE={ctx['points'][0]}" if ctx["points"] else ""))
    s += [f"MSG|TIP_GUIDE={_hint(r)}"] if _hint(r) else []
    s += [f"POL|RETURN_UNTIL={ctx['return_by']}"] if ctx["return_by"] else []
    s.append(f"TRX|END|STATUS={'CLOSED' if r.has('payment_method') else 'OPEN'}|ITEMS={len(ctx['lines'])}")
    return "\n".join(s)


FAMILY = Family(
    "receipt", FIELDS, sample, train_skins=(thermal, e_receipt, ocr_photo), eval_skins=(wide_bill, pos_journal)
)
