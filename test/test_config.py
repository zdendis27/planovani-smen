import unittest

from helpers import SITUATIONS, make_situation
from config import load, prepare


class TestConfig(unittest.TestCase):
    def test_all_samples_can_be_loaded(self):
        paths = list(SITUATIONS.glob("*.json"))
        self.assertEqual(len(paths), 5)
        for path in paths:
            with self.subTest(path.name):
                load(path)

    def test_slots(self):
        s = make_situation([], day_count=8)
        self.assertEqual(len(s["slots"]), 16)
        last = s["slots"][-1]
        self.assertEqual((last["date"], last["weekday"], last["shift"], last["week"]),
                         ("2027-01-11", "mon", "night", 1))

    def test_invalid_rules(self):
        invalid = [
            {"type": "unknown"},
            {"type": "ban", "who": "Nobody"},
            {"type": "ban", "who": "Adam", "weekdays": ["monday"]},
            {"type": "ban", "who": "Adam", "shifts": "day"},
            {"type": "ban", "who": "Adam", "from": "4.1.2027"},
            {"type": "ban", "who": "Adam", "shift": "morning"},
            {"type": "count", "who": "Adam", "min": 3, "max": 2, "period": "day"},
            {"type": "count", "who": "Adam", "max": -1, "period": "day"},
            {"type": "count", "who": "Adam", "period": "day"},
            {"type": "count", "who": "Adam", "max": 1},
            {"type": "qualification", "qualification": "surgery", "min": 1},
            {"type": "pair", "who": "Adam", "with": ["Nobody"], "relation": "never"},
        ]
        for rule in invalid:
            with self.subTest(rule), self.assertRaises(ValueError):
                make_situation([rule])

    def test_invalid_day_count_and_date(self):
        with self.assertRaises(ValueError):
            make_situation([], day_count=0)
        with self.assertRaises(ValueError):
            make_situation([], start="2027-02-30")
        with self.assertRaises(ValueError):
            make_situation([], day_count=101)

    def test_reserved_name_and_invalid_wish(self):
        with self.assertRaises(ValueError):
            make_situation([], doctors={"everyone": []})
        s = make_situation([])
        for wish in ({"who": "Nobody"}, {"who": "Adam", "shift": "morning"}, {"shift": "day"}):
            with self.subTest(wish), self.assertRaises(ValueError):
                prepare({**s, "wishes": [wish]})


if __name__ == "__main__":
    unittest.main()
