"""What surrounds a document in real inboxes and scans: a forwarding note before it, notices after it.

The forwarding note carries its own dates and references, clearly labelled, as decoys for date and number fields.
Train and eval use different wordings so eval documents stay unlike training documents.
"""

from __future__ import annotations

import datetime as dt
import random

from . import values as V

_COVER = {
    "train": [
        "---------- Forwarded message ----------\nFrom: {person} <{mail}>\nDate: {date}\nSubject: {subject}\n\nHi, forwarding this for our records, ref {ref}. Thanks.\n",
        "Note to file ({date}): received from {person}, filed under {ref}.\n",
        "Scanned by {person} on {date} - batch {ref}\n",
        "From the shared mailbox, {date}. Please process; ticket {ref}.\n",
    ],
    "eval": [
        "Attachment exported from the document archive on {date} by {person} (case {ref}).\n",
        "--- Original document follows (uploaded {date}, upload id {ref}) ---\n",
        "Fwd by {person}, {date}: see below, our reference {ref}.\n",
    ],
}
_NOTES = {
    "train": [
        "Please keep this document for your records. If anything here looks wrong, contact us within 14 days.",
        "This document was produced automatically. Figures are shown as recorded at the time of issue.",
        "Our privacy notice explains how we use personal data and is available on request.",
        "Calls may be recorded for training and quality purposes. Lines are open on weekdays.",
        "Information in this document is confidential and intended only for the named recipient.",
    ],
    "eval": [
        "Retention: archive for the statutory period. Destroy securely when no longer needed.",
        "Errors and omissions excepted. Subject to the general terms in force on the date of issue.",
        "If you received this in error, notify the sender and delete all copies.",
        "Large print and other formats are available. Ask us for details.",
    ],
}
_SUBJECTS = ["FW: document", "Fwd: scan", "Copy for accounts", "Please file", "For your records"]


def wrap(
    document: str, split: str, rng: random.Random, p_before: float = 0.3, p_after: float = 0.3
) -> tuple[str, str]:
    """Text to put before and after a document (each possibly empty)."""
    pool = "eval" if split == "eval" else "train"
    before = after = ""
    if rng.random() < p_before:
        person = V.person_name(rng)
        d = V.date_between(rng, dt.date(2023, 1, 1), dt.date(2026, 11, 30))
        style = rng.choice(["long_us", "long_eu", "iso", "dash_mon"])
        before = (
            rng.choice(_COVER[pool]).format(
                person=person,
                mail=V.email_for(rng, person, "Clearview Shared"),
                date=V.fmt_date(d, style),
                subject=rng.choice(_SUBJECTS),
                ref=V.ident(rng, rng.choice(["99999", "AA-9999", "T-999999"])),
            )
            + "\n"
        )
    if rng.random() < p_after:
        after = "\n\n" + " ".join(rng.sample(_NOTES[pool], rng.randint(1, 3)))
    return before, after
