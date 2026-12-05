"""Insurance claims, eval only: motor, home and travel claims seen through a claim form, a claim letter, an adjuster's
file notes and an online claim tracker. No layout of this family is ever trained on."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pad, pick, table, two_columns, vlen

FIELDS = (
    FieldSpec(
        "insurer_name",
        "string",
        ("insurer_name", "insurance_company", "carrier_name"),
        (
            "Name of the insurance company the claim is made to; not a broker or another party's insurer.",
            "The insurer handling the claim.",
        ),
    ),
    FieldSpec(
        "claimant_name",
        "string",
        ("claimant_name", "claimant", "insured_person"),
        ("Name of the policyholder making the claim; not another driver, a witness or the adjuster.",),
    ),
    FieldSpec(
        "policy_number",
        "string",
        ("policy_number", "policy_no", "policy_reference"),
        ("Number of the insurance policy the claim is made under, without its label.",),
    ),
    FieldSpec(
        "claim_number",
        "string",
        ("claim_number", "claim_reference", "claim_id"),
        ("Reference number of this claim; not an earlier claim's reference or a police reference.",),
    ),
    FieldSpec(
        "policy_type",
        "enum",
        ("policy_type", "line_of_business", "cover_type"),
        (
            "Kind of policy the claim is made under: auto (motor or car insurance), home (homeowners, household, "
            "buildings or contents insurance) or travel.",
        ),
        options=("auto", "home", "travel"),
    ),
    FieldSpec(
        "date_of_loss",
        "date",
        ("date_of_loss", "loss_date", "incident_date"),
        ("Date on which the incident or loss happened.",),
    ),
    FieldSpec(
        "date_reported",
        "date",
        ("date_reported", "notification_date", "reported_on"),
        (
            "Date the loss was first reported to the insurer; not the date of a letter, a signature or a later "
            "file note.",
        ),
    ),
    FieldSpec(
        "incident_type",
        "enum",
        ("incident_type", "cause_of_loss", "loss_type"),
        (
            "What caused the claim, as one category: collision, theft (including burglary), water_damage (escape "
            "of water, leaks, burst pipes), fire, injury (bodily injury to the insured) or other.",
        ),
        options=("collision", "theft", "water_damage", "fire", "injury", "other"),
    ),
    FieldSpec(
        "incident_location",
        "string",
        ("incident_location", "loss_location", "place_of_incident"),
        ("Where the incident happened, as written; not the claimant's correspondence address.",),
    ),
    FieldSpec(
        "estimated_loss_amount",
        "number",
        ("estimated_loss_amount", "claimed_amount", "estimated_damage"),
        ("Estimated value of the loss as claimed, before any deductible; not a sum insured, limit or premium.",),
    ),
    FieldSpec(
        "deductible_amount",
        "number",
        ("deductible_amount", "excess_amount", "policy_excess"),
        ("The deductible (called the excess in some countries) that applies to this claim.",),
    ),
    FieldSpec(
        "payout_amount",
        "number",
        ("payout_amount", "amount_payable", "net_payout"),
        (
            "Amount the insurer pays or has agreed to pay on this claim after the deductible (0 when it states "
            "that nothing is payable); not a payment on an earlier claim.",
        ),
    ),
    FieldSpec(
        "adjuster_name",
        "string",
        ("adjuster_name", "claims_handler", "loss_adjuster"),
        ("Name of the adjuster or claims handler assigned to the claim.",),
    ),
    FieldSpec(
        "vehicle_registration",
        "string",
        ("vehicle_registration", "registration_number", "license_plate"),
        ("Registration (licence plate) of the insured's own vehicle; not another party's vehicle.",),
    ),
    FieldSpec(
        "claim_status",
        "enum",
        ("claim_status", "status", "current_status"),
        (
            "Current status of the claim: open (registered, not yet assessed), under_review (being assessed or "
            "investigated), approved (accepted for payment), denied (declined) or closed (settled and closed).",
        ),
        options=("open", "under_review", "approved", "denied", "closed"),
    ),
    FieldSpec(
        "claimant_phone",
        "string",
        ("claimant_phone", "claimant_telephone", "insured_phone_number"),
        ("Telephone number of the claimant; not the insurer's, broker's or adjuster's number.",),
    ),
    FieldSpec(
        "police_report_number",
        "string",
        ("police_report_number", "police_reference", "crime_reference"),
        ("Reference number of the police report about the incident.",),
    ),
)

INSURER_WORDS = ("Insurance", "Mutual", "Assurance", "General Insurance", "Insurance Group", "Indemnity")
POLICY_PATTERNS = ("POL-9999999", "AA99999999", "99-AAA-999999", "P999999999", "AAA/999999/99")
CLAIM_PATTERNS = ("CLM-{y}-999999", "C{y}99999", "99AA999999", "{y}/CL/99999", "CL-9999999")
POLICE_PATTERNS = ("{y}-999999", "CR/9999999/{yy}", "999/{y}", "PR-99999-{yy}", "AA{y}99999")
PLATES = {
    "US": ("9AAA999", "AAA-9999", "AAA 9999"),
    "CA": ("AAAA 999", "AAA 999"),
    "UK": ("AA99 AAA",),
    "DE": ("A-AA 9999", "AA-A 999"),
    "FR": ("AA-999-AA",),
    "NL": ("99-AAA-9", "A-999-AA"),
    "IN": ("AA 99 AA 9999",),
    "AU": ("AAA99A", "9AA9AA"),
    "SG": ("SAA 9999 A",),
}
# product names as printed: (US and Canada, elsewhere)
PRODUCT = {
    "auto": (("Auto", "Personal Auto", "Car"), ("Motor", "Private Car", "Car")),
    "home": (("Homeowners", "Home"), ("Home", "Household", "Home Contents", "Buildings and Contents")),
    "travel": (("Travel", "Single Trip Travel", "Annual Travel"),) * 2,
}
# (option, cause as printed, what the claimant says happened)
INCIDENTS = {
    "auto": [
        (
            "collision",
            "Collision with another vehicle",
            "The car was struck from behind while waiting at traffic lights.",
        ),
        (
            "collision",
            "Rear-end collision",
            "The other car failed to stop in queuing traffic and hit the rear bumper.",
        ),
        ("collision", "Collision", "The insured driver collided with another car while turning in a narrow street."),
        ("theft", "Theft of vehicle", "The car was parked overnight on the street and was gone the next morning."),
        ("theft", "Vehicle stolen", "The car was taken from a supermarket car park; both keys are with the insured."),
        ("fire", "Vehicle fire", "Smoke came from the engine bay while driving and the fire service put it out."),
        ("fire", "Fire", "The parked car caught fire overnight; the cause is not yet known."),
        ("other", "Windscreen damage", "A stone thrown up by a lorry cracked the windscreen."),
        ("other", "Vandalism", "Paintwork scratched and a wing mirror broken while parked."),
        ("other", "Hail damage", "Roof and bonnet dented by hailstones."),
    ],
    "home": [
        ("water_damage", "Escape of water", "Water came through the kitchen ceiling from the bathroom above."),
        ("water_damage", "Burst pipe", "A pipe in the loft froze and split, soaking two bedroom ceilings."),
        ("water_damage", "Water damage", "A slow leak behind the dishwasher ruined the flooring and kitchen units."),
        ("fire", "Kitchen fire", "A pan fire spread to the extractor hood and the wall cupboards."),
        ("fire", "Fire", "An extension lead overheated and set the living room curtains alight."),
        (
            "theft",
            "Burglary",
            "The back door was forced while the house was empty; jewellery and a laptop were taken.",
        ),
        ("theft", "Theft from garden shed", "The shed lock was cut and two bicycles were taken."),
        ("other", "Accidental damage", "A television was knocked off its stand and the screen cracked."),
        ("other", "Subsidence", "Cracks have opened in the walls of the rear extension."),
        ("other", "Malicious damage", "The front windows were smashed by vandals overnight."),
    ],
    "travel": [
        (
            "injury",
            "Personal injury",
            "The insured fell on an icy path and broke a wrist; treated at a local hospital.",
        ),
        ("injury", "Sports injury", "The insured tore a knee ligament while hiking and needed surgery."),
        ("injury", "Accidental injury", "The insured slipped by the hotel pool and needed stitches to a head wound."),
        ("theft", "Theft of baggage", "A suitcase was taken from the hotel lobby during check-in."),
        ("theft", "Theft", "A wallet and phone were stolen on a crowded tram."),
        (
            "other",
            "Trip cancellation",
            "The outbound flight was cancelled by the airline and the trip could not go ahead.",
        ),
        ("other", "Delayed baggage", "Checked baggage arrived four days late; essentials were bought locally."),
        ("other", "Lost baggage", "The airline lost a checked suitcase on the outbound flight."),
    ],
}
LOSS = {
    ("auto", "collision"): (850, 12000),
    ("auto", "theft"): (4000, 28000),
    ("auto", "fire"): (2500, 22000),
    ("auto", "other"): (250, 3500),
    ("home", "water_damage"): (1200, 30000),
    ("home", "fire"): (3000, 85000),
    ("home", "theft"): (600, 14000),
    ("home", "other"): (400, 20000),
    ("travel", "injury"): (900, 40000),
    ("travel", "theft"): (250, 3200),
    ("travel", "other"): (150, 4500),
}
DEDUCTIBLES = {"auto": (100, 250, 300, 500, 1000), "home": (100, 250, 500, 1000), "travel": (50, 75, 100, 150)}
DESTINATIONS = (
    "Chamonix, France",
    "Bangkok, Thailand",
    "Lisbon, Portugal",
    "Cancún, Mexico",
    "Queenstown, New Zealand",
    "Dubrovnik, Croatia",
    "Zermatt, Switzerland",
    "Marrakesh, Morocco",
    "Kyoto, Japan",
    "Reykjavík, Iceland",
    "Cape Town, South Africa",
    "Barcelona, Spain",
    "Innsbruck, Austria",
    "Hanoi, Vietnam",
)
STATUS = {
    "open": ("Open", "Registered", "Open - registered"),
    "under_review": ("Under review", "Under assessment", "Under investigation"),
    "approved": ("Approved", "Accepted", "Approved for payment"),
    "denied": ("Declined", "Denied", "Rejected"),
    "closed": ("Closed", "Settled and closed", "Closed - settled"),
}
ADJ_TITLES = ("Claims Handler", "Loss Adjuster", "Senior Claims Adjuster", "Claims Assessor")
EMAIL_DOMAINS = ("gmail.com", "outlook.com", "yahoo.com", "proton.me", "icloud.com")


def _insurer(rng: random.Random, c: V.Country, avoid: str = "") -> str:
    while True:
        name = f"{rng.choice(V.COMPANY_A)} {rng.choice(INSURER_WORDS)}"
        if rng.random() < 0.6:
            name += f" {rng.choice(c.company_suffixes)}"
        if name.split()[0] != avoid:
            return name


def _other_person(rng: random.Random, *avoid: str) -> str:
    name = V.person_name(rng)
    while name in avoid:
        name = V.person_name(rng)
    return name


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    mstyle = rng.choice(c.money_styles)
    dstyle = rng.choice(c.date_styles)
    scale = 60.0 if c.code == "IN" else 1.0

    def money(x: float) -> str:
        return V.money_text(x, c, mstyle)

    def day(d: dt.date) -> str:
        return V.fmt_date(d, dstyle)

    v: dict[str, Value] = {}
    ptype = rng.choices(("auto", "home", "travel"), weights=(5, 4, 2))[0]
    kind, cause, desc = rng.choice(INCIDENTS[ptype])
    insurer = _insurer(rng, c)
    claimant = V.person_name(rng)
    adjuster = _other_person(rng, claimant)
    y = rng.randint(2024, 2026)
    loss = V.date_between(rng, dt.date(y, 1, 4), dt.date(y, 10, 31))
    reported = loss + dt.timedelta(days=rng.choice((0, 0, 1, 1, 2, 3, 6, 9)))
    taken = {loss, reported}

    def fresh(d: dt.date) -> dt.date:
        """A decoy date that never repeats the date of loss, the date reported or another decoy."""
        while d in taken:
            d += dt.timedelta(days=1)
        taken.add(d)
        return d

    v["insurer_name"] = Value(insurer, insurer)
    v["claimant_name"] = Value(claimant, claimant)
    for key, patterns in (("policy_number", POLICY_PATTERNS), ("claim_number", CLAIM_PATTERNS)):
        ref = V.ident(rng, rng.choice(patterns).replace("{y}", str(y)))
        v[key] = Value(ref, ref)
    v["policy_type"] = Value(ptype, rng.choice(PRODUCT[ptype][0 if c.code in ("US", "CA") else 1]))
    v["date_of_loss"] = Value(loss.isoformat(), day(loss))
    if rng.random() < 0.85:
        v["date_reported"] = Value(reported.isoformat(), day(reported))
    v["incident_type"] = Value(kind, cause)
    if ptype == "travel":
        place = rng.choice(DESTINATIONS)
    else:
        place = ", ".join(line for line in V.address(rng, c) if not line.startswith("Suite"))
    if cause != "Trip cancellation" and rng.random() < 0.9:  # a cancelled trip has no place of loss
        v["incident_location"] = Value(place, place)

    lo, hi = LOSS[(ptype, kind)]
    est = V.amount(rng, lo * scale, hi * scale, whole=rng.random() < 0.35)
    ded = float(
        rng.choice(
            [d * scale for d in DEDUCTIBLES[ptype] if d * scale * 2.5 <= est] or [DEDUCTIBLES[ptype][0] * scale]
        )
    )
    est = max(est, ded * 2.5)
    if rng.random() < 0.9:
        v["estimated_loss_amount"] = Value(round(est, 2), money(est))
    if rng.random() < 0.85:
        v["deductible_amount"] = Value(ded, money(ded))
    status = rng.choices(tuple(STATUS), weights=(2, 3, 3, 1, 2))[0]
    v["claim_status"] = Value(status, rng.choice(STATUS[status]))
    if status in ("approved", "closed"):
        # the agreed loss is always below the estimate, so payout + deductible never re-derives the estimate
        pay = round(est * rng.uniform(0.62, 0.95) - ded, 2)
        v["payout_amount"] = Value(pay, money(pay))
    elif status == "denied":
        v["payout_amount"] = Value(0.0, money(0.0))
    if rng.random() < (0.45 if status == "open" else 0.9):
        v["adjuster_name"] = Value(adjuster, adjuster)
    if ptype == "auto" and rng.random() < 0.9:
        plate = V.ident(rng, rng.choice(PLATES[c.code]))
        v["vehicle_registration"] = Value(plate, plate)
    if rng.random() < 0.6:
        tel = V.phone(rng, c)
        v["claimant_phone"] = Value(tel, tel)
    p_police = {"theft": 0.85, "collision": 0.45, "fire": 0.3}.get(kind, 0.0)
    if cause in ("Vandalism", "Malicious damage"):
        p_police = 0.5
    if rng.random() < p_police:
        ref = V.ident(rng, rng.choice(POLICE_PATTERNS).replace("{yy}", str(y)[2:]).replace("{y}", str(y)))
        v["police_report_number"] = Value(ref, ref)

    # ---- context: decoys and people who are not fields ----
    start = fresh(loss - dt.timedelta(days=rng.randint(20, 330)))
    end = fresh(start + dt.timedelta(days=364))
    trip = None
    if ptype == "travel":
        if cause == "Trip cancellation":
            out_day = fresh(loss + dt.timedelta(days=rng.randint(4, 40)))
        else:
            out_day = fresh(loss - dt.timedelta(days=rng.randint(1, 8)))
        back_day = fresh(max(out_day, loss) + dt.timedelta(days=rng.randint(4, 14)))
        trip = (day(out_day), day(back_day))
        if v["policy_type"].surface == "Single Trip Travel":  # cover runs for the trip (from booking, if cancelled)
            start, end = (start if cause == "Trip cancellation" else out_day), back_day
    prev = None
    if rng.random() < 0.3:
        py = y - rng.randint(1, 3)
        outcome = rng.choice(("paid", "paid", "declined", "withdrawn"))
        paid = money(V.amount(rng, 200 * scale, 6000 * scale)) if outcome == "paid" else ""
        prev = f"{V.ident(rng, rng.choice(CLAIM_PATTERNS).replace('{y}', str(py)))} ({py}), {outcome} {paid}".strip()
    tp = None
    if kind == "collision" and rng.random() < 0.75:
        tp = (
            _other_person(rng, claimant, adjuster),
            _insurer(rng, c, insurer.split()[0]),
            V.ident(rng, rng.choice(PLATES[c.code])),
        )
    limit = None
    if ptype == "home" and rng.random() < 0.6:
        cover = next((s for s in (25000, 40000, 60000, 150000, 250000, 400000) if s * scale >= est * 1.5), 500000)
        limit = (rng.choice(("Contents sum insured", "Buildings sum insured")), money(cover * scale))
    elif ptype == "travel" and rng.random() < 0.6:
        limit = rng.choice(
            (
                ("Medical expenses limit", money(rng.choice((2_000_000, 5_000_000)) * scale)),
                ("Baggage limit", money(rng.choice((1500, 2000, 3000)) * scale)),
            )
        )
    first, last = claimant.split(" ", 1)
    first_note = fresh(
        reported + dt.timedelta(days=rng.randint(1, 2))
    )  # first file note when the report date is unknown
    alloc = fresh(first_note + dt.timedelta(days=rng.randint(1, 4)))
    est_day = fresh(alloc + dt.timedelta(days=rng.randint(1, 9)))
    decided = fresh(est_day + dt.timedelta(days=rng.randint(3, 20)))
    last_event = decided if status in ("approved", "denied", "closed") else est_day
    ctx = {
        "country": c,
        "desc": desc,
        "pol_start": day(start),
        "pol_end": day(end),
        "trip": trip,
        "prev": prev,
        "tp": tp,
        "limit": limit,
        "witness": _other_person(rng, claimant, adjuster) if kind == "collision" and rng.random() < 0.3 else None,
        "premium": money(V.amount(rng, 280 * scale, 1900 * scale))
        if ptype != "travel" and rng.random() < 0.5
        else None,
        "broker": f"{rng.choice(V.COMPANY_A)} Insurance Brokers" if rng.random() < 0.3 else None,
        "excess": "deductible" if c.code in ("US", "CA") else rng.choice(("excess", "excess", "deductible")),
        "ins_addr": ", ".join(V.address(rng, c)),
        "ins_phone": V.phone(rng, c),
        "web": "www." + "".join(ch for ch in "".join(insurer.split()[:2]).lower() if ch.isalnum()) + ".com",
        "claimant_addr": None if ptype == "home" else V.address(rng, c),
        "email": f"{first}.{last}".lower().replace(" ", "").replace("'", "") + "@" + rng.choice(EMAIL_DOMAINS),
        "by_email": ptype == "home" or rng.random() < 0.25,
        "users": (V.ident(rng, "AA9999"), V.ident(rng, "AA9999")),
        "adj_title": rng.choice(ADJ_TITLES),
        "adjuster_in_body": rng.random() < 0.5,
        "first_note": day(first_note),
        "note_days": (day(alloc), day(est_day), day(decided)),
        "letter_date": day(fresh(last_event + dt.timedelta(days=rng.randint(0, 3)))),
        "sign_date": day(fresh(reported + dt.timedelta(days=rng.randint(0, 4)))),
        "print_date": day(fresh(last_event + dt.timedelta(days=rng.randint(1, 6)))),
        "next_date": day(fresh(last_event + dt.timedelta(days=rng.randint(5, 14)))),
    }
    return Record(v, ctx)


# ---------- shared pieces ----------


def _article(word: str) -> str:
    return f"an {word}" if word[0] in "aeiou" else f"a {word}"


# ---------- layouts (all of them are eval layouts: the family never appears in training) ----------


def claim_form(r: Record, rng: random.Random) -> str:
    """A completed notice-of-loss form: numbered sections of label/value lines and an office-use box."""
    x = r.context
    style = rng.choice(("colon", "aligned", "dots"))
    head = rng.choice(("SECTION {n} - {t}", "{n}. {t}", "Part {n}: {t}"))

    def section(n: int, title: str, pairs: list[tuple[str, str]]) -> list[str]:
        return ["", head.format(n=n, t=title.upper() if head.startswith("SECTION") else title)] + kv_lines(
            rng, pairs, style
        )

    out = [
        r.m("insurer_name"),
        x["ins_addr"],
        f"{pick(rng, 'Claims helpline', '24-hour claims line')}: {x['ins_phone']}",
        "",
        f"{r.m('policy_type')} {pick(rng, 'Insurance Claim Form', 'Claim Notification Form', 'Insurance - Notice of Loss')}",
        pick(
            rng,
            "Please answer every question. Incomplete forms may delay your claim.",
            "Complete this form in full and return it with copies of any receipts, estimates or reports.",
        ),
    ]
    pol = [
        ("Policy number", r.m("policy_number")),
        ("Claim number", r.m("claim_number")),
        ("Period of insurance", f"{x['pol_start']} to {x['pol_end']}"),
    ]
    if x["premium"]:
        pol.append(("Annual premium", x["premium"]))
    if x["broker"]:
        pol.append(("Arranged through broker", x["broker"]))
    out += section(1, "Policy details", pol)
    you = [("Full name of policyholder", r.m("claimant_name"))]
    if x["claimant_addr"]:
        you.append(("Correspondence address", ", ".join(x["claimant_addr"])))
    if r.has("claimant_phone"):
        you.append(("Daytime telephone", r.m("claimant_phone")))
    you += [("Email address", x["email"]), ("Claims in the last 5 years", x["prev"] or "None")]
    out += section(2, "About you", you)
    inc = [("Date of loss", r.m("date_of_loss"))]
    if r.has("date_reported"):
        inc.append(("Date first reported to us", r.m("date_reported")))
    inc.append(("Type of incident", r.m("incident_type")))
    if r.has("incident_location"):
        inc.append(("Where did it happen", r.m("incident_location")))
    if r.has("vehicle_registration"):
        inc.append(("Registration of your vehicle", r.m("vehicle_registration")))
    if x["trip"]:
        inc.append(("Booked trip dates", f"{x['trip'][0]} to {x['trip'][1]}"))
    if r.has("police_report_number"):
        inc.append(("Police report number", r.m("police_report_number")))
    inc.append(("Describe what happened", x["desc"]))
    if x["tp"]:
        inc += [
            ("Other driver", x["tp"][0]),
            ("Other driver's insurer", x["tp"][1]),
            ("Other driver's vehicle", x["tp"][2]),
        ]
    if x["witness"]:
        inc.append(("Independent witness", x["witness"]))
    out += section(3, "The incident", inc)
    val = [
        (
            "Estimated cost of the loss",
            r.m("estimated_loss_amount") if r.has("estimated_loss_amount") else "Not known yet",
        )
    ]
    if x["limit"]:
        val.append(x["limit"])
    out += section(4, "Value of your claim", val)
    office = [
        ("Claim status", r.m("claim_status")),
        ("Claims handler", r.m("adjuster_name") if r.has("adjuster_name") else "Not yet assigned"),
    ]
    if r.has("deductible_amount"):
        office.append((f"Policy {x['excess']}", r.m("deductible_amount")))
    if r.has("payout_amount"):
        office.append(("Amount payable", r.m("payout_amount")))
    out += section(5, "For office use only", office)
    out += [
        "",
        "Declaration",
        pick(
            rng,
            "I declare that the information above is true and complete, and I understand that a false or "
            "exaggerated claim may be refused.",
            "I confirm that these details are correct to the best of my knowledge and that I have not withheld "
            "anything relevant to this claim.",
        ),
        f"Signature: ______________________   Date signed: {x['sign_date']}",
    ]
    return "\n".join(out)


LETTER_OPENING = {
    "open": "Thank you for letting us know about your claim, which we have now registered.",
    "under_review": "We are writing to let you know how your claim is progressing.",
    "approved": "We are pleased to confirm that we have accepted your claim.",
    "denied": "We have finished assessing your claim and are sorry to tell you that it is not covered by your "
    "policy, because the damage described falls within the exclusions in your policy wording.",
    "closed": "Your claim has now been settled and we have closed our file.",
}


def claim_letter(r: Record, rng: random.Random) -> str:
    """A letter from the insurer: letterhead, a reference block, then prose whose content follows the claim status."""
    x = r.context
    ex = x["excess"]
    status = r.values["claim_status"].value
    out = [
        r.m("insurer_name"),
        x["ins_addr"],
        f"Telephone {x['ins_phone']}  |  {x['web']}",
        "",
        x["letter_date"],
        "",
        r.m("claimant_name"),
    ]
    out += [f"By email: {x['email']}"] if x["by_email"] else list(x["claimant_addr"])
    refs = [
        ("Claim reference", r.m("claim_number")),
        ("Policy number", r.m("policy_number")),
        ("Date of loss", r.m("date_of_loss")),
        ("Cause of loss", r.m("incident_type")),
    ]
    if r.has("incident_location"):
        refs.append(("Location", r.m("incident_location")))
    if r.has("vehicle_registration"):
        refs.append(("Vehicle", r.m("vehicle_registration")))
    out += ["", f"Re: your {r.m('policy_type')} insurance claim"] + kv_lines(rng, refs, "colon")
    out += ["", f"Dear {r.m('claimant_name')},", ""]
    p1 = [r.alt("claim_status", LETTER_OPENING[status]), f"Claim status: {r.m('claim_status')}."]
    if r.has("date_reported"):
        p1.append(f"You first reported this loss to us on {r.m('date_reported')}.")
    p2 = []
    if r.has("estimated_loss_amount"):
        p2.append(f"Your estimate of the loss is {r.m('estimated_loss_amount')}.")
    if r.has("deductible_amount"):
        p2.append(f"Your policy carries {_article(ex)} of {r.m('deductible_amount')} for this type of claim.")
    if status == "approved":
        p2.append(
            f"After deducting your {ex}, we will pay you {r.m('payout_amount')}, which should reach your bank "
            f"account within five working days."
        )
    elif status == "closed":
        p2.append(f"We paid you {r.m('payout_amount')}, net of your {ex}, in full and final settlement.")
    elif status == "denied":
        p2.append(f"The amount payable under this claim is therefore {r.m('payout_amount')}.")
    p3 = []
    sign_adjuster = r.has("adjuster_name") and not x["adjuster_in_body"]
    if r.has("adjuster_name") and x["adjuster_in_body"]:
        p3.append(f"Your claim is being handled by {r.m('adjuster_name')}, who will be your main point of contact.")
    if r.has("police_report_number"):
        p3.append(f"We have noted police reference {r.m('police_report_number')} on your file.")
    if x["tp"]:
        p3.append(f"We have also contacted {x['tp'][1]}, the insurer of the other driver, {x['tp'][0]}.")
    if x["trip"]:
        p3.append(f"Your booked trip dates are {x['trip'][0]} to {x['trip'][1]}.")
    if rng.random() < 0.5:
        p3.append(f"Your policy runs from {x['pol_start']} to {x['pol_end']}.")
    if x["prev"] and rng.random() < 0.5:
        p3.append(f"Our records also show an earlier claim: {x['prev']}.")
    if r.has("claimant_phone"):
        p3.append(f"If we need to speak to you, we will call you on {r.m('claimant_phone')}.")
    out += [" ".join(p) for p in (p1, p2, p3) if p]
    out += [
        "",
        pick(
            rng,
            "Please quote your claim reference whenever you contact us.",
            "If anything in this letter is unclear, please call us on the number above.",
        ),
        "",
        "Yours sincerely,",
        "",
    ]
    out += [r.m("adjuster_name"), x["adj_title"]] if sign_adjuster else ["Customer Claims Team"]
    return "\n".join(out)


NOTE_DECISION = {
    "open": "Photos and receipts requested from insd.",
    "under_review": "Investigation ongoing; further documents requested from insd.",
    "approved": "Claim accepted. Settlement authorised: {pay} after {ex}.",
    "closed": "Payment of {pay} (after {ex}) issued. File closed.",
    "denied": "Declined: loss falls within a policy exclusion. Amount payable {pay}. Decline letter sent.",
}


def file_notes(r: Record, rng: random.Random) -> str:
    """A claims system's file-note printout: a terse header, then dated, timed entries by user code."""
    x = r.context
    status = r.values["claim_status"].value
    u1, u2 = x["users"]
    first = [
        pick(
            rng,
            "FNOL taken by phone.",
            "FNOL received through the online form.",
            "First notification received from insd.",
        )
        if r.has("date_reported")
        else pick(rng, "File passed over from the intake team.", "File picked up from the new-claims queue."),
        f"Cause of loss: {r.m('incident_type')}.",
        f"Date of loss {r.m('date_of_loss')}.",
    ]
    if r.has("incident_location"):
        first.append(f"Loss location: {r.m('incident_location')}.")
    first.append(f"Insd says: {x['desc']}")
    cover = [f"Cover confirmed, policy in force {x['pol_start']} to {x['pol_end']}."]
    if r.has("deductible_amount"):
        cover.append(f"{x['excess'].capitalize()} on this section: {r.m('deductible_amount')}.")
    if x["prev"]:
        cover.append(f"Prior claim on file: {x['prev']}.")
    day1 = [" ".join(first), " ".join(cover)]
    veh = []
    if r.has("vehicle_registration"):
        veh.append(f"Insd vehicle {r.m('vehicle_registration')}.")
    if x["tp"]:
        veh.append(f"TP driver {x['tp'][0]}, TP insurer {x['tp'][1]}, TP vehicle {x['tp'][2]}.")
    if x["witness"]:
        veh.append(f"Witness: {x['witness']}.")
    if veh:
        day1.append(" ".join(veh))
    day2 = [
        f"Allocated to {r.m('adjuster_name')} ({x['adj_title']}). Diary 7 days."
        if r.has("adjuster_name")
        else "Not yet allocated; waiting in the adjuster queue."
    ]
    if r.has("police_report_number"):
        day2.append(f"Police report ref {r.m('police_report_number')} received.")
    days = [
        (r.m("date_reported") if r.has("date_reported") else x["first_note"], u1, day1),
        (x["note_days"][0], u2, day2),
    ]
    if r.has("estimated_loss_amount"):
        days.append((x["note_days"][1], u2, [f"Estimate from insd received: {r.m('estimated_loss_amount')}."]))
    pay = r.m("payout_amount") if r.has("payout_amount") else ""
    days.append((x["note_days"][2], u2, [NOTE_DECISION[status].format(pay=pay, ex=x["excess"])]))

    out = [
        f"{r.m('insurer_name')} - {pick(rng, 'ClaimCentre', 'Claims Workbench', 'CLMS')} - FILE NOTES",
        f"Claim {r.m('claim_number')} | Policy {r.m('policy_number')} | LOB {r.m('policy_type')}",
        f"Insd {r.m('claimant_name')}" + (f" | Tel {r.m('claimant_phone')}" if r.has("claimant_phone") else ""),
        f"Current status: {r.m('claim_status')}",
        "=" * 72,
    ]
    width = max(vlen(d) for d, _, _ in days)
    for d, user, entries in days:
        times = sorted(f"{rng.randint(8, 17):02d}:{rng.randint(0, 59):02d}" for _ in entries)
        for i, (t, text) in enumerate(zip(times, entries, strict=True)):
            out.append(f"{pad(d if i == 0 else '', width)}  {t}  {user}  {text}")
    out += ["=" * 72, f"End of notes. {len(days)} days, {sum(len(e) for _, _, e in days)} entries."]
    return "\n".join(out)


