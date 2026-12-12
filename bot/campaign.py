"""Timing: 12:00 Paris every day, plus the 2-week test and later checkpoints."""
import calendar
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def checkpoint_dates(start: date, cfg: dict, until: date) -> list[tuple[str, date]]:
    c = cfg["campaign"]
    out = []
    for spec in c["checkpoints"]:
        n, unit = int(spec[:-1]), spec[-1]
        out.append((spec, start + timedelta(days=n) if unit == "d" else add_months(start, n)))
    step = c.get("repeat_every_months_after_last", 3)
    last_spec = c["checkpoints"][-1]
    months = int(last_spec[:-1]) if last_spec.endswith("m") else 0
    while out[-1][1] <= until and step:
        months += step
        out.append((f"{months}m", add_months(start, months)))
    return out


def slot_times(cfg: dict, day: date) -> list[datetime]:
    tz = ZoneInfo(cfg["timezone"])
    res = []
    for t in cfg["post_times"]:
        hh, mm = map(int, t.split(":"))
        res.append(datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz))
    return res


def window_status(cfg: dict, now: datetime, early_min: int = 60, late_min: int = 180) -> str:
    """'ok' if we should run now (then sleep until 12:00), 'early' or 'late' otherwise.

    GitHub cron runs in UTC and ignores daylight saving, so the workflow fires twice
    (one hour apart) and this check lets only the right one through.
    """
    first = slot_times(cfg, now.astimezone(ZoneInfo(cfg["timezone"])).date())[0]
    delta = (first - now).total_seconds() / 60
    if delta > early_min:
        return "early"
    if delta < -late_min:
        return "late"
    return "ok"


def next_slot(cfg: dict, now: datetime, done: list[str], early_min: int = 60, late_min: int = 90):
    """The posting slot this run is for: starts within the next `early_min` minutes or started
    less than `late_min` minutes ago, and not posted yet. Returns (slot, reason)."""
    local = now.astimezone(ZoneInfo(cfg["timezone"]))
    from datetime import timedelta
    cands = slot_times(cfg, local.date()) + slot_times(cfg, local.date() + timedelta(days=1))
    for s in cands:
        delta = (s - now).total_seconds() / 60
        if -late_min <= delta <= early_min:
            if s.isoformat() in done:
                return None, f"slot {s:%d/%m %H:%M} already posted"
            return s, "ok"
    return None, "no slot in this window"
