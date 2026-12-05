"""Payslips: one pay period's earnings and deductions, with year-to-date totals, adding up to the net pay."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pick, table, two_columns, upper_unmarked

FIELDS = (
    FieldSpec(
        "employer_name",
        "string",
        ("employer_name", "employer", "paying_company"),
        ("Name of the employer that issued the payslip.", "The company paying the employee."),
    ),
    FieldSpec(
        "employee_name",
        "string",
        ("employee_name", "employee", "worker_name"),
        ("Name of the employee the payslip is for.",),
    ),
    FieldSpec(
        "employee_id",
        "string",
        ("employee_id", "employee_number", "payroll_number"),
        (
            "The employer's identifier for the employee (employee, staff or payroll number), without its label; "
            "not the payslip or advice number.",
        ),
    ),
    FieldSpec(
        "job_title",
        "string",
        ("job_title", "position", "job_role"),
        ("The employee's job title or position as printed.",),
    ),
    FieldSpec(
        "department",
        "string",
        ("department", "dept", "business_unit"),
        ("Name of the department the employee works in; not a cost-centre code.",),
    ),
    FieldSpec(
        "pay_period_start",
        "date",
        ("pay_period_start", "period_start_date", "period_from"),
        ("First day of the pay period the payslip covers.",),
    ),
    FieldSpec(
        "pay_period_end",
        "date",
        ("pay_period_end", "period_end_date", "period_to"),
        ("Last day of the pay period the payslip covers.",),
    ),
    FieldSpec(
        "pay_date",
        "date",
        ("pay_date", "payment_date", "date_paid"),
        ("Date the net pay is paid to the employee; not a day of the pay period range.",),
    ),
    FieldSpec(
        "gross_pay",
        "number",
        ("gross_pay", "gross_earnings", "total_gross"),
        ("Total gross pay for this pay period, before deductions; not the year-to-date figure.",),
    ),
    FieldSpec(
        "net_pay",
        "number",
        ("net_pay", "take_home_pay", "net_amount_paid"),
        ("Net pay for this period after all deductions: the amount paid to the employee.",),
    ),
    FieldSpec(
        "income_tax",
        "number",
        ("income_tax", "tax_withheld", "income_tax_deducted"),
        (
            "Income tax withheld from this period's pay (federal income tax, PAYE, Lohnsteuer, TDS, PAYG or "
            "prélèvement à la source); not state or church tax, not social contributions, not year to date.",
        ),
    ),
    FieldSpec(
        "social_security",
        "number",
        ("social_security", "social_contributions", "social_insurance_deduction"),
        (
            "The employee's social contribution deducted this period: US Social Security (not Medicare), UK "
            "National Insurance, German or French employee social insurance total, Indian Provident Fund or "
            "Singapore CPF employee share; not employer contributions, not year to date.",
        ),
    ),
    FieldSpec(
        "pension_contribution",
        "number",
        ("pension_contribution", "employee_pension", "retirement_contribution"),
        (
            "The employee's own contribution to a workplace or private pension plan deducted this period "
            "(401(k), workplace pension, bAV, PER, NPS, salary-sacrifice super); not employer contributions, "
            "not provident fund or social insurance.",
        ),
    ),
    FieldSpec(
        "hours_worked",
        "number",
        ("hours_worked", "total_hours", "hours_this_period"),
        ("Total hours worked in this pay period, regular plus any overtime.",),
    ),
    FieldSpec(
        "hourly_rate",
        "number",
        ("hourly_rate", "rate_per_hour", "base_hourly_rate"),
        ("The employee's basic (regular) hourly pay rate; not the overtime rate.",),
    ),
    FieldSpec(
        "ytd_gross",
        "number",
        ("ytd_gross", "gross_pay_ytd", "year_to_date_gross"),
        ("Gross pay for the tax year to date, including this period.",),
    ),
    FieldSpec(
        "ytd_tax",
        "number",
        ("ytd_tax", "income_tax_ytd", "tax_paid_to_date"),
        ("Income tax withheld in the tax year to date, including this period.",),
    ),
    FieldSpec(
        "tax_code",
        "string",
        ("tax_code", "paye_tax_code", "tax_code_printed"),
        ("The UK PAYE tax code as printed, e.g. 1257L or BR; not a filing status.",),
    ),
)

_WEIGHTS = {"US": 5, "UK": 4, "DE": 2, "FR": 1, "IN": 3, "AU": 2, "SG": 1}
_TY_START = {"US": (1, 1), "UK": (4, 6), "DE": (1, 1), "FR": (1, 1), "IN": (4, 1), "AU": (7, 1), "SG": (1, 1)}
_FREQ = {
    "US": ("weekly", "biweekly", "biweekly", "semimonthly"),
    "UK": ("monthly", "monthly", "monthly", "weekly"),
    "DE": ("monthly",),
    "FR": ("monthly",),
    "IN": ("monthly",),
    "SG": ("monthly",),
    "AU": ("fortnightly", "fortnightly", "weekly", "monthly"),
}
_PER_YEAR = {"weekly": 52, "biweekly": 26, "fortnightly": 26, "semimonthly": 24, "monthly": 12}
_FREQ_TEXT = {
    "weekly": "Weekly",
    "biweekly": "Bi-weekly",
    "fortnightly": "Fortnightly",
    "semimonthly": "Semi-monthly",
    "monthly": "Monthly",
}
_STD_HOURS = {
    "weekly": (40.0, 38.0, 37.5, 32.0, 24.0),
    "biweekly": (80.0, 76.0, 72.5, 64.0),
    "fortnightly": (76.0, 72.0, 60.5),
    "semimonthly": (86.67, 80.0),
    "monthly": (162.5, 173.33, 151.67, 120.0),
}
_HOURLY = {"US": (16, 48), "UK": (12, 32), "AU": (25, 58)}  # hourly-paid staff exist in these countries
_ANNUAL = {"US": (42000, 165000), "UK": (24000, 95000), "AU": (62000, 165000)}
_MONTHLY = {"DE": (2800, 8800), "FR": (2100, 7200), "IN": (32000, 320000), "SG": (3200, 15000)}
_TAX = {
    "US": ("Federal Income Tax", "Federal Withholding", "Fed Income Tax"),
    "UK": ("PAYE Tax", "Income Tax", "Tax"),
    "DE": ("Lohnsteuer (income tax)", "Lohnsteuer"),
    "FR": ("Impôt sur le revenu prélevé à la source", "Prélèvement à la source (income tax)"),
    "IN": ("Income Tax (TDS)", "TDS"),
    "AU": ("PAYG Withholding", "PAYG Tax"),
}
_SOCIAL = {
    "US": ("Social Security", "OASDI", "Soc Sec Tax"),
    "UK": ("National Insurance", "NI Contributions", "Employee NIC"),
    "DE": ("Sozialversicherung AN-Anteil (social insurance)", "SV-Beiträge Arbeitnehmer"),
    "FR": ("Total cotisations salariales (employee contributions)", "Cotisations et contributions salariales"),
    "IN": ("Provident Fund (EPF)", "PF Contribution", "EPF - Employee"),
    "SG": ("CPF (Employee)", "Employee CPF"),
}
_PENSION = {
    "US": ("401(k)", "401(k) Pre-Tax", "Roth 401(k)"),
    "UK": ("Pension (Employee)", "Workplace Pension EE"),
    "DE": ("bAV Entgeltumwandlung (company pension)",),
    "FR": ("PER collectif - versement salarié",),
    "IN": ("NPS - Employee Contribution",),
    "AU": ("Salary Sacrifice Super", "Voluntary Super (pre-tax)"),
}
_P_PENSION = {"US": 0.5, "UK": 0.85, "DE": 0.3, "FR": 0.15, "IN": 0.25, "AU": 0.3, "SG": 0.0}
_US_STATES = {"TX": 0.0, "FL": 0.0, "WA": 0.0, "CO": 0.044, "OH": 0.035, "NC": 0.045, "IL": 0.0495, "AZ": 0.025}
_JOBS = {  # title: (paid by the hour, departments the job sits in)
    "Warehouse Operative": (True, ("Logistics", "Operations")),
    "Machine Operator": (True, ("Production",)),
    "Store Associate": (True, ("Retail",)),
    "Delivery Driver": (True, ("Logistics",)),
    "Contact Centre Advisor": (True, ("Customer Support",)),
    "Electrician": (True, ("Facilities",)),
    "Maintenance Technician": (True, ("Facilities", "Production")),
    "Shift Supervisor": (True, ("Production", "Operations", "Retail")),
    "Lab Technician": (True, ("Quality Assurance", "Research & Development")),
    "Senior Analyst": (False, ("Finance", "Operations", "Marketing")),
    "Account Executive": (False, ("Sales",)),
    "Software Developer": (False, ("Information Technology", "Research & Development")),
    "Project Coordinator": (False, ("Operations", "Marketing", "Facilities")),
    "Office Administrator": (False, ("Human Resources", "Facilities", "Operations")),
    "Data Engineer": (False, ("Information Technology",)),
    "Recruiter": (False, ("Human Resources",)),
    "Team Leader": (False, ("Customer Support", "Operations", "Sales")),
    "Graphic Designer": (False, ("Marketing",)),
    "Accounts Assistant": (False, ("Finance",)),
    "Buyer": (False, ("Procurement",)),
    "Business Analyst": (False, ("Finance", "Information Technology", "Procurement")),
    "Product Manager": (False, ("Research & Development", "Marketing")),
}
_EMP_ID = ["EMP-99999", "E999999", "99999", "PN-9999", "A99999", "999-9999"]
_ADVICE = ["99999999", "PS-999999", "ADV99999"]


def _period(rng: random.Random, freq: str, code: str) -> tuple[dt.date, dt.date, int]:
    """A pay period that is not the first of its tax year, and its number within the tax year."""
    while True:
        y = rng.randint(2024, 2026)
        if freq in ("monthly", "semimonthly"):
            m = rng.randint(1, 12)
            last = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
            start, end = dt.date(y, m, 1), last
            if freq == "semimonthly":
                start, end = (start, dt.date(y, m, 15)) if rng.random() < 0.5 else (dt.date(y, m, 16), last)
        else:
            days = 7 if freq == "weekly" else 14
            start = V.date_between(rng, dt.date(y, 1, 1), dt.date(y, 12, 10))
            start -= dt.timedelta(days=start.weekday() + (1 if code == "US" else 0))
            end = start + dt.timedelta(days=days - 1)
        m0, d0 = _TY_START[code]
        ty = dt.date(end.year, m0, d0)
        ty = ty if end >= ty else dt.date(end.year - 1, m0, d0)
        if freq == "monthly":
            k = (end.year - ty.year) * 12 + end.month - ty.month + 1
        elif freq == "semimonthly":
            k = 2 * ((end.year - ty.year) * 12 + end.month - ty.month) + (1 if end.day == 15 else 2)
        else:
            k = (end - ty).days // (7 if freq == "weekly" else 14) + 1
        if k >= 2:
            return start, end, k


def _pay_day(rng: random.Random, freq: str, end: dt.date) -> dt.date:
    if freq == "monthly" and rng.random() < 0.6:
        d = dt.date(end.year, end.month, rng.choice([24, 25, 26, 27]))
    else:
        d = end + dt.timedelta(days=rng.randint(3, 6))
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def _tax_code(rng: random.Random, freq: str) -> str:
    code = rng.choices(["1257L", "S1257L", "C1257L", "BR", "K", "1185L", "1257L X"], [70, 8, 3, 5, 5, 4, 5])[0]
    if code == "K":
        return f"K{rng.randint(120, 900)}"
    return code.replace("X", "M1" if freq == "monthly" else "W1")


def _earnings(rng: random.Random, c: V.Country, freq: str) -> tuple[list[dict], float | None, float | None]:
    """Earnings lines; for hourly staff also the basic rate and the total hours."""
    code, earn = c.code, []
    if code in _HOURLY and rng.random() < 0.45:
        lo, hi = _HOURLY[code]
        rate = rng.randint(lo * 2, hi * 2) / 2
        reg = rng.choice(_STD_HOURS[freq])
        label = pick(
            rng,
            *{
                "US": ("Regular", "Regular Pay", "Hourly"),
                "UK": ("Basic Pay", "Basic Hours"),
                "AU": ("Ordinary Hours", "Ordinary Time"),
            }[code],
        )
        earn.append({"kind": "regular", "label": label, "hours": reg, "rate": rate, "amt": round(reg * rate, 2)})
        hours = reg
        if rng.random() < 0.35:
            ot = rng.choice([2.0, 3.5, 4.0, 6.0, 7.5, 8.0, 10.0])
            earn.append(
                {
                    "kind": "ot",
                    "label": pick(rng, "Overtime 1.5x", "Overtime", "Overtime (time and a half)"),
                    "hours": ot,
                    "rate": rate * 1.5,
                    "amt": round(ot * rate * 1.5, 2),
                }
            )
            hours += ot
        return earn, rate, hours
    if code in _ANNUAL:
        basic = round(rng.randint(*_ANNUAL[code]) // 500 * 500 / _PER_YEAR[freq], 2)
        label = pick(
            rng,
            *{"US": ("Salary", "Regular Salary"), "UK": ("Basic Salary", "Salary"), "AU": ("Salary", "Base Salary")}[
                code
            ],
        )
    else:
        lo, hi = _MONTHLY[code]
        basic = float(rng.randint(lo, hi) // 10 * 10) if code != "IN" else float(rng.randint(40000, hi) // 100 * 100)
        label = pick(
            rng,
            *{
                "DE": ("Grundgehalt (base salary)", "Gehalt (salary)"),
                "FR": ("Salaire de base (base salary)",),
                "IN": ("Basic", "Basic Salary"),
                "SG": ("Basic Salary", "Basic Pay"),
            }[code],
        )
    if code == "IN":  # Indian salaries split the package into basic pay and allowances
        total = basic
        basic = round(total * rng.choice([0.4, 0.45, 0.5]))
        hra = round(basic * rng.choice([0.4, 0.5]))
        conv = 1600.0 if rng.random() < 0.5 else 0.0
        earn.append({"kind": "salary", "label": label, "amt": float(basic)})
        earn.append({"kind": "extra", "label": "House Rent Allowance", "amt": float(hra)})
        if conv:
            earn.append({"kind": "extra", "label": "Conveyance Allowance", "amt": conv})
        earn.append({"kind": "extra", "label": "Special Allowance", "amt": float(total - basic - hra - conv)})
        return earn, None, None
    earn.append({"kind": "salary", "label": label, "amt": basic})
    if rng.random() < 0.45:
        extra = rng.choice(
            {
                "US": ["Bonus", "Commission", "Shift Differential"],
                "UK": ["Bonus", "Commission", "Shift Allowance"],
                "AU": ["Tool Allowance", "Bonus"],
                "DE": ["Zulage (allowance)", "Prämie (bonus)"],
                "FR": ["Prime d’ancienneté (seniority bonus)", "Prime exceptionnelle (bonus)"],
                "SG": ["Transport Allowance", "Performance Bonus"],
            }[code]
        )
        share = rng.uniform(0.02, 0.06) if ("llowance" in extra or "Zulage" in extra) else rng.uniform(0.04, 0.2)
        earn.append({"kind": "extra", "label": extra, "amt": round(basic * share, 2)})
    return earn, None, None


def _deductions(
    rng: random.Random, c: V.Country, freq: str, earn: list[dict], tax_code: str | None
) -> tuple[list[dict], list[tuple[str, float]]]:
    """Deduction lines (key = the field a line states, or None) and the employer's contributions (decoys)."""
    code = c.code
    gross = sum(e["amt"] for e in earn)
    per = _PER_YEAR[freq]
    ded: list[dict] = []
    er: list[tuple[str, float]] = []

    def add(key: str | None, label: str, amt: float, fixed: bool = False) -> None:
        ded.append({"key": key, "label": label, "amt": round(amt, 2), "fixed": fixed})

    pension = 0.0
    if rng.random() < _P_PENSION[code]:
        pension = round(gross * rng.choice([0.04, 0.05, 0.06, 0.08] if code == "UK" else [0.03, 0.04, 0.05, 0.06]), 2)
        if code in ("DE", "FR"):
            pension = float(rng.choice([50, 100, 150, 200, 248]))
    if code == "US":
        medical = rng.choice([0.0, 0.0, 41.5, 64.25, 88.0, 112.4]) * 26 / per
        add("income_tax", pick(rng, *_TAX[code]), (gross - pension - medical) * rng.uniform(0.08, 0.17))
        add("social_security", pick(rng, *_SOCIAL[code]), gross * 0.062)
        add(None, "Medicare", gross * 0.0145)
        state = rng.choice(list(_US_STATES))
        if _US_STATES[state]:
            add(None, f"State Income Tax ({state})", (gross - pension - medical) * _US_STATES[state])
        if medical:
            add(None, pick(rng, "Medical Insurance", "Health Plan (pre-tax)"), medical, fixed=True)
            er.append(("Employer Health Contribution", round(medical * 3.1, 2)))
        if pension:
            add("pension_contribution", pick(rng, *_PENSION[code]), pension)
            er.append(("Employer 401(k) Match", round(pension * 0.5, 2)))
    elif code == "UK":
        if tax_code == "BR":
            tax = 0.2 * (gross - pension)
        else:
            digits = int("".join(ch for ch in tax_code.split()[0] if ch.isdigit()) or "0")
            allow = digits * 10 / per * (-1 if tax_code.startswith("K") else 1)
            tax = 0.2 * max(0.0, gross - pension - allow) + 0.2 * max(0.0, gross - pension - 50270 / per)
        add("income_tax", pick(rng, *_TAX[code]), tax)
        add("social_security", pick(rng, *_SOCIAL[code]), 0.08 * max(0.0, gross - 12570 / per))
        if pension:
            add("pension_contribution", pick(rng, *_PENSION[code]), pension)
            er.append(("Employer Pension", round(gross * 0.03, 2)))
        loan = 0.09 * (gross - 28470 / per)
        if loan > 1 and rng.random() < 0.3:
            add(None, "Student Loan (Plan 2)", loan)
        er.append(("Employer NI", round(0.15 * max(0.0, gross - 5000 / per), 2)))
    elif code == "DE":
        tax = gross * rng.uniform(0.10, 0.22)
        add("income_tax", pick(rng, *_TAX[code]), tax)
        if rng.random() < 0.4:
            add(None, "Kirchensteuer (church tax)", tax * 0.09)
        sv = gross * rng.uniform(0.198, 0.212)
        add("social_security", pick(rng, *_SOCIAL[code]), sv)
        er.append(("Arbeitgeberanteil SV (employer social insurance)", round(sv * rng.uniform(1.02, 1.08), 2)))
        if pension:
            add("pension_contribution", pick(rng, *_PENSION[code]), pension, fixed=True)
    elif code == "FR":
        cot = gross * rng.uniform(0.21, 0.23)
        add("social_security", pick(rng, *_SOCIAL[code]), cot)
        add("income_tax", pick(rng, *_TAX[code]), (gross - cot) * rng.uniform(0.02, 0.13))
        if rng.random() < 0.6:
            add(None, "Mutuelle (complementary health)", float(rng.randint(25, 80)), fixed=True)
        if pension:
            add("pension_contribution", pick(rng, *_PENSION[code]), pension, fixed=True)
        er.append(("Cotisations patronales (employer contributions)", round(gross * rng.uniform(0.40, 0.45), 2)))
    elif code == "IN":
        basic = earn[0]["amt"]
        add("social_security", pick(rng, *_SOCIAL[code]), 1800.0 if rng.random() < 0.4 else round(basic * 0.12))
        if rng.random() < 0.7:
            add(None, "Professional Tax", 200.0, fixed=True)
        add("income_tax", pick(rng, *_TAX[code]), round(gross * rng.uniform(0.03, 0.16)))
        if pension:
            add("pension_contribution", pick(rng, *_PENSION[code]), round(basic * 0.1))
        er.append(("Gratuity provision (employer)", float(round(basic * 0.0481))))
    elif code == "AU":
        if pension:
            add("pension_contribution", pick(rng, *_PENSION[code]), pension)
        add("income_tax", pick(rng, *_TAX[code]), (gross - pension) * rng.uniform(0.17, 0.29))
        if rng.random() < 0.2:
            add(None, "Union Fees", float(rng.randint(12, 30)), fixed=True)
        ordinary = sum(e["amt"] for e in earn if e["kind"] != "ot")
        er.append(("Superannuation Guarantee (employer, 12%)", round(ordinary * 0.12, 2)))
    else:  # SG: no income tax is withheld from pay
        add("social_security", pick(rng, *_SOCIAL[code]), float(int(0.2 * min(gross, 7400))))
        er.append(("CPF (Employer)", float(round(0.17 * min(gross, 7400)))))
        if rng.random() < 0.6:
            add(
                None,
                rng.choice(["CDAC Fund", "SINDA Fund", "MBMF", "ECF"]),
                float(rng.choice([1, 2, 3, 5, 7])),
                fixed=True,
            )
    return ded, er


