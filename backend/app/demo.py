"""Demo mode: a separate database filled with plausible, clearly fake activity.

Switched on with FAIRTEILER_DEMO=1. In demo mode the app
  * uses its own database (FAIRTEILER_DEMO_DB, default demo.db beside the
    real one), so real reports are never touched or mixed with fake ones,
  * regenerates the fake reports and usage counters relative to "now" on
    every start (restart the service to refresh them before a presentation),
  * sends no push notifications at all (reports and baskets),
  * tells the frontend via /api/health, which then shows a demo banner.
"""

import datetime as dt
import hashlib
import os
import random

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import seed
from app.models import (
    ACCESS_OK,
    BROUGHT,
    CLEANED,
    EMPTY,
    FOOD_TAGS,
    NEEDS_CLEANING,
    NEEDS_MAINTENANCE,
    TAKEN,
    Report,
    UsageCounter,
)


def enabled() -> bool:
    return os.environ.get("FAIRTEILER_DEMO", "").strip().lower() in ("1", "true", "yes", "on")


def db_url(default_url: str) -> str:
    """The demo database URL, derived from the real one unless set explicitly."""
    explicit = os.environ.get("FAIRTEILER_DEMO_DB")
    if explicit:
        return explicit
    if default_url.startswith("sqlite:///") and default_url.endswith(".db"):
        return default_url[: -len(".db")] + "-demo.db"
    return "sqlite:///" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "demo.db")


# shown on the transparency page instead of the (empty) demo table
DEMO_PUSH_SUBSCRIPTIONS = 47

# current state per Fairteiler, in order: about half have food, some empty
STATE_ROTATION = ["food", "food", "empty", "food", "quiet", "food", "empty", "quiet", "food", "quiet"]


def _device(rng: random.Random) -> str:
    return hashlib.sha256(f"demo-device-{rng.randrange(400)}".encode()).hexdigest()


def _tags(rng: random.Random) -> list[str]:
    weights = [5, 3, 4, 2, 1, 1, 1]
    picked = set(rng.choices(FOOD_TAGS, weights=weights, k=rng.choice([1, 1, 2, 2, 3])))
    return [t for t in FOOD_TAGS if t in picked]


def _at(now: dt.datetime, days_ago: int, rng: random.Random, peak_hour: int) -> dt.datetime:
    """A time on a past day, clustered around the Fairteiler's busy hour (local ≈ UTC+1)."""
    hour = min(21, max(7, int(rng.gauss(peak_hour, 2.0))))
    day = (now - dt.timedelta(days=days_ago)).date()
    when = dt.datetime(day.year, day.month, day.day, hour - 1, rng.randrange(60), tzinfo=dt.timezone.utc)
    return min(when, now - dt.timedelta(minutes=rng.randrange(5, 40)))


