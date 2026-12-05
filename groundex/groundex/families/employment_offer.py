"""Job offers: offer letters, offer summaries and the records behind them, with the terms of a new hire's job."""

from __future__ import annotations

import datetime as dt
import random
import re

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pick, table

FIELDS = (
    FieldSpec(
        "candidate_name",
        "string",
        ("candidate_name", "candidate", "offer_recipient"),
        ("Name of the person the job is offered to.",),
    ),
    FieldSpec(
        "company_name",
        "string",
        ("company_name", "hiring_company", "employer_name"),
        ("Name of the company making the offer.", "The employer offering the job."),
    ),
    FieldSpec(
        "job_title",
        "string",
        ("job_title", "position_title", "role_offered"),
        ("Title of the position offered; not the manager's or the signatory's title.",),
    ),
    FieldSpec(
        "department",
        "string",
        ("department", "department_name", "division"),
        ("Department or division the offered position belongs to.",),
    ),
    FieldSpec(
        "employment_type",
        "enum",
        ("employment_type", "contract_type", "position_type"),
        ("Type of employment offered: full_time, part_time, contract (fixed-term) or internship.",),
        options=("full_time", "part_time", "contract", "internship"),
    ),
    FieldSpec(
        "start_date",
        "date",
        ("start_date", "commencement_date", "first_day"),
        ("First day of employment.", "Date the new hire starts work."),
    ),
    FieldSpec(
        "annual_base_salary",
        "number",
        ("annual_base_salary", "base_salary", "yearly_salary"),
        (
            "Annual base salary offered, as the yearly figure stated; not a bonus, equity, total compensation "
            "(CTC) or a monthly stipend.",
        ),
    ),
    FieldSpec(
        "signing_bonus",
        "number",
        ("signing_bonus", "sign_on_bonus", "joining_bonus"),
        ("One-time signing (joining) bonus; not an annual or target bonus and not a relocation allowance.",),
    ),
    FieldSpec(
        "probation_months",
        "integer",
        ("probation_months", "probation_period_months", "probationary_period"),
        ("Length of the probationary period in months.",),
    ),
    FieldSpec(
        "weekly_hours",
        "number",
        ("weekly_hours", "hours_per_week", "contracted_hours"),
        ("Contracted working hours per week.",),
    ),
    FieldSpec(
        "work_location",
        "string",
        ("work_location", "place_of_work", "office_location"),
        (
            "Where the employee will work, as stated (office address, city or remote); not the company's "
            "letterhead address.",
        ),
    ),
    FieldSpec(
        "manager_name",
        "string",
        ("manager_name", "reporting_manager", "reports_to"),
        ("Name of the person the new hire will report to; not the recruiter, HR contact or signatory.",),
    ),
    FieldSpec(
        "offer_expiry_date",
        "date",
        ("offer_expiry_date", "offer_deadline", "accept_by_date"),
        ("Date by which the offer must be accepted, after which it lapses.",),
    ),
    FieldSpec(
        "vacation_days",
        "integer",
        ("vacation_days", "annual_leave_days", "paid_time_off_days"),
        ("Paid vacation or annual leave days per year, excluding public holidays and sick days.",),
    ),
    FieldSpec(
        "notice_period_weeks",
        "integer",
        ("notice_period_weeks", "notice_weeks", "termination_notice_weeks"),
        ("Notice period in weeks to end the employment after any probation; not the notice during probation.",),
    ),
    FieldSpec(
        "offer_date",
        "date",
        ("offer_date", "letter_date", "date_of_offer"),
        ("Date the offer was made (the date of the letter); not the interview or start date.",),
    ),
)