def sample(rng: random.Random) -> Record:
    codes = list(_WEIGHTS)
    c = V.COUNTRIES[rng.choices(codes, weights=[_WEIGHTS[k] for k in codes])[0]]
    style = rng.choice(list(c.money_styles) + ["plain", "plain"])
    plain = style == "plain"
    date_style = rng.choice(c.date_styles)

    def fmt(x: float) -> str:
        return V.money_text(x, c, None if plain else style, plain=plain)

    def money(x: float) -> Value:
        return Value(round(x, 2), fmt(x))

    def date(d: dt.date) -> Value:
        return Value(d.isoformat(), V.fmt_date(d, date_style))

    freq = rng.choice(_FREQ[c.code])
    start, end, k = _period(rng, freq, c.code)
    v: dict[str, Value] = {}
    employer, name = V.company_name(rng, c), V.person_name(rng)
    v["employer_name"], v["employee_name"] = Value(employer, employer), Value(name, name)
    if rng.random() < 0.8:
        eid = V.ident(rng, rng.choice(_EMP_ID))
        v["employee_id"] = Value(eid, eid)
    v["pay_period_start"], v["pay_period_end"] = date(start), date(end)
    if rng.random() < 0.85:
        v["pay_date"] = date(_pay_day(rng, freq, end))
    tax_code = _tax_code(rng, freq) if c.code == "UK" else None
    if tax_code and rng.random() < 0.9:
        v["tax_code"] = Value(tax_code, tax_code)
    earn, rate, hours = _earnings(rng, c, freq)
    if rate is not None and hours is not None:
        v["hours_worked"] = Value(round(hours, 2), f"{hours:.2f}")
        v["hourly_rate"] = money(rate)
    title = rng.choice([t for t, (by_hour, _) in _JOBS.items() if by_hour == (rate is not None)])
    dept = rng.choice(_JOBS[title][1])
    if rng.random() < 0.6:
        v["job_title"] = Value(title, title)
    if rng.random() < 0.55:
        v["department"] = Value(dept, dept)
    ded, er = _deductions(rng, c, freq, earn, tax_code)
    gross = round(sum(e["amt"] for e in earn), 2)
    total_ded = round(sum(d["amt"] for d in ded), 2)
    v["gross_pay"], v["net_pay"] = money(gross), money(gross - total_ded)
    for d in ded:
        if d["key"]:
            v[d["key"]] = money(d["amt"])
    ded_ytd = net_ytd = 0.0
    if rng.random() < 0.75:  # a year-to-date column or block
        gross_ytd = round(gross * (1 + (k - 1) * rng.uniform(0.97, 1.01)), 2)
        for d in ded:
            d["ytd"] = round(d["amt"] * k if d["fixed"] else d["amt"] * (1 + (k - 1) * rng.uniform(0.97, 1.01)), 2)
            if d["key"] == "income_tax":
                v["ytd_tax"] = money(d["ytd"])
        ded_ytd = round(sum(d["ytd"] for d in ded), 2)
        net_ytd = round(gross_ytd - ded_ytd, 2)
        v["ytd_gross"] = money(gross_ytd)
    net = gross - total_ded
    leave = None
    if c.code in ("US", "AU") and rng.random() < 0.4:
        leave = (
            pick(rng, "PTO balance", "Vacation balance") if c.code == "US" else "Annual leave balance",
            f"{rng.randint(8, 140)}.{rng.choice(['00', '25', '50', '75'])} hrs",
        )
    elif c.code == "UK" and rng.random() < 0.4:
        leave = ("Holiday remaining", f"{rng.randint(2, 25)}.{rng.choice(['0', '5'])} days")
    ctx = {
        "country": c,
        "fmt": fmt,
        "plain": plain,
        "freq": freq,
        "earn": earn,
        "ded": ded,
        "er": er,
        "ot": next((e["hours"] for e in earn if e["kind"] == "ot"), None),
        "total_ded": total_ded,
        "ded_ytd": ded_ytd,
        "net_ytd": net_ytd,
        "er_addr": V.address(rng, c),
        "ee_addr": V.address(rng, c) if rng.random() < 0.45 else None,
        "advice": V.ident(rng, rng.choice(_ADVICE)),
        "cost_centre": V.ident(rng, "CC-9999") if rng.random() < 0.35 else None,
        "bank": V.ident(rng, "9999") if rng.random() < 0.6 else None,
        "prev_net": round(net * rng.choice([rng.uniform(0.93, 0.98), rng.uniform(1.02, 1.07)]), 2)
        if rng.random() < 0.3
        else None,
        "leave": leave,
        "filing": rng.choice(["Single", "Married", "Married filing jointly", "Head of household"])
        if c.code == "US" and rng.random() < 0.5
        else None,
        "tax_period": (f"M{k}" if freq == "monthly" else f"Wk {k}") if c.code == "UK" else None,
    }
    return Record(v, ctx)