def populate(session: Session, now: dt.datetime | None = None, seed_value: int = 42) -> int:
    """Replace all reports and usage counters with fake ones. Returns report count."""
    now = now or dt.datetime.now(dt.timezone.utc)
    rng = random.Random(seed_value)
    session.execute(delete(Report))
    session.execute(delete(UsageCounter))

    rows = seed.all_fairteiler(session)
    created = 0

    def add(fid: int, type_: str, when: dt.datetime, tags: list[str] | None = None) -> None:
        nonlocal created
        session.add(
            Report(
                fairteiler_id=fid,
                type=type_,
                tags=tags or [],
                device_hash=_device(rng),
                created_at=when.astimezone(dt.timezone.utc).replace(tzinfo=None),
            )
        )
        created += 1

    for index, row in enumerate(rows):
        popularity = rng.choice([0.3, 0.6, 1.0, 1.0, 1.6, 2.2])
        peak = rng.choice([10, 13, 16, 17, 18])
        # history: 14 days of brought/taken, an occasional empty
        for days_ago in range(1, 14):
            for _ in range(rng.choices([0, 1, 2, 3, 4], weights=[3, 4, 3, 2, 1])[0]):
                if rng.random() > popularity / 2.2 + 0.15:
                    continue
                kind = rng.choices([BROUGHT, TAKEN, EMPTY], weights=[5, 4, 1])[0]
                add(row.id, kind, _at(now, days_ago, rng, peak), _tags(rng) if kind == BROUGHT else None)

        # current state: roughly half have food, some empty, the rest quiet
        state = STATE_ROTATION[index % len(STATE_ROTATION)]
        if state == "food":
            minutes = rng.choice([4, 12, 25, 48, 75, 130, 210, 340])
            add(row.id, TAKEN, now - dt.timedelta(minutes=minutes + rng.randrange(60, 180)))
            add(row.id, BROUGHT, now - dt.timedelta(minutes=minutes), _tags(rng))
            if rng.random() < 0.4:
                add(row.id, TAKEN, now - dt.timedelta(minutes=max(1, minutes // 2)))
        elif state == "empty":
            add(row.id, BROUGHT, now - dt.timedelta(hours=rng.randrange(6, 10)), _tags(rng))
            add(row.id, EMPTY, now - dt.timedelta(minutes=rng.randrange(20, 240)))

        # a few care flags and accessibility votes
        roll = rng.random()
        if roll < 0.08:
            add(row.id, NEEDS_CLEANING, now - dt.timedelta(hours=rng.randrange(3, 30)))
        elif roll < 0.12:
            add(row.id, NEEDS_MAINTENANCE, now - dt.timedelta(days=rng.randrange(1, 5)))
        elif roll < 0.25:
            add(row.id, CLEANED, now - dt.timedelta(days=rng.randrange(1, 6)))
        if row.accessible is None and rng.random() < 0.3:
            for _ in range(rng.randrange(1, 4)):
                add(row.id, ACCESS_OK, now - dt.timedelta(days=rng.randrange(1, 60)))

    # anonymous usage counters for the transparency page, growing gently
    today = now.date()
    for offset in range(14):
        day = today - dt.timedelta(days=offset)
        weekend = 1.25 if day.weekday() >= 5 else 1.0
        growth = 1.0 + (13 - offset) * 0.04
        base = rng.randrange(110, 170) * weekend * growth
        if offset == 0:
            base *= min(1.0, max(0.15, (now.hour + 1) / 24))
        session.add(UsageCounter(day=day.isoformat(), metric="list_views", count=int(base)))
        session.add(UsageCounter(day=day.isoformat(), metric="detail_views", count=int(base * rng.uniform(0.45, 0.6))))

    session.flush()
    return created


TRICKLE_MIN_SECONDS = 3 * 60
TRICKLE_MAX_SECONDS = 9 * 60


def trickle(session: Session, rng: random.Random, now: dt.datetime | None = None) -> Report | None:
    """One new fake report (no push) plus a few page views, so a running demo
    keeps looking used: the newest report always reads "x min ago"."""
    now = now or dt.datetime.now(dt.timezone.utc)
    rows = seed.all_fairteiler(session)
    if not rows:
        return None
    # the first few on the list are the busy ones
    weights = [3 if i < 4 else 1 for i in range(len(rows))]
    row = rng.choices(rows, weights=weights)[0]
    kind = rng.choices([BROUGHT, TAKEN, EMPTY], weights=[11, 7, 2])[0]
    report = Report(
        fairteiler_id=row.id,
        type=kind,
        tags=_tags(rng) if kind == BROUGHT else [],
        device_hash=_device(rng),
        created_at=now.astimezone(dt.timezone.utc).replace(tzinfo=None),
    )
    session.add(report)
    from app import usage

    for _ in range(rng.randrange(2, 9)):
        usage.count(session, "list_views")
    for _ in range(rng.randrange(1, 5)):
        usage.count(session, "detail_views")
    session.flush()
    return report


def start_trickle(session_factory, seed_value: int = 7) -> None:
    """Background thread for demo mode only; dies with the process."""
    import threading
    import time

    rng = random.Random(seed_value)

    def loop() -> None:
        while True:
            time.sleep(rng.uniform(TRICKLE_MIN_SECONDS, TRICKLE_MAX_SECONDS))
            try:
                with session_factory() as session:
                    trickle(session, rng)
                    session.commit()
            except Exception:  # noqa: BLE001 — a demo nicety must never crash the API
                import logging

                logging.getLogger(__name__).exception("demo trickle failed")

    threading.Thread(target=loop, name="demo-trickle", daemon=True).start()
