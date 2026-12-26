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
