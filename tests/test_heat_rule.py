import pytest

from app.tools.heat_rule import check_heat_rule


@pytest.mark.parametrize("ts,expected", [
    ("2026-06-14T13:00", False),   # day before season
    ("2026-06-15T13:00", True),    # first day
    ("2026-09-15T13:00", True),    # last day
    ("2026-09-16T13:00", False),   # day after
    ("2026-07-14T12:29", False),   # one minute before break
    ("2026-07-14T12:30", True),    # break starts
    ("2026-07-14T14:59", True),
    ("2026-07-14T15:00", False),   # work may resume
    ("2026:07:14 13:00:00", True), # EXIF format
])
def test_boundaries(ts, expected):
    assert check_heat_rule(ts, outdoor=True, workers_visible=2)["violation"] is expected


def test_indoor_is_not_a_violation():
    r = check_heat_rule("2026-07-14T13:00", outdoor=False, workers_visible=4)
    assert r["violation"] is False and "indoors" in r["explanation"]


def test_no_workers_is_not_a_violation():
    assert check_heat_rule("2026-07-14T13:00", True, 0)["violation"] is False


def test_unknown_time():
    r = check_heat_rule("", True, 3)
    assert r["status"] == "unknown_time" and r["violation"] is False
