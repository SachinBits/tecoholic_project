"""UAE midday break rule: no outdoor work in direct sun from 12:30 to 15:00,
15 June to 15 September (MOHRE ministerial resolution, renewed every year).

SCOPE: this is a work-schedule COMPLIANCE check (was outdoor work happening during the
ban window?). It is NOT evidence that any worker is suffering heat stress: that depends on
the person, hydration, acclimatisation, shade, humidity and workload, which a photo and a
clock cannot show.

Pure Python, so it is fully unit-tested and gives the same answer every time.
"""

from datetime import date, datetime, time

RULE_ID = "UAE-MIDDAY-BREAK"
SEASON_START = (6, 15)  # 15 June, inclusive
SEASON_END = (9, 15)  # 15 September, inclusive
BREAK_START = time(12, 30)  # inclusive
BREAK_END = time(15, 0)  # exclusive: work may resume at 15:00
SCOPE = ("Work-schedule compliance check only. It does not measure or prove heat stress in "
         "any individual worker.")


def _parse(captured_at: str) -> datetime:
    value = captured_at.strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                "%Y:%m:%d %H:%M:%S"):
        try:
            return datetime.strptime(value[:19], fmt)
        except ValueError:
            continue
    return datetime.fromisoformat(value)  # last try, may raise


def in_season(d: date) -> bool:
    return SEASON_START <= (d.month, d.day) <= SEASON_END


def in_break_hours(t: time) -> bool:
    return BREAK_START <= t < BREAK_END


def check_heat_rule(captured_at: str, outdoor: bool, workers_visible: int) -> dict:
    """Return whether the photo suggests midday-break non-compliance (schedule, not heat stress).

    `captured_at` is local Dubai time (GST) as written on the photo or entered by the officer.
    """
    try:
        ts = _parse(captured_at)
    except (ValueError, TypeError):
        return {
            "rule_id": RULE_ID,
            "violation": False,
            "status": "unknown_time",
            "explanation": ("No capture time recorded for this photo, so the midday-break window "
                            "was not checked. Enter the time the photo was taken to check it."
                            if not (captured_at or "").strip() else
                            f"Could not read the capture time '{captured_at}'. Enter the time the "
                            "photo was taken to check the midday-break window."),
            "scope": SCOPE,
        }

    season = in_season(ts.date())
    hours = in_break_hours(ts.time())
    violation = bool(season and hours and outdoor and workers_visible > 0)

    if violation:
        explanation = (
            f"Possible midday-break non-compliance: photo taken {ts:%d %b %H:%M} shows "
            f"{workers_visible} worker(s) working outdoors during the ban window (12:30-15:00, "
            "15 Jun-15 Sep). This is a work-schedule check, not evidence of heat stress in any "
            "worker. Confirm the time, that the area is not shaded, and that the task is not "
            "on the exempt list before filing."
        )
    elif not season:
        explanation = f"{ts:%d %b} is outside the midday-break season (15 Jun-15 Sep)."
    elif not hours:
        explanation = f"{ts:%H:%M} is outside the break hours (12:30-15:00)."
    elif not outdoor:
        explanation = "Work appears to be indoors or shaded, so the midday break does not apply."
    else:
        explanation = "No workers visible, so there is no midday-break issue."

    return {
        "rule_id": RULE_ID,
        "violation": violation,
        "status": "violation" if violation else "compliant",
        "captured_at": ts.isoformat(timespec="minutes"),
        "in_season": season,
        "in_break_hours": hours,
        "outdoor": outdoor,
        "workers_visible": workers_visible,
        "explanation": explanation,
        "scope": SCOPE,
    }