# ---------- shared pieces ----------


def _fmt(r: Record, x: float) -> str:
    return r.context["fmt"](x)


def _amt(r: Record, d: dict) -> str:
    return r.m(d["key"]) if d["key"] else _fmt(r, d["amt"])


def _ytd(r: Record, d: dict) -> str:
    return r.m("ytd_tax") if d["key"] == "income_tax" else _fmt(r, d["ytd"])


def _hours(r: Record, e: dict) -> str:
    if e["kind"] == "regular" and not r.context["ot"]:
        return r.m("hours_worked")
    return f"{e['hours']:.2f}" if e["kind"] in ("regular", "ot") else ""


def _rate(r: Record, e: dict) -> str:
    if e["kind"] == "regular":
        return r.m("hourly_rate")
    return _fmt(r, e["rate"]) if e["kind"] == "ot" else ""


def _who(r: Record, rng: random.Random) -> list[tuple[str, str]]:
    c = r.context
    pairs = [(pick(rng, "Employee", "Employee Name", "Name"), r.m("employee_name"))]
    if r.has("employee_id"):
        pairs.append((pick(rng, "Employee ID", "Employee No.", "Payroll No.", "Staff No."), r.m("employee_id")))
    if r.has("job_title"):
        pairs.append(
            (
                pick(rng, "Job Title", "Position", "Designation" if c["country"].code == "IN" else "Role"),
                r.m("job_title"),
            )
        )
    if r.has("department"):
        pairs.append((pick(rng, "Department", "Dept."), r.m("department")))
    if c["cost_centre"]:
        pairs.append(("Cost Center" if c["country"].code == "US" else "Cost Centre", c["cost_centre"]))
    if r.has("tax_code"):
        pairs.append(("Tax Code", r.m("tax_code")))
    if c["filing"]:
        pairs.append(("Federal Filing Status", c["filing"]))
    return pairs


