import unittest
from itertools import combinations, islice, product

from helpers import SITUATIONS, make_situation
from config import load
from rules import is_whole_schedule_valid
from worker import find_impossible_day, search


def brute_force(situation):
    """Tries every possible schedule without backtracking."""
    options = [combinations(situation["doctors"], slot["needed"]) for slot in situation["slots"]]
    return [list(schedule) for schedule in product(*options)
            if is_whole_schedule_valid(situation, list(schedule))]


class TestSearch(unittest.TestCase):
    def test_vo1_has_exactly_four_schedules(self):
        a, b = ("Adam",), ("Barbora",)
        found = list(search(load(SITUATIONS / "vo1.json")))
        self.assertEqual(found, [[a, b, a, b], [a, b, b, a], [b, a, a, b], [b, a, b, a]])

    def test_r5x_friday_cannot_be_filled(self):
        self.assertEqual(find_impossible_day(load(SITUATIONS / "r5x.json")), "2027-01-08")

    def test_r5x_friday_alone_has_no_schedule(self):
        s = load(SITUATIONS / "r5x.json")
        friday = make_situation(s["rules"], s["doctors"], day_count=1, needed=2,
                                start="2027-01-08")
        self.assertEqual(list(search(friday)), [])

    def test_other_samples_have_no_impossible_day(self):
        for name in ("vo1", "vt2", "vu3", "o4v"):
            with self.subTest(name):
                self.assertIsNone(find_impossible_day(load(SITUATIONS / f"{name}.json")))

    def test_vu3_ten_different_schedules(self):
        s = load(SITUATIONS / "vu3.json")
        found = list(islice(search(s), 10))
        self.assertEqual(len({tuple(schedule) for schedule in found}), 10)
        self.assertTrue(all(is_whole_schedule_valid(s, schedule) for schedule in found))

    def test_o4v_has_a_schedule(self):
        s = load(SITUATIONS / "o4v.json")
        schedule = next(search(s))
        self.assertEqual(len(schedule), 56)
        self.assertTrue(is_whole_schedule_valid(s, schedule))

    def test_four_days_of_vt2_match_independent_calculation(self):
        s = load(SITUATIONS / "vt2.json")
        shorter = make_situation(s["rules"], s["doctors"], day_count=4)
        self.assertEqual(sum(1 for _ in search(shorter)), 7612)

    def test_same_result_as_brute_force(self):
        rules = [
            {"type": "count", "who": "everyone", "max": 1, "period": "day"},
            {"type": "count", "who": "Adam", "min": 2, "period": "total"},
            {"type": "sequence", "who": "everyone", "after": "night", "forbidden": "day"},
            {"type": "days_in_row", "who": "Barbora", "max": 1},
            {"type": "pair", "who": "Cyril", "with": ["Dana"], "relation": "never"},
        ]
        doctors = {"Adam": [], "Barbora": [], "Cyril": [], "Dana": [], "Eva": []}
        for needed, day_count in ((1, 3), (2, 2)):
            s = make_situation(rules, doctors, day_count, needed)
            expected = brute_force(s)
            self.assertGreater(len(expected), 0)
            self.assertEqual(list(search(s)), expected)

    def test_given_beginning_limits_the_search(self):
        found = list(search(load(SITUATIONS / "vo1.json"), [("Adam",)]))
        self.assertEqual(len(found), 2)
        self.assertTrue(all(schedule[0] == ("Adam",) for schedule in found))


if __name__ == "__main__":
    unittest.main()