NEXT_LABEL = {
    "open": "Next update expected",
    "under_review": "Next update expected",
    "approved": "Payment expected by",
    "denied": "Decision letter sent",
    "closed": "Claim closed on",
}
PAY_LABEL = {"approved": "Payment due to you", "closed": "Paid to you", "denied": "Amount payable"}


def claim_tracker(r: Record, rng: random.Random) -> str:
    """A printed customer-portal page: a two-column summary, a key-dates table and a money table."""
    x = r.context
    status = r.values["claim_status"].value
    out = [
        f"{r.m('insurer_name')}  |  {pick(rng, 'Track your claim', 'Online claim tracker', 'My claims')}",
        f"Printed from the customer portal on {x['print_date']}",
        "",
    ]
    left = [
        f"Claim reference: {r.m('claim_number')}",
        f"Policy number: {r.m('policy_number')}",
        f"Policyholder: {r.m('claimant_name')}",
    ]
    if r.has("claimant_phone"):
        left.append(f"Contact phone: {r.m('claimant_phone')}")
    right = [
        f"Cover: {r.m('policy_type')}",
        f"Claim status: {r.m('claim_status')}",
        f"Your handler: {r.m('adjuster_name') if r.has('adjuster_name') else 'to be confirmed'}",
    ]
    if r.has("vehicle_registration"):
        right.append(f"Vehicle: {r.m('vehicle_registration')}")
    out += two_columns(left, right, gap=rng.randint(6, 14))
    rows = [["Incident date", r.m("date_of_loss")]]
    if r.has("date_reported"):
        rows.append(["Reported to us", r.m("date_reported")])
    rows.append([NEXT_LABEL[status], x["next_date"]])
    tstyle = rng.choice(("pipe", "spaces"))
    out += ["", "Key dates"] + table(rng, ["Milestone", "Date"], rows, style=tstyle)
    out += ["", "What happened", f"Type: {r.m('incident_type')}"]
    if r.has("incident_location"):
        out.append(f"Location: {r.m('incident_location')}")
    if r.has("police_report_number"):
        out.append(f"Police report: {r.m('police_report_number')}")
    out.append(f"Your description: {x['desc']}")
    if x["tp"]:
        out.append(f"Other party: {x['tp'][0]}, insured by {x['tp'][1]} (vehicle {x['tp'][2]})")
    if x["trip"]:
        out.append(f"Trip: {x['trip'][0]} - {x['trip'][1]}")
    money = []
    if r.has("estimated_loss_amount"):
        money.append(["Estimated loss", r.m("estimated_loss_amount")])
    if r.has("deductible_amount"):
        money.append([f"Your {x['excess']}", r.m("deductible_amount")])
    if r.has("payout_amount"):
        money.append([PAY_LABEL[status], r.m("payout_amount")])
    if x["limit"]:
        money.append(list(x["limit"]))
    if x["premium"]:
        money.append(["Annual premium", x["premium"]])
    if money:
        out += ["", "Money"] + table(rng, ["Item", "Amount"], money, style=tstyle)
    out += [
        "",
        pick(
            rng,
            "Need to send us something? Use 'Upload documents' on the claim page.",
            "Messages from your handler appear in your portal inbox.",
        ),
    ]
    return "\n".join(out)


FAMILY = Family(
    "insurance_claim",
    FIELDS,
    sample,
    train_skins=(claim_form, claim_letter),
    eval_skins=(file_notes, claim_tracker),
    eval_only=True,
)