def _when(r: Record, rng: random.Random) -> list[tuple[str, str]]:
    c = r.context
    if rng.random() < 0.5:
        pairs = [
            (
                pick(rng, "Pay Period", "Period", "Period Covered"),
                f"{r.m('pay_period_start')} {pick(rng, 'to', '-', '–')} {r.m('pay_period_end')}",
            )
        ]
    else:
        pairs = [
            (pick(rng, "Period Start", "Period Beginning", "From"), r.m("pay_period_start")),
            (pick(rng, "Period End", "Period Ending", "To"), r.m("pay_period_end")),
        ]
    if r.has("pay_date"):
        pairs.append((pick(rng, "Pay Date", "Payment Date", "Date Paid"), r.m("pay_date")))
    pairs.append((pick(rng, "Pay Frequency", "Pay Cycle"), _FREQ_TEXT[c["freq"]]))
    if c["tax_period"]:
        pairs.append(("Tax Period", c["tax_period"]))
    return pairs


def _currency_note(r: Record, rng: random.Random) -> list[str]:
    cur = r.context["country"].currency
    return [pick(rng, f"All amounts in {cur}.", f"Currency: {cur}")] if r.context["plain"] else []


def _earn_line(r: Record, e: dict, sep: str) -> str:
    if e["kind"] in ("regular", "ot"):
        return f"{e['label']} {_hours(r, e)} hrs @ {_rate(r, e)}{sep}{_fmt(r, e['amt'])}"
    return f"{e['label']}{sep}{_fmt(r, e['amt'])}"


