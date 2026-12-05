"""Residential leases: parties, property, dates and money terms buried in legal prose."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pick

FIELDS = (
    FieldSpec(
        "landlord_name", "string", ("landlord_name", "lessor", "owner_name"), ("Name of the landlord (lessor).",)
    ),
    FieldSpec("tenant_name", "string", ("tenant_name", "lessee", "renter_name"), ("Name of the tenant (lessee).",)),
    FieldSpec(
        "property_address",
        "string",
        ("property_address", "premises_address", "rental_address"),
        ("Address of the rented property.",),
    ),
    FieldSpec(
        "agreement_date",
        "date",
        ("agreement_date", "signing_date", "date_of_agreement"),
        ("Date the agreement was made or signed.",),
    ),
    FieldSpec(
        "lease_start_date",
        "date",
        ("lease_start_date", "commencement_date", "move_in_date"),
        ("First day of the lease term.",),
    ),
    FieldSpec(
        "lease_end_date", "date", ("lease_end_date", "expiry_date", "term_end_date"), ("Last day of the lease term.",)
    ),
    FieldSpec(
        "lease_term_months",
        "integer",
        ("lease_term_months", "term_in_months", "duration_months"),
        ("Length of the lease term in months.",),
    ),
    FieldSpec(
        "monthly_rent", "number", ("monthly_rent", "rent_per_month", "rent_amount"), ("Rent payable each month.",)
    ),
    FieldSpec(
        "security_deposit",
        "number",
        ("security_deposit", "deposit", "bond_amount"),
        ("Security deposit (bond) amount.",),
    ),
    FieldSpec(
        "rent_due_day",
        "integer",
        ("rent_due_day", "rent_payment_day"),
        ("Day of the month on which rent is due, as a number.",),
    ),
    FieldSpec("late_fee", "number", ("late_fee", "late_payment_fee"), ("Fixed fee charged when rent is paid late.",)),
    FieldSpec(
        "pets_allowed",
        "enum",
        ("pets_allowed", "pets_permitted"),
        ("Whether pets are allowed.",),
        options=("yes", "no"),
    ),
    FieldSpec(
        "notice_period_days",
        "integer",
        ("notice_period_days", "termination_notice_days"),
        ("Days of written notice required to end or not renew the lease.",),
    ),
    FieldSpec(
        "max_occupants",
        "integer",
        ("max_occupants", "occupancy_limit"),
        ("Maximum number of people allowed to live in the property.",),
    ),
)

_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def words(n: int) -> str:
    """English words for 0 <= n < 1,000,000, as leases spell out numbers."""
    if n < 20:
        return _WORDS[n]
    if n < 100:
        return _TENS[n // 10] + ("-" + _WORDS[n % 10] if n % 10 else "")
    if n < 1000:
        return _WORDS[n // 100] + " hundred" + (" " + words(n % 100) if n % 100 else "")
    return words(n // 1000) + " thousand" + (" " + words(n % 1000) if n % 1000 else "")


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _add_months(d: dt.date, months: int) -> dt.date:
    y, m = divmod(d.month - 1 + months, 12)
    return dt.date(d.year + y, m + 1, 1)


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    money_style = rng.choice(c.money_styles)
    date_style = rng.choice(c.date_styles)
    v: dict[str, Value] = {}
    landlord = V.person_name(rng) if rng.random() < 0.5 else V.company_name(rng, c)
    tenant = V.person_name(rng)
    v["landlord_name"] = Value(landlord, landlord)
    v["tenant_name"] = Value(tenant, tenant)
    addr = V.address(rng, c)
    unit = f"Apartment {rng.randint(1, 40)}{rng.choice(['', 'A', 'B'])}" if rng.random() < 0.5 else None
    lines = ([unit] if unit else []) + addr
    v["property_address"] = Value(", ".join(lines), ", ".join(lines))
    start = _add_months(dt.date(rng.randint(2023, 2026), rng.randint(1, 12), 1), 0)
    months = rng.choice([6, 12, 12, 12, 18, 24, 36])
    end = _add_months(start, months) - dt.timedelta(days=1)
    signed = start - dt.timedelta(days=rng.randint(5, 45))
    if rng.random() < 0.8:
        v["agreement_date"] = Value(signed.isoformat(), V.fmt_date(signed, date_style))
    v["lease_start_date"] = Value(start.isoformat(), V.fmt_date(start, date_style))
    if rng.random() < 0.8:  # the end date and the term are stated together or not at all, so neither is inferable
        v["lease_end_date"] = Value(end.isoformat(), V.fmt_date(end, date_style))
        v["lease_term_months"] = Value(months, str(months))
    scale = {"INR": 25, "AUD": 1.5, "CAD": 1.3, "SGD": 1.4}.get(c.currency, 1)
    rent = float(round(rng.randrange(600, 4200, 25) * scale, -1 if scale != 1 else 0))
    v["monthly_rent"] = Value(rent, V.money_text(rent, c, money_style))
    if rng.random() < 0.85:
        dep = rent * rng.choice([1, 1, 1.5, 2])
        v["security_deposit"] = Value(dep, V.money_text(dep, c, money_style))
    if rng.random() < 0.8:
        day = rng.choice([1, 1, 1, 5, 15])
        v["rent_due_day"] = Value(day, _ordinal(day))
    if rng.random() < 0.6:
        fee = float(rng.choice([25, 35, 50, 75, 100]))
        v["late_fee"] = Value(fee, V.money_text(fee, c, money_style))
    if rng.random() < 0.7:
        pets = rng.choice(["yes", "no"])
        v["pets_allowed"] = Value(
            pets,
            {
                "yes": rng.choice(
                    ["One domestic cat or dog is permitted", "Pets are allowed with prior written consent"]
                ),
                "no": rng.choice(
                    ["No pets are permitted", "Pets are not allowed", "Tenant shall not keep any animals"]
                ),
            }[pets],
        )
    if rng.random() < 0.7:
        notice = rng.choice([30, 30, 60, 90])
        v["notice_period_days"] = Value(notice, str(notice))
    if rng.random() < 0.5:
        occ = rng.randint(1, 6)
        v["max_occupants"] = Value(occ, str(occ))
    ctx = {
        "country": c,
        "witness": V.person_name(rng),
        "agent": V.person_name(rng),
        "rent_words": words(int(rent)),
        "money_style": money_style,
        "currency_word": {
            "USD": "Dollars",
            "GBP": "Pounds",
            "EUR": "Euros",
            "INR": "Rupees",
            "CAD": "Canadian Dollars",
            "AUD": "Australian Dollars",
            "SGD": "Singapore Dollars",
        }[c.currency],
        "inspection": V.fmt_date(start - dt.timedelta(days=rng.randint(1, 4)), date_style),
        "pet_fee": V.money_text(float(rng.choice([200, 250, 300, 400])), c, money_style),
    }
    return Record(v, ctx)


def _rent_sentence(r: Record, rng: random.Random) -> str:
    s = (
        f"Tenant shall pay rent of {r.context['rent_words'].title()} {r.context['currency_word']} "
        f"({r.m('monthly_rent')}) per month"
    )
    if r.has("rent_due_day"):
        s += f", due on the {r.m('rent_due_day')} day of each month"
    return s + "."


def _term_sentence(r: Record) -> str:
    s = f"The term of this lease begins on {r.m('lease_start_date')}"
    if r.has("lease_end_date"):
        s += (
            f" and ends on {r.m('lease_end_date')}, a term of {words(r.values['lease_term_months'].value)} "
            f"({r.m('lease_term_months')}) months"
        )
    return s + "."


_FORMAL_EXTRA = [
    (
        "UTILITIES",
        "Tenant shall pay for electricity, gas, internet and water used at the Premises unless Landlord "
        "agrees otherwise in writing.",
    ),
    (
        "ENTRY",
        "Landlord may enter the Premises at reasonable times with at least twenty-four hours' notice, except in "
        "an emergency.",
    ),
    (
        "INSURANCE",
        "Tenant is advised to obtain renter's insurance; Landlord's insurance does not cover Tenant's belongings.",
    ),
    (
        "ASSIGNMENT",
        "Tenant shall not assign this Agreement or sublet any part of the Premises without Landlord's "
        "prior written consent.",
    ),
    ("ALTERATIONS", "Tenant shall make no alterations, painting or installations without written approval."),
    ("GOVERNING LAW", "This Agreement is governed by the laws of the jurisdiction in which the Premises are located."),
    ("SEVERABILITY", "If any provision of this Agreement is held invalid, the remaining provisions remain in force."),
]
_SCAN_EXTRA = [
    "Operating costs: heating and hot water are settled annually against advance payments.",
    "Cosmetic repairs: the Lessee carries out minor cosmetic repairs at his own expense.",
    "Keys: the Lessee receives two sets of keys; loss must be reported without delay.",
    "House rules: the house rules attached hereto form part of this lease.",
    "Subletting requires the Lessor's consent in text form.",
    "Written form: amendments and supplements to this lease must be made in text form.",
]


# ---------- train skins ----------


def formal_agreement(r: Record, rng: random.Random) -> str:
    made = f" on {r.m('agreement_date')}" if r.has("agreement_date") else ""
    n = 1
    out = [pick(rng, "RESIDENTIAL LEASE AGREEMENT", "RESIDENTIAL TENANCY AGREEMENT", "LEASE AGREEMENT"), ""]
    out.append(
        f'{n}. PARTIES. This Lease Agreement (the "Agreement") is made{made} between '
        f'{r.m("landlord_name")} ("Landlord") and {r.m("tenant_name")} ("Tenant").'
    )
    n += 1
    out.append(
        f"{n}. PREMISES. Landlord leases to Tenant the residential premises located at "
        f'{r.m("property_address")} (the "Premises"), together with the fixtures listed in Schedule A.'
    )
    n += 1
    out.append(f"{n}. TERM. {_term_sentence(r)}")
    n += 1
    out.append(
        f"{n}. RENT. {_rent_sentence(r, rng)} Rent shall be paid by bank transfer or another method "
        "Landlord approves in writing."
    )
    if r.has("late_fee"):
        n += 1
        out.append(
            f"{n}. LATE CHARGES. If rent is not received within five (5) days after its due date, Tenant "
            f"shall pay a late fee of {r.m('late_fee')}."
        )
    if r.has("security_deposit"):
        n += 1
        out.append(
            f"{n}. SECURITY DEPOSIT. On signing, Tenant shall deposit {r.m('security_deposit')} as security "
            "for the performance of this Agreement, refundable as provided by law."
        )
    if r.has("max_occupants"):
        n += 1
        out.append(f"{n}. OCCUPANCY. The Premises shall be occupied by no more than {r.m('max_occupants')} persons.")
    if r.has("pets_allowed"):
        n += 1
        extra = f" A pet fee of {r.context['pet_fee']} applies." if r.values["pets_allowed"].value == "yes" else ""
        out.append(f"{n}. PETS. {r.m('pets_allowed')}.{extra}")
    if r.has("notice_period_days"):
        n += 1
        out.append(
            f"{n}. NOTICE. Either party may end this Agreement at the end of the term by giving at least "
            f"{r.m('notice_period_days')} days' written notice."
        )
    n += 1
    out.append(
        f"{n}. MAINTENANCE. Tenant shall keep the Premises clean and report any damage promptly. "
        f"A move-in inspection is scheduled for {r.context['inspection']}."
    )
    for title, text in rng.sample(_FORMAL_EXTRA, rng.randint(2, 5)):
        n += 1
        out.append(f"{n}. {title}. {text}")
    out += [
        "",
        "IN WITNESS WHEREOF the parties have signed this Agreement.",
        "",
        "Landlord: ____________________",
        "Tenant: ______________________",
        f"Witness: {r.context['witness']}",
    ]
    return "\n".join(out)


def term_sheet(r: Record, rng: random.Random) -> str:
    pairs = [("Landlord", r.m("landlord_name")), ("Tenant", r.m("tenant_name")), ("Property", r.m("property_address"))]
    if r.has("agreement_date"):
        pairs.append(("Agreement date", r.m("agreement_date")))
    pairs.append(("Start date", r.m("lease_start_date")))
    if r.has("lease_end_date"):
        pairs += [("End date", r.m("lease_end_date")), ("Term", f"{r.m('lease_term_months')} months")]
    pairs.append(("Monthly rent", r.m("monthly_rent")))
    if r.has("rent_due_day"):
        pairs.append(("Rent due", f"{r.m('rent_due_day')} of each month"))
    if r.has("security_deposit"):
        pairs.append(("Security deposit", r.m("security_deposit")))
    if r.has("late_fee"):
        pairs.append(("Late fee", r.m("late_fee")))
    if r.has("pets_allowed"):
        pairs.append(("Pets", r.m("pets_allowed")))
    if r.has("notice_period_days"):
        pairs.append(("Notice period", f"{r.m('notice_period_days')} days"))
    if r.has("max_occupants"):
        pairs.append(("Max. occupants", r.m("max_occupants")))
    head = [pick(rng, "LEASE SUMMARY", "Key Terms of Tenancy", "Tenancy Term Sheet"), ""]
    tail = ["", f"Prepared by {r.context['agent']}, letting agent. This summary does not replace the signed lease."]
    return "\n".join(head + kv_lines(rng, pairs) + tail)


def manager_email(r: Record, rng: random.Random) -> str:
    out = [f"Subject: Your new lease at {r.m('property_address')}", "", f"Hi {r.m('tenant_name')},", ""]
    body = [f"Great news: {r.m('landlord_name')} has approved your application."]
    body.append(_term_sentence(r).replace("The term of this lease begins", "Your lease starts"))
    body.append(
        f"Rent is {r.m('monthly_rent')} a month"
        + (f", payable on the {r.m('rent_due_day')} of each month." if r.has("rent_due_day") else ".")
    )
    if r.has("security_deposit"):
        body.append(f"Before move-in we need the deposit of {r.m('security_deposit')}.")
    if r.has("late_fee"):
        body.append(f"Please note that late rent incurs a fee of {r.m('late_fee')}.")
    if r.has("pets_allowed"):
        body.append(f"On pets: {r.m('pets_allowed')}.")
    if r.has("max_occupants"):
        body.append(f"The flat is approved for up to {r.m('max_occupants')} occupants.")
    if r.has("notice_period_days"):
        body.append(f"If you decide not to renew, give us {r.m('notice_period_days')} days' notice in writing.")
    if r.has("agreement_date"):
        body.append(f"The agreement is dated {r.m('agreement_date')}.")
    out.append(" ".join(body))
    out += [
        "",
        f"The move-in inspection is booked for {r.context['inspection']}.",
        "",
        "Best,",
        r.context["agent"],
        "Property Manager",
    ]
    return "\n".join(out)


# ---------- eval skins ----------


def scanned_clauses(r: Record, rng: random.Random) -> str:
    """Section-sign clauses with different wording, as scanned tenancy agreements from other jurisdictions read."""
    out = ["TENANCY AGREEMENT", "(Assured Shorthold Tenancy)" if r.context["country"].code == "UK" else "", ""]
    out.append(
        f"§ 1 Parties: {r.m('landlord_name')}, hereinafter the Lessor, and {r.m('tenant_name')}, "
        "hereinafter the Lessee."
    )
    out.append(f"§ 2 Object of the lease: the dwelling at {r.m('property_address')}.")
    s = f"§ 3 Duration: the tenancy commences {r.m('lease_start_date')}"
    if r.has("lease_end_date"):
        s += f" and is concluded for a fixed period of {r.m('lease_term_months')} months, expiring {r.m('lease_end_date')}"
    out.append(s + ".")
    s = f"§ 4 Rent: the monthly rent amounts to {r.m('monthly_rent')}"
    if r.has("rent_due_day"):
        s += f" and falls due in advance on the {r.m('rent_due_day')} of every calendar month"
    out.append(s + ".")
    if r.has("security_deposit"):
        out.append(f"§ 5 Deposit: the Lessee provides a deposit in the amount of {r.m('security_deposit')}.")
    if r.has("late_fee"):
        out.append(f"§ 6 Default: for each late payment a flat charge of {r.m('late_fee')} becomes payable.")
    if r.has("max_occupants"):
        out.append(f"§ 7 Use: residential use by at most {r.m('max_occupants')} persons.")
    if r.has("pets_allowed"):
        out.append(f"§ 8 Animals: {r.m('pets_allowed')}.")
    if r.has("notice_period_days"):
        out.append(f"§ 9 Termination: notice of {r.m('notice_period_days')} days in text form is required.")
    out.append(f"§ 10 Handover: inspection protocol to be signed on {r.context['inspection']}.")
    for k, text in enumerate(rng.sample(_SCAN_EXTRA, rng.randint(2, 4)), start=11):
        out.append(f"§ {k} {text}")
    sign = "Signed" + (f" on {r.m('agreement_date')}" if r.has("agreement_date") else "")
    out += ["", sign, "Lessor ______________    Lessee ______________"]
    return "\n".join(x for x in out if x is not None)


def offer_letter(r: Record, rng: random.Random) -> str:
    """A tenancy offer from a letting agency, terms as a bullet list with a reference block."""
    out = [
        f"Ref: LET/{V.ident(rng, '99999')}",
        f"Re: {r.m('property_address')}",
        "",
        f"Dear {r.m('tenant_name')},",
        "",
        f"We are pleased to offer you a tenancy on behalf of our client, {r.m('landlord_name')}, on these terms:",
        "",
    ]
    out.append(f"* Start: {r.m('lease_start_date')}")
    if r.has("lease_end_date"):
        out.append(f"* Fixed term: {r.m('lease_term_months')} months, ending {r.m('lease_end_date')}")
    out.append(f"* Rent: {r.m('monthly_rent')} per calendar month")
    if r.has("rent_due_day"):
        out.append(f"* Rent date: the {r.m('rent_due_day')}")
    if r.has("security_deposit"):
        out.append(f"* Deposit: {r.m('security_deposit')}, protected in an approved scheme")
    if r.has("late_fee"):
        out.append(f"* Late payment charge: {r.m('late_fee')}")
    if r.has("pets_allowed"):
        out.append(f"* Pets: {r.m('pets_allowed')}")
    if r.has("max_occupants"):
        out.append(f"* Permitted occupiers: {r.m('max_occupants')}")
    if r.has("notice_period_days"):
        out.append(f"* Notice to quit: {r.m('notice_period_days')} days")
    tail = ["", "This offer is subject to references and a signed agreement."]
    if r.has("agreement_date"):
        tail.append(f"Agreement to be signed on {r.m('agreement_date')}.")
    tail += ["", "Yours sincerely,", r.context["agent"], "Lettings Negotiator"]
    return "\n".join(out + tail)


FAMILY = Family(
    "lease",
    FIELDS,
    sample,
    train_skins=(formal_agreement, term_sheet, manager_email),
    eval_skins=(scanned_clauses, offer_letter),
)
