"""Cost guard for the demo Space (trebell/groundex-demo): a Modal cron job on CPU, every 10 minutes.

The Space runs on one L4 paid from Hugging Face credits and sleeps after 30 idle minutes, so a visit costs about half
an hour of GPU time. Nothing on Hugging Face caps a Space that is kept awake on purpose, so this job does:
- it counts the minutes the Space is awake (running or starting on its GPU);
- after 3 hours awake in a row (a normal visit never comes close) it pauses the Space, and restarts it on a later UTC
  day so that it can sleep and wake on visits again;
- after 40 hours awake in all, or after END_DATE, it pauses the Space for good.
A Space paused by its owner is left alone. The Hugging Face token comes from the Modal secret groundex-hf and is never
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
TOTAL_LIMIT_MIN = 40 * 60
END_DATE = "2027-01-31"
AWAKE = {"RUNNING", "RUNNING_BUILDING", "RUNNING_APP_STARTING", "APP_STARTING"}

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
    stage = api.get_space_runtime(SPACE).stage
    today = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d")
    s = dict(state.get("s", {"total_min": 0, "streak_min": 0, "paused": None}))
    if stage in AWAKE:
        s["total_min"] += PERIOD_MIN
        s["streak_min"] += PERIOD_MIN
    else:
        s["streak_min"] = 0
    reason = None
    if today > END_DATE:
        reason = "end date"
    elif s["total_min"] >= TOTAL_LIMIT_MIN:
        reason = "total limit"
    elif s["streak_min"] >= STREAK_LIMIT_MIN:
        reason = "awake 3 hours in a row"
    action = None
    if reason and stage != "PAUSED":
        api.pause_space(SPACE)
        s["paused"], s["streak_min"], action = {"reason": reason, "day": today}, 0, f"paused ({reason})"
    elif (
        stage == "PAUSED"
        and s.get("paused")
        and s["paused"]["reason"] == "awake 3 hours in a row"
        and s["paused"]["day"] < today
    ):
        api.restart_space(SPACE)  # it sleeps again after 30 idle minutes
        s["paused"], action = None, "restarted after a day paused"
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