# ---------- train skins ----------


def earnings_statement(r: Record, rng: random.Random) -> str:
    """A pay stub: earnings and deductions tables with current and year-to-date columns."""
    c = r.context
    out = [
        r.m("employer_name"),
        *c["er_addr"],
        "",
        pick(rng, "EARNINGS STATEMENT", "Pay Stub", "Statement of Earnings and Deductions"),
        "",
    ]
    pairs = _who(r, rng) + _when(r, rng) + [(pick(rng, "Advice No.", "Stub No."), c["advice"])]
    out += kv_lines(rng, pairs) + [""]
    if c["ee_addr"]:
        out += [r.m("employee_name"), *c["ee_addr"], ""]
    out += _currency_note(r, rng)
    hourly = r.has("hourly_rate")
    rows = [
        [e["label"], _hours(r, e), _rate(r, e), _fmt(r, e["amt"])] if hourly else [e["label"], _fmt(r, e["amt"])]
        for e in c["earn"]
    ]
    out += table(rng, ["Earnings", "Hours", "Rate", "Current"] if hourly else ["Earnings", "Current"], rows)
    if c["ot"]:
        out.append(f"{pick(rng, 'Total hours', 'Total hours worked')}: {r.m('hours_worked')}")
    ytd = r.has("ytd_gross")
    rows = [[d["label"], _amt(r, d)] + ([_ytd(r, d)] if ytd else []) for d in c["ded"]]
    out += [""] + table(rng, ["Deductions", "Current"] + (["YTD"] if ytd else []), rows) + [""]
    summary = [
        [pick(rng, "Gross Pay", "Total Gross", "Gross Earnings"), r.m("gross_pay")]
        + ([r.m("ytd_gross")] if ytd else []),
        ["Total Deductions", _fmt(r, c["total_ded"])] + ([_fmt(r, c["ded_ytd"])] if ytd else []),
        [pick(rng, "Net Pay", "NET PAY"), r.m("net_pay")] + ([_fmt(r, c["net_ytd"])] if ytd else []),
    ]
    out += table(rng, ["", "This Period"] + (["Year to Date"] if ytd else []), summary) + [""]
    if c["er"]:
        out += [pick(rng, "Employer contributions (not deducted from pay):", "Company-paid benefits:")]
        out += [f"  {label}: {_fmt(r, x)}" for label, x in c["er"]] + [""]
    if c["bank"]:
        out.append(f"Direct deposit to account ending {c['bank']}: {r.m('net_pay')}")
    if c["leave"]:
        out.append(f"{c['leave'][0]}: {c['leave'][1]}")
    if c["prev_net"] is not None:
        out.append(f"{pick(rng, 'Previous net pay', 'Last period net pay')}: {_fmt(r, c['prev_net'])}")
    out += [
        "",
        pick(rng, "Keep this statement for your records.", "This statement is not negotiable."),
        pick(
            rng,
            "Questions about your pay? Contact the payroll department.",
            "Report any discrepancy to payroll within 30 days.",
        ),
    ]
    return "\n".join(out)