_TYPE_TEXT = {
    "full_time": ("full-time", "full time", "permanent full-time", "regular, full-time"),
    "part_time": ("part-time", "part time", "permanent part-time"),
    "contract": ("fixed-term contract", "contract", "12-month fixed-term contract"),
    "internship": ("internship", "paid internship"),
}
_STD_HOURS = {
    "US": (40.0,),
    "UK": (37.5, 40.0, 35.0),
    "DE": (40.0, 38.5, 39.0),
    "FR": (35.0,),
    "NL": (40.0, 36.0, 38.0),
    "IN": (45.0, 48.0, 40.0),
    "CA": (37.5, 40.0),
    "AU": (38.0,),
    "SG": (44.0, 40.0),
}
_SALARY = {
    "US": (55000, 220000, 1000),
    "UK": (28000, 120000, 500),
    "DE": (45000, 110000, 1000),
    "FR": (35000, 90000, 500),
    "NL": (40000, 95000, 500),
    "IN": (600000, 6000000, 10000),
    "CA": (55000, 160000, 1000),
    "AU": (70000, 190000, 1000),
    "SG": (48000, 180000, 1000),
}
_VACATION = {
    "US": (10, 25),
    "UK": (25, 30),
    "DE": (26, 30),
    "FR": (25, 27),
    "NL": (20, 26),
    "IN": (18, 24),
    "CA": (10, 20),
    "AU": (20, 20),
    "SG": (14, 21),
}
_HOLIDAYS = {"US": 11, "UK": 8, "DE": 10, "FR": 11, "NL": 8, "IN": 12, "CA": 10, "AU": 10, "SG": 11}
_NOTICE = {
    "US": (2,),
    "UK": (4, 8, 12),
    "DE": (4, 6, 12),
    "FR": (4, 8, 12),
    "NL": (4, 8),
    "IN": (4, 8, 12),
    "CA": (2, 4),
    "AU": (4,),
    "SG": (4, 8),
}
_PROBATION = {
    "US": (3,),
    "UK": (3, 6),
    "DE": (6, 3),
    "FR": (2, 3, 4),
    "NL": (1, 2),
    "IN": (3, 6),
    "CA": (3,),
    "AU": (3, 6),
    "SG": (3, 6),
}
_CITY = {
    "US": ["Austin, TX", "Denver, CO", "Raleigh, NC", "Boston, MA", "Seattle, WA", "Chicago, IL"],
    "UK": ["London", "Manchester", "Leeds", "Bristol", "Edinburgh"],
    "DE": ["Berlin", "München", "Hamburg", "Köln"],
    "FR": ["Paris", "Lyon", "Toulouse", "Nantes"],
    "NL": ["Amsterdam", "Utrecht", "Rotterdam", "Eindhoven"],
    "IN": ["Bengaluru", "Pune", "Hyderabad", "Gurugram", "Chennai"],
    "CA": ["Toronto, ON", "Vancouver, BC", "Calgary, AB", "Ottawa, ON"],
    "AU": ["Sydney NSW", "Melbourne VIC", "Brisbane QLD"],
    "SG": ["Singapore"],
}
_COUNTRY = {
    "US": "United States",
    "UK": "United Kingdom",
    "DE": "Germany",
    "FR": "France",
    "NL": "the Netherlands",
    "IN": "India",
    "CA": "Canada",
    "AU": "Australia",
    "SG": "Singapore",
}
_JOBS = {  # title: (seniority 0-2, which sets the salary band; departments the job sits in)
    "Senior Analyst": (1, ("Finance", "Operations", "Marketing", "Procurement")),
    "Account Executive": (1, ("Sales",)),
    "Software Developer": (1, ("Information Technology", "Platform", "Research & Development")),
    "Project Coordinator": (0, ("Operations", "Facilities", "Marketing", "Production")),
    "Data Engineer": (2, ("Information Technology", "Platform", "Research & Development")),
    "Product Manager": (2, ("Platform", "Research & Development", "Marketing")),
    "Business Analyst": (1, ("Finance", "Operations", "Information Technology", "Procurement")),
    "UX Designer": (1, ("Platform", "Marketing", "Research & Development")),
    "Recruiter": (0, ("Human Resources",)),
    "Solutions Architect": (2, ("Information Technology", "Platform", "Sales")),
    "Office Administrator": (0, ("Facilities", "Operations", "Human Resources")),
    "Machine Learning Engineer": (2, ("Research & Development", "Platform")),
    "Technical Writer": (0, ("Research & Development", "Customer Support", "Platform")),
    "Lab Technician": (0, ("Research & Development", "Quality Assurance", "Production")),
    "Content Strategist": (1, ("Marketing",)),
    "Accountant": (1, ("Finance",)),
    "Graphic Designer": (0, ("Marketing",)),
    "Scrum Master": (1, ("Platform", "Information Technology")),
    "Paralegal": (0, ("Legal",)),
    "Site Reliability Engineer": (2, ("Platform", "Information Technology")),
    "Helpdesk Specialist": (0, ("Customer Support", "Information Technology")),
    "Fleet Planner": (1, ("Logistics", "Operations")),
    "Contracts Manager": (2, ("Legal", "Procurement")),
    "Test Engineer": (1, ("Quality Assurance", "Platform")),
}
_BOSS_TITLES = ["Director", "Senior Manager", "Team Lead", "Head of Department", "Vice President", "Group Manager"]
_HR_TITLES = [
    "Talent Acquisition Partner",
    "HR Business Partner",
    "People Operations Manager",
    "Head of People",
    "Recruitment Lead",
]
_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 6: "six", 8: "eight", 12: "twelve"}


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    cc = c.code
    style = rng.choice(c.money_styles)
    ds = rng.choice(c.date_styles)
    lo, hi, step = _SALARY[cc]

    def money(x: float) -> str:  # offers state whole amounts: "$95,000", "65.000 €"
        return re.sub(r"[.,]00(?=\D*$)", "", V.money_text(x, c, style))

    def date(d: dt.date) -> Value:
        return Value(d.isoformat(), V.fmt_date(d, ds))

    people: list[str] = []

    def person() -> str:
        name = V.person_name(rng)
        while name in people:
            name = V.person_name(rng)
        people.append(name)
        return name

    def count(n: int, words: bool) -> Value:
        return Value(n, _WORDS[n] if words and n in _WORDS and rng.random() < 0.35 else str(n))

    v: dict[str, Value] = {}
    company, cand = V.company_name(rng, c), person()
    v["company_name"], v["candidate_name"] = Value(company, company), Value(cand, cand)
    etype = rng.choices(["full_time", "part_time", "contract", "internship"], [60, 15, 15, 10])[0]
    job = rng.choice(list(_JOBS))
    tier, depts = _JOBS[job]
    title = job + (" Intern" if etype == "internship" else "")
    v["job_title"] = Value(title, title)
    v["employment_type"] = Value(etype, rng.choice(_TYPE_TEXT[etype]))
    if rng.random() < 0.6:
        dept = rng.choice(depts)
        v["department"] = Value(dept, dept)
    offer = V.date_between(rng, dt.date(2024, 1, 8), dt.date(2026, 11, 20))
    start = offer + dt.timedelta(days=rng.randint(14, 70))
    start += dt.timedelta(days=(7 - start.weekday()) % 7)
    if rng.random() < 0.85:
        v["offer_date"] = date(offer)
    if rng.random() < 0.9:
        v["start_date"] = date(start)
    if rng.random() < 0.75:
        v["offer_expiry_date"] = date(offer + dt.timedelta(days=rng.choice([5, 7, 7, 10, 14])))
    std = rng.choice(_STD_HOURS[cc])
    hours = {"part_time": rng.choice([16.0, 20.0, 22.5, 24.0, 25.0, 30.0]), "internship": rng.choice([std, 20.0])}.get(
        etype, std
    )
    if rng.random() < 0.75:
        v["weekly_hours"] = Value(hours, f"{hours:g}")
    band = (hi - lo) // 3
    fte = float(rng.randint((lo + tier * band) // step, (lo + (tier + 1) * band) // step) * step)
    salary = fte if etype != "part_time" else float(round(fte * hours / std / step) * step)
    stipend = None
    if etype == "internship":  # interns get a monthly stipend, not an annual salary
        stipend = float(round(lo / 12 * rng.uniform(0.5, 0.9) / (step / 10)) * (step / 10))
    else:
        v["annual_base_salary"] = Value(salary, money(salary))
    if rng.random() < {"full_time": 0.4, "part_time": 0.1, "contract": 0.1, "internship": 0.15}[etype]:
        bonus = float(round((stipend or salary * 0.1) * rng.uniform(0.4, 1.2) / (step / 2)) * (step / 2))
        v["signing_bonus"] = Value(bonus, money(bonus))
    if rng.random() < {"full_time": 0.7, "part_time": 0.6, "contract": 0.3, "internship": 0.0}[etype]:
        v["probation_months"] = count(rng.choice(_PROBATION[cc]), True)
    kind = rng.choice(["address", "city", "city", "remote"])
    if rng.random() < 0.8:
        loc = {
            "address": lambda: ", ".join(V.address(rng, c)),
            "city": lambda: rng.choice(_CITY[cc]),
            "remote": lambda: f"Remote ({_COUNTRY[cc].replace('the ', '')})",
        }[kind]()
        v["work_location"] = Value(loc, loc)
    if rng.random() < 0.7:
        boss = person()
        v["manager_name"] = Value(boss, boss)
    if rng.random() < (0.3 if etype == "internship" else 0.75):
        v["vacation_days"] = count(rng.randint(*_VACATION[cc]), False)
    if etype != "internship" and rng.random() < (0.4 if etype == "contract" else 0.65):
        v["notice_period_weeks"] = count(rng.choice(_NOTICE[cc]), True)
    ctx = {
        "country": c,
        "money": money,
        "kind": kind,
        "stipend": stipend,
        "fte": fte if etype == "part_time" and "weekly_hours" in v and rng.random() < 0.5 else None,
        "co_addr": V.address(rng, c),
        "cand_addr": V.address(rng, c) if rng.random() < 0.6 else None,
        "hr": person(),
        "hr_title": rng.choice(_HR_TITLES),
        "boss_title": rng.choice(_BOSS_TITLES),
        "ref": V.ident(rng, f"OFR-{offer.year}-9999") if rng.random() < 0.6 else None,
        "interview": (person(), V.fmt_date(offer - dt.timedelta(days=rng.randint(3, 21)), ds))
        if rng.random() < 0.4
        else None,
        "review": V.fmt_date(dt.date(start.year + 1, rng.choice([1, 4, 7]), 1), ds) if rng.random() < 0.35 else None,
        "target": rng.choice([5, 8, 10, 12, 15, 20]) if etype != "internship" and rng.random() < 0.45 else None,
        "equity": rng.choice([500, 1000, 1200, 2500, 4000, 10000])
        if etype == "full_time" and rng.random() < 0.3
        else None,
        "relocation": money(float(rng.randint(2, 10) * step)) if rng.random() < 0.15 else None,
        "holidays": _HOLIDAYS[cc] if rng.random() < 0.4 else None,
        "sick": rng.choice([5, 6, 8, 10, 12]) if rng.random() < 0.3 else None,
        "parental": rng.choice([12, 16, 18, 26]) if rng.random() < 0.2 else None,
        "probation_notice": rng.choice(["one week’s", "two weeks’", "1 week’s"]) if "probation_months" in v else None,
        "hybrid": rng.choice(["one day", "two days", "three days"])
        if kind != "remote" and rng.random() < 0.4
        else None,
        "pay_cycle": rng.choice(
            ["monthly", "in twelve equal monthly instalments"]
            if cc != "US"
            else ["bi-weekly", "semi-monthly", "monthly"]
        ),
    }
    return Record(v, ctx)


# ---------- shared pieces ----------


def _n(r: Record, key: str, unit: str) -> str:
    """A marked count with its unit, singular or plural."""
    return f"{r.m(key)} {unit}{'' if r.values[key].value == 1 else 's'}"


def _loc_phrase(r: Record) -> str:
    return {"address": "at ", "city": "in ", "remote": ""}[r.context["kind"]] + r.m("work_location")


def _bonus_bits(r: Record) -> list[tuple[str, str]]:
    """Decoy compensation items, as (kind, text) for each skin to phrase in its own way."""
    c = r.context
    out = []
    if c["target"]:
        out.append(("target", f"{c['target']}%"))
    if c["equity"]:
        out.append(("equity", f"{c['equity']:,}"))
    if c["relocation"]:
        out.append(("relocation", c["relocation"]))
    if c["review"]:
        out.append(("review", c["review"]))
    return out


_LETTER_CONDITIONS = [
    "This offer is conditional on satisfactory references and proof of your right to work.",
    "The offer is subject to a background check, which we will start once you accept.",
    "Your employment will also be governed by the staff handbook, as amended from time to time.",
    "Please treat the contents of this letter as confidential.",
]
_SUMMARY_NOTES = [
    "This summary is not a contract; the signed offer letter prevails.",
    "Offer subject to reference and right-to-work checks.",
    "Benefits are described in the attached benefits guide.",
    "Figures are gross, before statutory deductions.",
]


# ---------- train skins ----------


def formal_letter(r: Record, rng: random.Random) -> str:
    c = r.context
    out = [r.m("company_name"), *c["co_addr"], ""]
    if c["ref"]:
        out.append(f"Our ref: {c['ref']}")
    if r.has("offer_date"):
        out.append(r.m("offer_date"))
    out += ["", pick(rng, "PRIVATE AND CONFIDENTIAL", "Private & Confidential"), r.m("candidate_name")]
    out += (c["cand_addr"] or []) + [
        "",
        f"Dear {r.m('candidate_name')},",
        "",
        f"{pick(rng, 'Offer of employment', 'Re: Offer of employment')}: {r.m('job_title')}",
        "",
    ]
    p = [f"Thank you for meeting {c['interview'][0]} on {c['interview'][1]}."] if c["interview"] else []
    dept = f" in the {r.m('department')} department" if r.has("department") else ""
    p.append(f"{r.m('company_name')} is delighted to offer you the position of {r.m('job_title')}{dept}.")
    when = f", starting on {r.m('start_date')}" if r.has("start_date") else ", with a start date to be agreed with you"
    p.append(f"This is a {r.m('employment_type')} position{when}.")
    out += [" ".join(p), ""]
    if r.has("annual_base_salary"):
        fte = f" (full-time equivalent {c['money'](c['fte'])})" if c["fte"] else ""
        p = [f"Your annual base salary will be {r.m('annual_base_salary')}{fte}, paid {c['pay_cycle']} in arrears."]
    else:
        p = [f"You will receive a monthly stipend of {c['money'](c['stipend'])}."]
    if r.has("signing_bonus"):
        p.append(
            f"You will also receive a one-time signing bonus of {r.m('signing_bonus')}, paid with your first salary."
        )
    say = {
        "target": "You will be eligible for an annual performance bonus with a target of {} of base salary.",
        "equity": "Subject to board approval, you will be granted {} restricted stock units vesting over four years.",
        "relocation": "We will reimburse relocation expenses of up to {}.",
        "review": "Your salary will next be reviewed on {}.",
    }
    p += [say[kind].format(text) for kind, text in _bonus_bits(r)]
    out += [" ".join(p), ""]
    p = []
    if r.has("weekly_hours"):
        p.append(f"Your normal working hours will be {r.m('weekly_hours')} hours per week.")
    if r.has("work_location"):
        home = f", with up to {c['hybrid']} a week working from home" if c["hybrid"] else ""
        p.append(f"You will be based {_loc_phrase(r)}{home}.")
    if r.has("manager_name"):
        p.append(f"You will report to {r.m('manager_name')}, {c['boss_title']}.")
    if r.has("probation_months"):
        p.append(
            f"Your employment is subject to a probationary period of {_n(r, 'probation_months', 'month')}, during "
            f"which either party may end the employment with {c['probation_notice']} notice."
        )
    if r.has("vacation_days"):
        hol = f", in addition to {c['holidays']} public holidays" if c["holidays"] else ""
        p.append(f"You will be entitled to {r.m('vacation_days')} days of paid vacation per year{hol}.")
    elif c["holidays"]:
        p.append(f"You will also receive {c['holidays']} paid public holidays per year.")
    if c["sick"]:
        p.append(f"You may take up to {c['sick']} paid sick days a year.")
    if r.has("notice_period_weeks"):
        after = " once the probationary period is over" if r.has("probation_months") else ""
        p.append(
            f"Either party may end the employment by giving {r.m('notice_period_weeks')} weeks’ written notice{after}."
        )
    if c["parental"]:
        p.append(f"Our parental leave policy provides {c['parental']} weeks of paid leave.")
    if p:
        out += [" ".join(p), ""]
    out += [" ".join(rng.sample(_LETTER_CONDITIONS, 2)), ""]
    if r.has("offer_expiry_date"):
        out.append(
            f"Please sign and return a copy of this letter by {r.m('offer_expiry_date')}; after that date this "
            "offer will lapse."
        )
    else:
        out.append("Please sign and return a copy of this letter to confirm your acceptance.")
    out += [
        "",
        pick(rng, "Yours sincerely,", "Kind regards,"),
        "",
        c["hr"],
        c["hr_title"],
        r.m("company_name"),
        "",
        "I accept this offer of employment on the terms set out above.",
        "Signed: ____________________   Date: ____________",
    ]
    return "\n".join(out)


def offer_summary(r: Record, rng: random.Random) -> str:
    c, money = r.context, r.context["money"]
    rows = [(pick(rng, "Candidate", "Name"), r.m("candidate_name")), ("Position", r.m("job_title"))]
    if r.has("department"):
        rows.append(("Department", r.m("department")))
    rows.append((pick(rng, "Employment type", "Contract type"), r.m("employment_type")))
    rows.append(("Start date", r.m("start_date") if r.has("start_date") else "To be confirmed"))
    if r.has("annual_base_salary"):
        rows.append((pick(rng, "Base salary (annual)", "Annual base salary"), r.m("annual_base_salary")))
    else:
        rows.append(("Monthly stipend", money(c["stipend"])))
    if c["fte"]:
        rows.append(("Full-time equivalent salary", money(c["fte"])))
    if r.has("signing_bonus"):
        rows.append((pick(rng, "Signing bonus", "Sign-on bonus"), r.m("signing_bonus")))
    say = {
        "target": ("Annual bonus target", "{} of base salary"),
        "equity": ("Equity", "{} RSUs, 4-year vesting"),
        "relocation": ("Relocation allowance", "{}"),
        "review": ("First salary review", "{}"),
    }
    rows += [(say[kind][0], say[kind][1].format(text)) for kind, text in _bonus_bits(r)]
    if r.has("weekly_hours"):
        rows.append((pick(rng, "Weekly hours", "Hours per week"), r.m("weekly_hours")))
    if r.has("work_location"):
        home = f" (hybrid, {c['hybrid']} a week at home)" if c["hybrid"] else ""
        rows.append(("Work location", r.m("work_location") + home))
    if r.has("manager_name"):
        rows.append(("Reports to", f"{r.m('manager_name')}, {c['boss_title']}"))
    if r.has("probation_months"):
        rows.append(("Probation", _n(r, "probation_months", "month")))
        rows.append(("Notice during probation", c["probation_notice"].replace("’s", "").rstrip("’")))
    if r.has("vacation_days"):
        rows.append(
            (
                pick(rng, "Annual leave", "Paid vacation"),
                f"{r.m('vacation_days')} days per year"
                + (f" plus {c['holidays']} public holidays" if c["holidays"] else ""),
            )
        )
    elif c["holidays"]:
        rows.append(("Public holidays", f"{c['holidays']} days"))
    if c["sick"]:
        rows.append(("Sick leave", f"{c['sick']} days per year"))
    if r.has("notice_period_weeks"):
        rows.append(
            (
                "Notice period",
                f"{r.m('notice_period_weeks')} weeks" + (" (after probation)" if r.has("probation_months") else ""),
            )
        )
    if c["parental"]:
        rows.append(("Parental leave", f"{c['parental']} weeks paid"))
    if r.has("offer_date"):
        rows.append(("Offer date", r.m("offer_date")))
    if r.has("offer_expiry_date"):
        rows.append((pick(rng, "Offer valid until", "Accept by"), r.m("offer_expiry_date")))
    if c["interview"]:
        rows.append(("Final interview", f"{c['interview'][1]} with {c['interview'][0]}"))
    out = [
        r.m("company_name"),
        pick(rng, "OFFER SUMMARY", "Summary of Offer Terms", "Offer of Employment - Key Terms"),
        "",
    ]
    if c["ref"]:
        out.append(f"Reference: {c['ref']}")
    if rng.random() < 0.5:
        out += table(rng, ["Term", "Detail"], [[a, b] for a, b in rows], style=rng.choice(["pipe", "spaces"]))
    else:
        out += kv_lines(rng, rows)
    out += ["", "Conditions:"] + [f"- {t}" for t in rng.sample(_SUMMARY_NOTES, 2)]
    out += ["", f"Prepared by {c['hr']}, {c['hr_title']}"]
    return "\n".join(out)


def recruiter_email(r: Record, rng: random.Random) -> str:
    c, money = r.context, r.context["money"]
    out = [
        f"From: {c['hr']} <{V.email_for(rng, c['hr'], r.values['company_name'].value)}>",
        f"To: {r.m('candidate_name')}",
        f"Subject: {pick(rng, 'Your offer', 'Offer details', 'Good news')} - {r.m('job_title')}",
        "",
        pick(rng, "Hi,", "Hello,", "Hello again,"),
        "",
    ]
    dept = f" in {r.m('department')}" if r.has("department") else ""
    p = [f"On behalf of {r.m('company_name')}, I am happy to confirm our offer for the {r.m('job_title')} role{dept}."]
    start = (
        f" and we would love you to start on {r.m('start_date')}"
        if r.has("start_date")
        else ", and we can agree the start date together"
    )
    p.append(f"It is a {r.m('employment_type')} role{start}.")
    if c["interview"]:
        p.append(f"Everyone enjoyed your final interview with {c['interview'][0]} on {c['interview'][1]}.")
    out += [" ".join(p), "", pick(rng, "Here are the headline terms:", "The key points:")]
    if r.has("annual_base_salary"):
        fte = f" (pro rata of {money(c['fte'])} full time)" if c["fte"] else ""
        b = [f"Base salary: {r.m('annual_base_salary')} per year{fte}"]
    else:
        b = [f"Stipend: {money(c['stipend'])} per month"]
    if r.has("signing_bonus"):
        b.append(f"Sign-on bonus: {r.m('signing_bonus')} (one-off)")
    say = {
        "target": "Bonus target: {} of base",
        "equity": "Equity: {} RSUs",
        "relocation": "Relocation support: up to {}",
        "review": "First salary review: {}",
    }
    b += [say[kind].format(text) for kind, text in _bonus_bits(r)]
    if r.has("weekly_hours"):
        b.append(f"Hours: {r.m('weekly_hours')} per week")
    if r.has("work_location"):
        b.append(
            f"Location: {r.m('work_location')}"
            + (f", hybrid with {c['hybrid']} a week at home" if c["hybrid"] else "")
        )
    if r.has("manager_name"):
        b.append(f"Manager: {r.m('manager_name')} ({c['boss_title']})")
    if r.has("probation_months"):
        b.append(f"Probation: {_n(r, 'probation_months', 'month')}")
    if r.has("vacation_days"):
        b.append(
            f"Holiday: {r.m('vacation_days')} days a year"
            + (f" + {c['holidays']} public holidays" if c["holidays"] else "")
        )
    elif c["holidays"]:
        b.append(f"Public holidays: {c['holidays']}")
    if c["sick"]:
        b.append(f"Sick days: {c['sick']} a year")
    if r.has("notice_period_weeks"):
        b.append(
            f"Notice: {r.m('notice_period_weeks')} weeks"
            + (" once you are past probation" if r.has("probation_months") else "")
        )
    if c["parental"]:
        b.append(f"Parental leave: {c['parental']} weeks, fully paid")
    out += [f"- {x}" for x in b] + [""]
    p = [
        f"The formal letter, dated {r.m('offer_date')}, is attached for your signature."
        if r.has("offer_date")
        else "The formal letter is attached for your signature."
    ]
    if r.has("offer_expiry_date"):
        p.append(f"The offer stays open until {r.m('offer_expiry_date')}.")
    p.append(
        pick(
            rng,
            "Let me know if you have any questions or want to talk anything through.",
            "Call me any time if something is unclear.",
        )
    )
    out += [
        " ".join(p),
        "",
        pick(rng, "Best,", "Cheers,", "Warm regards,"),
        c["hr"],
        c["hr_title"],
        r.m("company_name"),
    ]
    return "\n".join(out)


# ---------- eval skins (layouts never trained on) ----------


def agreement_clauses(r: Record, rng: random.Random) -> str:
    """A statement of terms in numbered clauses, worded like a contract."""
    c, money = r.context, r.context["money"]
    out = [pick(rng, "EMPLOYMENT AGREEMENT", "STATEMENT OF MAIN TERMS OF EMPLOYMENT", "CONTRACT OF EMPLOYMENT"), ""]
    if r.has("offer_date"):
        out.append(f"Date of this statement: {r.m('offer_date')}")
    if c["ref"]:
        out.append(f"File: {c['ref']}")
    out += [
        f'Parties: {r.m("company_name")} (the "Employer") and {r.m("candidate_name")} (the "Employee").',
        f"Registered office of the Employer: {', '.join(c['co_addr'])}",
        "",
    ]
    dept = f" within the {r.m('department')} division" if r.has("department") else ""
    cl = [
        (
            "Position",
            f"The Employee is engaged as {r.m('job_title')}{dept}. Type of engagement: {r.m('employment_type')}.",
        ),
        (
            "Commencement",
            f"Employment commences on {r.m('start_date')}."
            if r.has("start_date")
            else "The commencement date will be confirmed in writing.",
        ),
    ]
    if r.has("work_location"):
        home = f"; the Employee may work from home {c['hybrid']} per week" if c["hybrid"] else ""
        cl.append(("Place of work", f"The normal place of work is {r.m('work_location')}{home}."))
    if r.has("manager_name"):
        cl.append(("Reporting line", f"The Employee reports to {r.m('manager_name')} ({c['boss_title']})."))
    if r.has("weekly_hours"):
        cl.append(("Working time", f"Normal working time is {r.m('weekly_hours')} hours each week."))
    if r.has("annual_base_salary"):
        fte = f", being the pro-rated equivalent of {money(c['fte'])} for full-time work" if c["fte"] else ""
        pay = f"The Employer shall pay a gross annual base salary of {r.m('annual_base_salary')}{fte}."
    else:
        pay = f"The Employer shall pay a stipend of {money(c['stipend'])} per calendar month."
    if r.has("signing_bonus"):
        pay += f" A sign-on payment of {r.m('signing_bonus')} is payable once, with the first salary payment."
    say = {
        "target": " The Employee may join the annual incentive plan (target {} of base salary).",
        "equity": " The Employee will be recommended for a grant of {} restricted stock units.",
        "relocation": " Relocation costs are reimbursed up to {}.",
        "review": " Salary is first reviewed on {}.",
    }
    cl.append(("Remuneration", pay + "".join(say[kind].format(text) for kind, text in _bonus_bits(r))))
    if r.has("probation_months"):
        cl.append(
            (
                "Probation",
                f"A probationary period of {_n(r, 'probation_months', 'month')} applies from "
                f"commencement, during which {c['probation_notice']} notice is sufficient.",
            )
        )
    leave = []
    if r.has("vacation_days"):
        excl = f", exclusive of {c['holidays']} public holidays" if c["holidays"] else ""
        leave.append(
            f"The Employee is entitled to {r.m('vacation_days')} working days of paid holiday in each holiday year{excl}."
        )
    elif c["holidays"]:
        leave.append(f"Public holidays ({c['holidays']} days) are paid.")
    if c["sick"]:
        leave.append(f"Contractual sick pay is paid for up to {c['sick']} days per year.")
    if c["parental"]:
        leave.append(f"Enhanced parental leave of {c['parental']} weeks is available.")
    if leave:
        cl.append(("Holidays and leave", " ".join(leave)))
    if r.has("notice_period_weeks"):
        after = "After the probationary period, either" if r.has("probation_months") else "Either"
        cl.append(
            (
                "Termination",
                f"{after} party may terminate this agreement on {r.m('notice_period_weeks')} weeks’ written notice.",
            )
        )
    if r.has("offer_expiry_date"):
        cl.append(
            ("Acceptance", f"These terms lapse unless accepted in writing on or before {r.m('offer_expiry_date')}.")
        )
    for i, (head, text) in enumerate(cl, 1):
        out += [f"{i}. {head.upper()}. {text}", ""]
    out += [
        f"Signed for and on behalf of the Employer: {c['hr']}, {c['hr_title']}",
        "Signed by the Employee: ______________________",
    ]
    return "\n".join(out)


def ats_export(r: Record, rng: random.Random) -> str:
    """An applicant-tracking-system export of the offer record, nested key: value lines."""
    c, money = r.context, r.context["money"]
    out = ["# offer record export", "offer:"]
    if c["ref"]:
        out.append(f"  id: {c['ref']}")
    out.append(f"  status: {pick(rng, 'extended', 'pending_acceptance', 'sent')}")
    if r.has("offer_date"):
        out.append(f"  created: {r.m('offer_date')}")
    if r.has("offer_expiry_date"):
        out.append(f"  expires: {r.m('offer_expiry_date')}")
    out += ["  candidate:", f"    name: {r.m('candidate_name')}"]
    if c["interview"]:
        out += [f"    final_interview: {c['interview'][1]}", f"    interviewer: {c['interview'][0]}"]
    out += [f"  employer: {r.m('company_name')}", "  position:", f"    title: {r.m('job_title')}"]
    if r.has("department"):
        out.append(f"    department: {r.m('department')}")
    out.append(f"    employment_type: {r.m('employment_type')}")
    if r.has("manager_name"):
        out.append(f"    hiring_manager: {r.m('manager_name')}")
    if r.has("work_location"):
        out.append(f"    location: {r.m('work_location')}")
    if c["hybrid"]:
        out.append(f"    home_working: {c['hybrid']} per week")
    if r.has("weekly_hours"):
        out.append(f"    weekly_hours: {r.m('weekly_hours')}")
    out += ["  compensation:", f"    currency: {c['country'].currency}"]
    if r.has("annual_base_salary"):
        out.append(f"    base_salary_annual: {r.m('annual_base_salary')}")
    else:
        out.append(f"    stipend_monthly: {money(c['stipend'])}")
    if c["fte"]:
        out.append(f"    fte_salary: {money(c['fte'])}")
    if r.has("signing_bonus"):
        out.append(f"    signing_bonus: {r.m('signing_bonus')}")
    keys = {
        "target": "target_bonus_pct",
        "equity": "rsu_units",
        "relocation": "relocation_cap",
        "review": "next_review",
    }
    out += [f"    {keys[kind]}: {text}" for kind, text in _bonus_bits(r)]
    out += ["  terms:", f"    start_date: {r.m('start_date')}" if r.has("start_date") else "    start_date: TBC"]
    if r.has("probation_months"):
        out += [
            f"    probation: {_n(r, 'probation_months', 'month')}",
            f"    probation_notice: {c['probation_notice'].replace(chr(8217) + 's', '').rstrip(chr(8217))}",
        ]
    if r.has("vacation_days"):
        out.append(f"    vacation_days: {r.m('vacation_days')}")
    for key, name in (("holidays", "public_holidays"), ("sick", "sick_days"), ("parental", "parental_leave_weeks")):
        if c[key]:
            out.append(f"    {name}: {c[key]}")
    if r.has("notice_period_weeks"):
        out.append(f"    notice_period: {r.m('notice_period_weeks')} weeks")
    out += [f"  recruiter: {c['hr']}", f"  recruiter_title: {c['hr_title']}"]
    return "\n".join(out)


FAMILY = Family(
    "employment_offer",
    FIELDS,
    sample,
    train_skins=(formal_letter, offer_summary, recruiter_email),
    eval_skins=(agreement_clauses, ats_export),
)
