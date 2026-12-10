"""Cost guard for the demo Space (trebell/groundex-demo): a Modal cron job on CPU, every 10 minutes.

The Space runs on one 24 GB GPU (a10g-small, about $1.00 an hour, or l4x1, about $0.80, when no A10G is free) paid
from Hugging Face credits and sleeps after 30 idle minutes, so a visit costs about half an hour of GPU time. Nothing on Hugging Face caps a Space that is kept awake on
purpose, so this job does:
- it counts the minutes the Space is awake (running or starting with a GPU attached), per period: before
  JUDGING_START and from then on;
- when a wake-up failed for lack of GPU capacity (the Space then stays in an error state until restarted), it
  retries on the other 24 GB GPU type in HARDWARE;
- after 3 hours awake in a row (a normal visit never comes close) it pauses the Space, and restarts it on a later UTC
  day so that it can sleep and wake on visits again;
- before JUDGING_START it allows PRE_LIMIT_MIN awake minutes; past that it pauses the Space until JUDGING_START, so the
  judging week keeps its own budget;
- from JUDGING_START it allows JUDGING_LIMIT_MIN awake minutes, and after that, or after END_DATE, it pauses the Space
  for good. At about $1.00 an hour the two budgets come to at most about $55.
A Space paused by its owner is left alone: the record of a pause made by this job is dropped as soon as the Space is
seen un-paused, so a later pause by the owner is never undone. The Hugging Face token comes from the Modal secret groundex-hf and is never
printed; the counters live in a Modal Dict.

    modal deploy modal_jobs/demo_guard.py           # start the guard
    modal run modal_jobs/demo_guard.py::status      # print its counters
    modal app stop groundex-demo-guard              # stop it
"""

from __future__ import annotations

import datetime as dt

import modal

SPACE = "trebell/groundex-demo"
PERIOD_MIN = 10
STREAK_LIMIT_MIN = 180
JUDGING_START = "2026-12-14"  # UTC date; the competition's cutoff is Dec 14, 07:59 UTC
PRE_LIMIT_MIN = 15 * 60  # raised from 10 h on 12-08 evening: visits used 6 h in two days
JUDGING_LIMIT_MIN = 40 * 60  # raised from 30 h on 12-10: the explorer's live page also wakes the Space
END_DATE = "2027-01-31"
AWAKE = {"RUNNING", "RUNNING_BUILDING", "RUNNING_APP_STARTING", "APP_STARTING"}
HARDWARE = ["a10g-small", "l4x1"]  # 24 GB GPUs that hold the model; tried in turn when one has no capacity
STREAK = "awake 3 hours in a row"
PRE = "pre-judging budget used"

app = modal.App("groundex-demo-guard")
image = modal.Image.debian_slim(python_version="3.12").pip_install("huggingface_hub>=0.34,<2")
state = modal.Dict.from_name("groundex-demo-guard", create_if_missing=True)


def _api():
    import os

    from huggingface_hub import HfApi

    return HfApi(token=os.environ["HF_TOKEN"])


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("groundex-hf")],
    schedule=modal.Period(minutes=PERIOD_MIN),
    timeout=120,
    max_containers=1,
)
def check() -> dict:
    api = _api()
    rt = api.get_space_runtime(SPACE)
    stage = rt.stage
    error = (getattr(rt, "raw", None) or {}).get("errorMessage") or ""
    today = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d")
    judging = today >= JUDGING_START
    s = dict(state.get("s", {}))
    s.setdefault("total_min", 0)
    s.setdefault("streak_min", 0)
    s.setdefault("paused", None)
    s.setdefault("pre_min", s["total_min"])  # minutes counted before this version all fall before JUDGING_START
    s.setdefault("judging_min", 0)
    if stage in AWAKE and rt.hardware:  # a GPU is attached (waiting for capacity is not billed)
        s["total_min"] += PERIOD_MIN
        s["streak_min"] += PERIOD_MIN
        s["judging_min" if judging else "pre_min"] += PERIOD_MIN
    else:
        s["streak_min"] = 0
    reason = None
    if today > END_DATE:
        reason = "end date"
    elif judging and s["judging_min"] >= JUDGING_LIMIT_MIN:
        reason = "judging budget used"
    elif not judging and s["pre_min"] >= PRE_LIMIT_MIN:
        reason = PRE
    elif s["streak_min"] >= STREAK_LIMIT_MIN:
        reason = STREAK
    action = None
    paused = s.get("paused") or {}
    if reason and stage != "PAUSED":
        api.pause_space(SPACE)
        s["paused"], s["streak_min"], action = {"reason": reason, "day": today}, 0, f"paused ({reason})"
    elif (
        stage == "PAUSED"
        and not reason
        and (
            (paused.get("reason") == STREAK and paused.get("day", today) < today)
            or (paused.get("reason") == PRE and judging)
        )
    ):
        api.restart_space(SPACE)  # it sleeps again after 30 idle minutes
        s["paused"], action = None, f"restarted (was: {paused.get('reason')})"
    elif stage == "RUNTIME_ERROR" and "capacity" in error.lower() and not reason:
        # a wake-up found no GPU free: the Space stays in this state until it is restarted, so retry it, on the other
        # GPU type (it costs nothing if it fails again; if it starts, it sleeps again after 30 idle minutes)
        cur = rt.requested_hardware or HARDWARE[0]
        nxt = HARDWARE[(HARDWARE.index(cur) + 1) % len(HARDWARE)] if cur in HARDWARE else HARDWARE[0]
        api.request_space_hardware(SPACE, nxt, sleep_time=1800)
        action = f"no {cur} capacity: retried on {nxt}"
    if stage != "PAUSED" and not (action or "").startswith("paused"):
        s["paused"] = None  # un-paused since (by the owner or by this job): an old record must not restart it later
    s["last"] = {
        "utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "stage": stage,
        "action": action,
    }
    state["s"] = s
    print(s)
    return s


@app.function(image=image, timeout=60)
def status() -> dict:
    s = dict(state.get("s", {}))
    print(s)
    return s
