"""The SROIE item builder's label rules (scripts/build_sroie.py)."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "build_sroie", Path(__file__).resolve().parent.parent / "scripts" / "build_sroie.py"
)
sroie = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sroie)


def test_dates_are_read_day_first():
    assert sroie.parse_date("27/03/2018") == "2018-03-27"
    assert sroie.parse_date("03-02-18") == "2018-02-03"  # day-first, two-digit year = 20YY
    assert sroie.parse_date("22 MAR 2018") == "2018-03-22"
    assert sroie.parse_date("05-JAN-2017") == "2017-01-05"
    assert sroie.parse_date("2018-12-25") == "2018-12-25"
    assert sroie.parse_date("31/02/2018") is None  # no such day
    assert sroie.parse_date("27/03/2018 10:22") is None  # not a bare date: the field is dropped


def test_totals_are_numbers():
    assert sroie.parse_total("$7.60") == 7.6
    assert sroie.parse_total("RM 1,234.50") == 1234.5
    assert sroie.parse_total("") is None


def test_anchor_allows_line_breaks_and_commas_between_words():
    text = "SHOP\nNO.53 55,57 & 59, JALAN SAGU 18,\nTAMAN DAYA,\n81100 JOHOR BAHRU"
    span = sroie.find_anchor("NO.53 55,57 & 59, JALAN SAGU 18, TAMAN DAYA, 81100 JOHOR BAHRU", text)
    assert span is not None and text[span[0] : span[1]].startswith("NO.53") and text[span[1] - 5 : span[1]] == "BAHRU"
    assert sroie.find_anchor("NOT THERE", text) is None