def payslip_blocks(r: Record, rng: random.Random) -> str:
    """A payslip in sections: details, payments, deductions, totals, year to date."""
    c = r.context
    out = [pick(rng, "PAYSLIP", "Payslip", "PAY ADVICE"), ""]
    pairs = [(pick(rng, "Employer", "Company"), r.m("employer_name"))] + _who(r, rng) + _when(r, rng)
    out += kv_lines(rng, pairs, style=rng.choice(["colon", "aligned"])) + [""]
    out += _currency_note(r, rng)
    out += [pick(rng, "PAYMENTS", "Payments")] + [_earn_line(r, e, ": ") for e in c["earn"]]
    if c["ot"]:
        out.append(f"Hours worked this period: {r.m('hours_worked')}")
    out += ["", pick(rng, "DEDUCTIONS", "Deductions")] + (
        [f"{d['label']}: {_amt(r, d)}" for d in c["ded"]] or ["None"]
    )
    out += ["", pick(rng, "THIS PERIOD", "Totals this period")]
    out += kv_lines(
        rng,
        [
            (pick(rng, "Gross pay", "Total payments"), r.m("gross_pay")),
            ("Total deductions", _fmt(r, c["total_ded"])),
            (pick(rng, "Net pay", "NET PAY", "Take-home pay"), r.m("net_pay")),
        ],
        style="dots",
    )
    if r.has("ytd_gross"):
        pairs = [(pick(rng, "Gross pay to date", "Total gross YTD"), r.m("ytd_gross"))]
        pairs += [(f"{d['label']} to date", _ytd(r, d)) for d in c["ded"]]
        pairs.append(("Net pay to date", _fmt(r, c["net_ytd"])))
        out += ["", pick(rng, "YEAR TO DATE", "Year to date")] + kv_lines(rng, pairs, style="colon")
    if c["er"]:
        out += ["", pick(rng, "Employer's contributions this period", "Paid by your employer (not deducted)")]
        out += [f"{label}: {_fmt(r, x)}" for label, x in c["er"]]
    out.append("")
    if c["bank"]:
        out.append(f"Paid by bank transfer to account ****{c['bank']}.")
    if c["leave"]:
        out.append(f"{c['leave'][0]}: {c['leave'][1]}")
    if c["prev_net"] is not None:
        out.append(f"Net pay last period: {_fmt(r, c['prev_net'])}")
    out += [
        f"Payslip reference: {c['advice']}",
        "",
        pick(
            rng,
            "Please retain this payslip; it may be needed as proof of income.",
            "This payslip is confidential and intended only for the named employee.",
        ),
    ]
    return "\n".join(out)


