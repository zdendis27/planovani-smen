"""Shared functions for the tests."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITUATIONS = ROOT / "situations"
sys.path.insert(0, str(ROOT / "src"))


def make_situation(rules, doctors=None, day_count=2, needed=1, start="2027-01-04"):
    """Creates a small situation, 2027-01-04 is Monday."""
    from config import prepare
    staffing = {"day": needed, "night": needed}
    return prepare({
        "title": "test",
        "doctors": doctors or {"Adam": [], "Barbora": [], "Cyril": []},
        "start": start,
        "day_count": day_count,
        "staffing": {"weekday": staffing, "weekend": staffing},
        "rules": rules,
    })


def shorter_vt2(day_count):
    """Has 7612 schedules in 4 days and 108448 schedules in 5 days."""
    from config import load
    s = load(SITUATIONS / "vt2.json")
    return make_situation(s["rules"], s["doctors"], day_count)


def endless():
    """Has no schedule, but the search needs a very long time to find it out."""
    doctors = {name: [] for name in ("Adam", "Barbora", "Cyril", "David", "Eva")}
    rules = [{"type": "count", "who": "everyone", "max": 1, "period": "day"}]
    rules += [{"type": "count", "who": name, "min": 6, "period": "total"} for name in doctors]
    return make_situation(rules, doctors, day_count=14)
