"""UAE midday break rule: no outdoor work in direct sun from 12:30 to 15:00,
15 June to 15 September (MOHRE ministerial resolution, renewed every year).

Pure Python, so it is fully unit-tested and gives the same answer every time.
"""

from datetime import date, datetime, time

RULE_ID = "UAE-MIDDAY-BREAK"
SEASON_START = (6, 15)  # 15 June, inclusive
SEASON_END = (9, 15)  # 15 September, inclusive
BREAK_START = time(12, 30)  # inclusive
BREAK_END = time(15, 0)  # exclusive: work may resume at 15:00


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
    """Return whether the photo shows a midday-break breach.

    `captured_at` is local Dubai time (GST) as written on the photo or entered by the officer.
    """
    try:
        ts = _parse(captured_at)
    except (ValueError, TypeError):
        return {
            "rule_id": RULE_ID,
            "violation": False,
            "status": "unknown_time",
            "explanation": f"Could not read the capture time '{captured_at}'. "
                           "Ask the officer to enter the time the photo was taken.",
        }

    season = in_season(ts.date())
    hours = in_break_hours(ts.time())
    violation = bool(season and hours and outdoor and workers_visible > 0)

    if violation:
        explanation = (
            f"Photo taken {ts:%d %b %H:%M} shows {workers_visible} worker(s) outdoors during "
            "the midday break (12:30-15:00, 15 Jun-15 Sep). Check whether the work is on the "
            "exempt list (e.g. urgent technical work that cannot be delayed) before filing."
        )
    elif not season:
        explanation = f"{ts:%d %b} is outside the midday-break season (15 Jun-15 Sep)."
    elif not hours:
        explanation = f"{ts:%H:%M} is outside the break hours (12:30-15:00)."
    elif not outdoor:
        explanation = "Work appears to be indoors or shaded, so the midday break does not apply."
    else:
        explanation = "No workers visible, so there is no midday-break breach."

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
    }