def payroll_email(r: Record, rng: random.Random) -> str:
    """A payroll notification email that states the payslip in prose and short lists."""
    c = r.context
    out = [
        "From: Payroll Team",
        f"Subject: {pick(rng, 'Your payslip is ready', 'Payslip notification')}",
        "",
        pick(rng, "Hello,", "Dear colleague,", "Hi there,"),
        "",
    ]
    para = [f"Your pay for the period {r.m('pay_period_start')} to {r.m('pay_period_end')} has been processed."]
    if r.has("pay_date"):
        acct = f"your account ending {c['bank']}" if c["bank"] else "your bank account"
        para.append(f"The money will reach {acct} on {r.m('pay_date')}.")
    who = f"This notice is for {r.m('employee_name')}"
    who += f", employee number {r.m('employee_id')}." if r.has("employee_id") else "."
    para.append(who)
    if r.has("job_title"):
        para.append(
            f"Your role on file is {r.m('job_title')}" + (f" in {r.m('department')}." if r.has("department") else ".")
        )
    elif r.has("department"):
        para.append(f"You are recorded under the {r.m('department')} department.")
    if r.has("tax_code"):
        para.append(f"Your tax code for this period is {r.m('tax_code')}.")
    out += [" ".join(para), ""]
    para = []
    if r.has("hourly_rate"):
        extra = f", including {c['ot']:.2f} hours of overtime," if c["ot"] else ""
        para.append(
            f"You were paid for {r.m('hours_worked')} hours{extra} at a basic rate of {r.m('hourly_rate')} per hour."
        )
    gross = f"Gross pay for the period was {r.m('gross_pay')}"
    if len(c["earn"]) > 1:
        gross += " (" + ", ".join(f"{e['label']} {_fmt(r, e['amt'])}" for e in c["earn"]) + ")"
    para.append(gross + ".")
    out += [" ".join(para), ""]
    out += [pick(rng, "Deductions this period:", "We deducted:")] + [f"- {d['label']}: {_amt(r, d)}" for d in c["ded"]]
    out += [f"Total deducted: {_fmt(r, c['total_ded'])}", "", f"Your net pay is {r.m('net_pay')}."]
    para = []
    if r.has("ytd_gross"):
        tax = f" and income tax of {r.m('ytd_tax')} has been withheld" if r.has("ytd_tax") else ""
        para.append(f"So far this tax year you have earned {r.m('ytd_gross')} gross{tax}.")
    for label, x in c["er"]:
        para.append(
            f"In addition, {r.m('employer_name')} paid {label} of {_fmt(r, x)}, which is not deducted from your pay."
        )
    if c["prev_net"] is not None:
        para.append(f"For comparison, your previous net pay was {_fmt(r, c['prev_net'])}.")
    if c["leave"]:
        para.append(f"Your {c['leave'][0].lower()} stands at {c['leave'][1]}.")
    out += _currency_note(r, rng)
    if para:
        out += ["", " ".join(para)]
    out += [
        "",
        pick(
            rng,
            "The full payslip is available in the employee self-service portal.",
            "Reply to this email if anything looks wrong.",
        ),
        "",
        pick(rng, "Kind regards,", "Best wishes,"),
        "Payroll Team",
        r.m("employer_name"),
    ]
    return "\n".join(out)


