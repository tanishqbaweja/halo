"""Clinical laboratory reports: patient and specimen details plus numeric results with units, ranges and flags."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value
from ..render import kv_lines, pad, pick, table, two_columns

# key, display name, LIS code, (US unit, low, high, decimals, ref), (SI unit, low, high, decimals, ref)
TESTS = [
    ("hemoglobin", "Hemoglobin", "HGB", ("g/dL", 9.5, 17.5, 1, "12.0-16.0"), ("g/L", 95, 175, 0, "120-160")),
    (
        "wbc_count",
        "White blood cell count",
        "WBC",
        ("x10^3/uL", 2.8, 14.5, 1, "4.0-11.0"),
        ("x10^9/L", 2.8, 14.5, 1, "4.0-11.0"),
    ),
    (
        "platelet_count",
        "Platelet count",
        "PLT",
        ("x10^3/uL", 110, 460, 0, "150-400"),
        ("x10^9/L", 110, 460, 0, "150-400"),
    ),
    ("glucose", "Glucose, fasting", "GLU", ("mg/dL", 68, 190, 0, "70-99"), ("mmol/L", 3.8, 10.5, 1, "3.9-5.5")),
    ("hba1c", "Hemoglobin A1c", "A1C", ("%", 4.6, 9.8, 1, "<5.7"), ("mmol/mol", 27, 84, 0, "<42")),
    (
        "total_cholesterol",
        "Cholesterol, total",
        "CHOL",
        ("mg/dL", 130, 290, 0, "<200"),
        ("mmol/L", 3.4, 7.5, 1, "<5.2"),
    ),
    ("ldl_cholesterol", "LDL cholesterol", "LDL", ("mg/dL", 55, 210, 0, "<100"), ("mmol/L", 1.4, 5.4, 1, "<2.6")),
    ("hdl_cholesterol", "HDL cholesterol", "HDL", ("mg/dL", 28, 95, 0, ">40"), ("mmol/L", 0.7, 2.5, 1, ">1.0")),
    ("triglycerides", "Triglycerides", "TRIG", ("mg/dL", 45, 420, 0, "<150"), ("mmol/L", 0.5, 4.7, 1, "<1.7")),
    ("creatinine", "Creatinine", "CREA", ("mg/dL", 0.5, 2.1, 2, "0.60-1.20"), ("umol/L", 44, 185, 0, "53-106")),
    ("alt", "Alanine aminotransferase (ALT)", "ALT", ("U/L", 8, 140, 0, "7-56"), ("U/L", 8, 140, 0, "7-56")),
    (
        "tsh",
        "Thyroid stimulating hormone (TSH)",
        "TSH",
        ("mIU/L", 0.2, 8.5, 2, "0.40-4.50"),
        ("mIU/L", 0.2, 8.5, 2, "0.40-4.50"),
    ),
    ("vitamin_d", "Vitamin D, 25-hydroxy", "VITD", ("ng/mL", 9, 75, 0, "30-100"), ("nmol/L", 22, 190, 0, "75-250")),
    ("ferritin", "Ferritin", "FERR", ("ng/mL", 8, 420, 0, "20-250"), ("ug/L", 8, 420, 0, "20-250")),
    ("sodium", "Sodium", "NA", ("mmol/L", 128, 149, 0, "135-145"), ("mmol/L", 128, 149, 0, "135-145")),
    ("potassium", "Potassium", "K", ("mmol/L", 3.1, 5.8, 1, "3.5-5.1"), ("mmol/L", 3.1, 5.8, 1, "3.5-5.1")),
]
_TEST_NAMES = {
    "hemoglobin": ("hemoglobin", "haemoglobin", "hgb_result"),
    "wbc_count": ("wbc_count", "white_cell_count", "leukocytes"),
    "platelet_count": ("platelet_count", "platelets", "plt_result"),
    "glucose": ("fasting_glucose", "glucose", "blood_sugar_fasting"),
    "hba1c": ("hba1c", "a1c_result", "glycated_hemoglobin"),
    "total_cholesterol": ("total_cholesterol", "cholesterol_total"),
    "ldl_cholesterol": ("ldl_cholesterol", "ldl", "ldl_c"),
    "hdl_cholesterol": ("hdl_cholesterol", "hdl", "hdl_c"),
    "triglycerides": ("triglycerides", "trig_result"),
    "creatinine": ("creatinine", "serum_creatinine"),
    "alt": ("alt", "alt_result", "alanine_aminotransferase"),
    "tsh": ("tsh", "tsh_result", "thyroid_stimulating_hormone"),
    "vitamin_d": ("vitamin_d", "vit_d_25oh", "vitamin_d_level"),
    "ferritin": ("ferritin", "ferritin_level"),
    "sodium": ("sodium", "na_result", "serum_sodium"),
    "potassium": ("potassium", "k_result", "serum_potassium"),
}

FIELDS = (
    FieldSpec(
        "patient_name", "string", ("patient_name", "patient", "name_of_patient"), ("Full name of the patient.",)
    ),
    FieldSpec("date_of_birth", "date", ("date_of_birth", "patient_dob", "dob"), ("The patient's date of birth.",)),
    FieldSpec(
        "sex",
        "enum",
        ("sex", "patient_sex"),
        ("The patient's sex as recorded on the report.",),
        options=("female", "male"),
    ),
    FieldSpec(
        "patient_id",
        "string",
        ("patient_id", "mrn", "medical_record_number"),
        ("The patient's identifier or medical record number, without its label.",),
    ),
    FieldSpec(
        "accession_number",
        "string",
        ("accession_number", "specimen_id", "sample_id"),
        ("Laboratory accession or specimen number, without its label.",),
    ),
    FieldSpec(
        "collection_date",
        "date",
        ("collection_date", "date_collected", "sample_collected_on"),
        ("Date the specimen was collected.",),
    ),
    FieldSpec(
        "report_date", "date", ("report_date", "date_reported", "reported_on"), ("Date the results were reported.",)
    ),
    FieldSpec(
        "ordering_physician",
        "string",
        ("ordering_physician", "requested_by", "referring_doctor"),
        ("Clinician who ordered the tests.",),
    ),
    FieldSpec(
        "lab_name",
        "string",
        ("lab_name", "laboratory", "performing_lab"),
        ("Name of the laboratory that performed the tests.",),
    ),
    FieldSpec(
        "specimen_type",
        "enum",
        ("specimen_type", "sample_type"),
        ("Type of specimen tested.",),
        options=("whole_blood", "serum", "plasma", "urine"),
    ),
    FieldSpec(
        "fasting",
        "enum",
        ("fasting", "fasting_status"),
        ("Whether the patient was fasting when the sample was taken.",),
        options=("yes", "no"),
    ),
) + tuple(
    FieldSpec(
        key,
        "number",
        _TEST_NAMES[key],
        (
            f"{name} result of this report as the number printed (no units), not a previous result.",
            f"Current {name} value as reported.",
        ),
    )
    for key, name, *_ in TESTS
)

LABS = [
    "Northside Clinical Laboratory",
    "CityPath Diagnostics",
    "Meridian Pathology Services",
    "Lakeview Medical Laboratory",
    "Apex Diagnostic Centre",
    "St. Brigid's Hospital Laboratory",
    "Unity Health Labs",
    "Riverside Reference Laboratory",
    "Crescent Diagnostics",
    "Harbour Pathology",
]
SPECIMEN = {
    "whole_blood": ("Whole blood (EDTA)", "EDTA whole blood", "Blood"),
    "serum": ("Serum", "Serum (SST)"),
    "plasma": ("Plasma", "Fluoride plasma", "Lithium heparin plasma"),
    "urine": ("Urine", "Urine, midstream"),
}


def _fmt(x: float, decimals: int) -> str:
    return f"{x:.{decimals}f}"


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    si = c.code not in ("US",) and rng.random() < 0.8
    date_style = rng.choice(c.date_styles)
    v: dict[str, Value] = {}
    patient = V.person_name(rng)
    v["patient_name"] = Value(
        patient, rng.choice([patient, patient.upper(), ", ".join(reversed(patient.split(" ", 1)))])
    )
    if v["patient_name"].surface != patient:  # "SURNAME, Given" style keeps the same words
        v["patient_name"] = Value(v["patient_name"].surface, v["patient_name"].surface)
    dob = V.date_between(rng, dt.date(1938, 1, 1), dt.date(2006, 12, 31))
    if rng.random() < 0.85:
        v["date_of_birth"] = Value(dob.isoformat(), V.fmt_date(dob, date_style))
    sex = rng.choice(["female", "male"])
    if rng.random() < 0.8:
        v["sex"] = Value(sex, rng.choice([sex.title(), sex[0].upper(), sex.upper()]))
    if rng.random() < 0.8:
        pid = V.ident(rng, rng.choice(["99999999", "MRN-9999999", "AA999999", "999-999-999"]))
        v["patient_id"] = Value(pid, pid)
    acc = V.ident(rng, rng.choice(["99A99999", "LB-9999-99999", "L999999999", "99-999-9999"]))
    v["accession_number"] = Value(acc, acc)
    collected = V.date_between(rng, dt.date(2023, 1, 1), dt.date(2026, 11, 25))
    reported = collected + dt.timedelta(days=rng.choice([0, 1, 1, 2, 3]))
    v["collection_date"] = Value(collected.isoformat(), V.fmt_date(collected, date_style))
    if rng.random() < 0.85:
        v["report_date"] = Value(reported.isoformat(), V.fmt_date(reported, date_style))
    if rng.random() < 0.85:
        doc = V.person_name(rng)
        v["ordering_physician"] = Value(doc, rng.choice([f"Dr. {doc}", f"Dr {doc}", f"{doc}, MD", doc]))
    lab = rng.choice(LABS)
    v["lab_name"] = Value(lab, lab)
    specimen = rng.choice(["whole_blood", "serum", "serum", "plasma"])
    if rng.random() < 0.6:
        v["specimen_type"] = Value(specimen, rng.choice(SPECIMEN[specimen]))
    if rng.random() < 0.5:
        fasting = rng.choice(["yes", "no"])
        v["fasting"] = Value(
            fasting,
            {"yes": rng.choice(["Yes", "Fasting", "Y"]), "no": rng.choice(["No", "Non-fasting", "N"])}[fasting],
        )
    results = []
    for key, name, code, us, si_spec in rng.sample(TESTS, rng.randint(5, 11)):
        unit, lo, hi, dec, ref = si_spec if si else us
        x = round(rng.uniform(lo, hi), dec)
        text = _fmt(x, dec)
        prev = _fmt(round(rng.uniform(lo, hi), dec), dec) if rng.random() < 0.35 else None
        flag = ""
        try:
            if ref.startswith("<") and x >= float(ref[1:]):
                flag = "H"
            elif ref.startswith(">") and x <= float(ref[1:]):
                flag = "L"
            elif "-" in ref:
                a, b = (float(t) for t in ref.split("-"))
                flag = "H" if x > b else "L" if x < a else ""
        except ValueError:
            flag = ""
        v[key] = Value(float(text), text)
        results.append({"key": key, "name": name, "code": code, "unit": unit, "ref": ref, "flag": flag, "prev": prev})
    prev_date = V.fmt_date(collected - dt.timedelta(days=rng.randint(60, 500)), date_style)
    ctx = {
        "country": c,
        "results": results,
        "prev_date": prev_date,
        "date_style": date_style,
        "received": V.fmt_date(collected + dt.timedelta(days=rng.choice([0, 0, 1])), date_style),
        "pathologist": V.person_name(rng),
        "lab_addr": V.address(rng, c),
        "lab_phone": V.phone(rng, c),
    }
    return Record(v, ctx)


def _patient_pairs(r: Record, rng: random.Random) -> list[tuple[str, str]]:
    pairs = [(pick(rng, "Patient", "Name", "Patient Name"), r.m("patient_name"))]
    if r.has("date_of_birth"):
        pairs.append((pick(rng, "DOB", "Date of Birth", "Born"), r.m("date_of_birth")))
    if r.has("sex"):
        pairs.append((pick(rng, "Sex", "Gender"), r.m("sex")))
    if r.has("patient_id"):
        pairs.append((pick(rng, "MRN", "Patient ID", "Hospital No."), r.m("patient_id")))
    return pairs


def _specimen_pairs(r: Record, rng: random.Random) -> list[tuple[str, str]]:
    pairs = [
        (pick(rng, "Accession", "Accession No.", "Specimen ID", "Lab No."), r.m("accession_number")),
        (pick(rng, "Collected", "Collection Date", "Date Collected"), r.m("collection_date")),
        (pick(rng, "Received", "Date Received"), r.context["received"]),
    ]
    if r.has("report_date"):
        pairs.append((pick(rng, "Reported", "Report Date", "Date Reported"), r.m("report_date")))
    if r.has("specimen_type"):
        pairs.append((pick(rng, "Specimen", "Sample Type", "Specimen Type"), r.m("specimen_type")))
    if r.has("fasting"):
        pairs.append((pick(rng, "Fasting", "Fasting status"), r.m("fasting")))
    if r.has("ordering_physician"):
        pairs.append((pick(rng, "Ordering Physician", "Requested by", "Referring Doctor"), r.m("ordering_physician")))
    return pairs


def _result_rows(r: Record, with_prev: bool) -> list[list[str]]:
    rows = []
    for x in r.context["results"]:
        row = [x["name"], r.m(x["key"]), x["flag"], x["unit"], x["ref"]]
        if with_prev:
            row.append(x["prev"] or "")
        rows.append(row)
    return rows


_COMMENTS = [
    "Results should be interpreted in the context of the clinical picture.",
    "Reference intervals are age and sex specific where applicable.",
    "Specimen received in satisfactory condition.",
    "Mildly haemolysed sample; potassium may be falsely elevated.",
    "Please note the change in reference interval for vitamin D from 1 March.",
    "This report supersedes any previous preliminary report.",
]


# ---------- train skins ----------


def table_report(r: Record, rng: random.Random) -> str:
    out = [
        r.m("lab_name"),
        ", ".join(r.context["lab_addr"]),
        f"Tel {r.context['lab_phone']}",
        "",
        pick(rng, "LABORATORY REPORT", "Clinical Chemistry & Haematology Report", "PATHOLOGY REPORT"),
        "",
    ]
    out += kv_lines(rng, _patient_pairs(r, rng)) + [""] + kv_lines(rng, _specimen_pairs(r, rng)) + [""]
    with_prev = any(x["prev"] for x in r.context["results"])
    headers = ["Test", "Result", "Flag", "Units", "Reference Range"]
    if with_prev:
        headers.append(f"Previous ({r.context['prev_date']})")
    out += table(rng, headers, _result_rows(r, with_prev), style=rng.choice(["pipe", "spaces"]))
    out += [
        "",
        "Comments: " + " ".join(rng.sample(_COMMENTS, 2)),
        "",
        f"Electronically verified by {r.context['pathologist']}, {pick(rng, 'Consultant Pathologist', 'MD', 'Laboratory Director')}",
    ]
    return "\n".join(out)


def narrative_letter(r: Record, rng: random.Random) -> str:
    who = r.m("patient_name")
    out = [r.m("lab_name"), "", f"{pick(rng, 'Dear', 'To')} {who},", ""]
    intro = f"Here are the results of the blood test collected on {r.m('collection_date')}"
    if r.has("report_date"):
        intro += f" and reported on {r.m('report_date')}"
    intro += f" (accession {r.m('accession_number')})."
    if r.has("ordering_physician"):
        intro += f" The test was requested by {r.m('ordering_physician')}."
    out.append(intro)
    details = []
    if r.has("date_of_birth"):
        details.append(f"date of birth {r.m('date_of_birth')}")
    if r.has("patient_id"):
        details.append(f"patient number {r.m('patient_id')}")
    if r.has("sex"):
        details.append(f"sex {r.m('sex')}")
    if details:
        out.append("Our records list your " + ", ".join(details) + ".")
    if r.has("specimen_type"):
        out.append(f"The sample type was {r.m('specimen_type')}.")
    if r.has("fasting"):
        out.append(f"Fasting at collection: {r.m('fasting')}.")
    out.append("")
    for x in r.context["results"]:
        line = f"- {x['name']}: {r.m(x['key'])} {x['unit']} (usual range {x['ref']})"
        if x["flag"]:
            line += ", " + ("above" if x["flag"] == "H" else "below") + " the usual range"
        if x["prev"]:
            line += f"; last time it was {x['prev']}"
        out.append(line + ".")
    out += [
        "",
        pick(
            rng,
            "If you have questions about these results, please contact your doctor.",
            "These results have also been sent to your GP.",
        ),
        "",
        "Kind regards,",
        r.context["pathologist"],
    ]
    return "\n".join(out)


def lis_printout(r: Record, rng: random.Random) -> str:
    """A laboratory information system printout: fixed-width columns, test codes, upper case."""
    out = [f"*** {r.m('lab_name')} ***", "RUN DATE " + r.context["received"], ""]
    for label, val in _patient_pairs(r, rng) + _specimen_pairs(r, rng):
        out.append(f"{label.upper():<20}{val}")
    out += ["", f"{'CODE':<6}{'TEST':<36}{'RESULT':>10}  {'FLAG':<5}{'UNITS':<10}{'REF':<12}{'PREV'}"]
    for x in r.context["results"]:
        out.append(
            f"{x['code']:<6}{x['name'].upper():<36}"
            + pad(r.m(x["key"]), 10, right=True)
            + f"  {x['flag']:<5}{x['unit']:<10}{x['ref']:<12}{x['prev'] or '-'}"
        )
    out += ["", "END OF REPORT"]
    return "\n".join(out)


# ---------- eval skins ----------


def portal_export(r: Record, rng: random.Random) -> str:
    """A patient-portal export: one block per result."""
    out = ["My Health Portal - Test Results", ""]
    out += [f"{label}: {val}" for label, val in _patient_pairs(r, rng)] + [""]
    out.append(f"Performing lab: {r.m('lab_name')}")
    out += [f"{label}: {val}" for label, val in _specimen_pairs(r, rng)] + [""]
    for x in r.context["results"]:
        out += [
            f"Result name: {x['name']}",
            f"Value: {r.m(x['key'])}",
            f"Unit: {x['unit']}",
            f"Standard range: {x['ref']}",
            f"Status: Final{' - ' + ('High' if x['flag'] == 'H' else 'Low') if x['flag'] else ''}",
        ]
        if x["prev"]:
            out.append(f"Earlier value ({r.context['prev_date']}): {x['prev']}")
        out.append("")
    out.append("Results are released to the portal after review by your care team.")
    return "\n".join(out)


def fax_copy(r: Record, rng: random.Random) -> str:
    """A faxed report: transmission header, patient and specimen details side by side, results as compact lines."""
    out = [f"FAX FROM: {r.context['lab_phone']}   TO: clinic records   PAGES: {rng.randint(2, 4)}", "-" * 60]
    left = [f"{label}: {val}" for label, val in _patient_pairs(r, rng)]
    right = [f"{label}: {val}" for label, val in _specimen_pairs(r, rng)]
    out += [f"Laboratory: {r.m('lab_name')}", ""] + two_columns(left, right, gap=5) + [""]
    for x in r.context["results"]:
        line = f"{x['name']}  {r.m(x['key'])} {x['flag']} {x['unit']} [{x['ref']}]".replace("  ", " ", 1)
        if x["prev"]:
            line += f"  prev {x['prev']}"
        out.append(line)
    out += ["", "CONFIDENTIAL: intended only for the addressee."]
    return "\n".join(out)


FAMILY = Family(
    "lab_report",
    FIELDS,
    sample,
    train_skins=(table_report, narrative_letter, lis_printout),
    eval_skins=(portal_export, fax_copy),
)