# ---------- eval skins (layouts never trained on) ----------


def scanned_two_column(r: Record, rng: random.Random) -> str:
    """Text extracted from a two-column printed slip: the blocks interleave line by line."""
    c = r.context
    gap = " " * rng.randint(4, 8)
    out = two_columns(
        [r.m("employer_name"), *c["er_addr"]],
        [pick(rng, "SALARY SLIP", "PAY ADVICE", "REMUNERATION STATEMENT"), f"SLIP NO {c['advice']}"],
        gap=rng.randint(6, 14),
    ) + [""]
    out += two_columns(
        [f"{upper_unmarked(label)}: {x}" for label, x in _who(r, rng)],
        [f"{upper_unmarked(label)}: {x}" for label, x in _when(r, rng)],
        gap=rng.randint(5, 10),
    )
    out += [""] + _currency_note(r, rng)
    left = ["EARNINGS"] + [upper_unmarked(_earn_line(r, e, " ")) for e in c["earn"]]
    right = ["DEDUCTIONS"] + [f"{upper_unmarked(d['label'])} {_amt(r, d)}" for d in c["ded"]]
    out += two_columns(left, right, gap=rng.randint(5, 10)) + [""]
    if c["ot"]:
        out.append(f"TOTAL HOURS {r.m('hours_worked')}")
    out.append(
        f"GROSS PAY {r.m('gross_pay')}{gap}TOTAL DEDUCTIONS {_fmt(r, c['total_ded'])}{gap}NET PAY {r.m('net_pay')}"
    )
    if r.has("ytd_gross"):
        line = f"YTD GROSS {r.m('ytd_gross')}"
        if r.has("ytd_tax"):
            line += f"{gap}YTD TAX {r.m('ytd_tax')}"
        out.append(f"{line}{gap}YTD NET {_fmt(r, c['net_ytd'])}")
    if c["er"]:
        out.append(
            "EMPLOYER CONTRIBUTIONS: " + "; ".join(f"{upper_unmarked(label)} {_fmt(r, x)}" for label, x in c["er"])
        )
    if c["prev_net"] is not None:
        out.append(f"PRIOR PERIOD NET {_fmt(r, c['prev_net'])}")
    if c["leave"]:
        out.append(f"{c['leave'][0].upper()} {c['leave'][1]}")
    out += ["", "Computer-generated advice; no signature is required."]
    return "\n".join(out)


def register_export(r: Record, rng: random.Random) -> str:
    """A semicolon-separated payroll register export: one record per line with type codes."""
    c = r.context
    ytd = r.has("ytd_gross")
    out = [
        f"#PAYROLL_REGISTER;RUN {c['advice']};{_FREQ_TEXT[c['freq']].upper()};CUR {c['country'].currency}",
        f"CO;{r.m('employer_name')}",
        f"EE;{r.m('employee_name')}",
    ]
    for key, code in (("employee_id", "EE_NO"), ("job_title", "JOB"), ("department", "DEPT"), ("tax_code", "TAXCODE")):
        if r.has(key):
            out.append(f"{code};{r.m(key)}")
    if c["cost_centre"]:
        out.append(f"CC;{c['cost_centre']}")
    out += [f"PER_BEGIN;{r.m('pay_period_start')}", f"PER_END;{r.m('pay_period_end')}"]
    if r.has("pay_date"):
        out.append(f"PAYDATE;{r.m('pay_date')}")
    if c["tax_period"]:
        out.append(f"TAXPER;{c['tax_period']}")
    for e in c["earn"]:
        hrs = f"{_hours(r, e)};{_rate(r, e)}" if e["kind"] in ("regular", "ot") else ";"
        out.append(f"ERN;{e['label']};{hrs};{_fmt(r, e['amt'])}")
    if r.has("hourly_rate"):
        out.append(f"HRS_TOTAL;{r.m('hours_worked')}")
    for d in c["ded"]:
        out.append(f"DED;{d['label']};{_amt(r, d)}" + (f";{_ytd(r, d)}" if ytd else ""))
    out.append(f"TOT;GROSS;{r.m('gross_pay')}" + (f";{r.m('ytd_gross')}" if ytd else ""))
    out.append(f"TOT;DEDUCT;{_fmt(r, c['total_ded'])}" + (f";{_fmt(r, c['ded_ytd'])}" if ytd else ""))
    out.append(f"TOT;NET;{r.m('net_pay')}" + (f";{_fmt(r, c['net_ytd'])}" if ytd else ""))
    out += [f"ER;{label};{_fmt(r, x)}" for label, x in c["er"]]
    if c["bank"]:
        out.append(f"PAYMENT;ACCT ****{c['bank']};{r.m('net_pay')}")
    if c["prev_net"] is not None:
        out.append(f"PRIOR_NET;{_fmt(r, c['prev_net'])}")
    out += ["#COLUMNS ERN=label;hours;rate;amount  DED/TOT=label;current" + (";ytd" if ytd else ""), "#END"]
    return "\n".join(out)


FAMILY = Family(
    "payslip",
    FIELDS,
    sample,
    train_skins=(earnings_statement, payslip_blocks, payroll_email),
    eval_skins=(scanned_two_column, register_export),
)
