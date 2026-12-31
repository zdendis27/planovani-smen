import random
import unittest
from itertools import islice

from helpers import SITUATIONS, make_situation
from config import load
from replacement import find_replacement
from rules import is_whole_schedule_valid
from worker import search

A, B, C = ("Adam",), ("Barbora",), ("Cyril",)
ONE_PER_DAY = {"type": "count", "who": "everyone", "max": 1, "period": "day"}


class TestReplacement(unittest.TestCase):
    def test_candidates_and_blocking_rules(self):
        ban = {"type": "ban", "who": "Cyril", "weekdays": ["mon"]}
        s = make_situation([ONE_PER_DAY, ban],
                           doctors={"Adam": [], "Barbora": [], "Cyril": [], "Dana": []})
        result = find_replacement(s, [A, B, A, B], 0, "Adam")
        self.assertEqual([c["name"] for c in result["candidates"]], ["Dana"])
        self.assertEqual(result["blocked"], [{"name": "Barbora", "rule": ONE_PER_DAY},
                                             {"name": "Cyril", "rule": ban}])

    def test_nobody_can_if_the_doctor_would_lose_the_minimum(self):
        minimum = {"type": "count", "who": "Adam", "min": 2, "period": "total"}
        s = make_situation([minimum])
        result = find_replacement(s, [A, B, A, B], 0, "Adam")
        self.assertEqual(result["candidates"], [])
        self.assertEqual([b["rule"] for b in result["blocked"]], [minimum, minimum])

    def test_doctor_with_fewer_shifts_is_first(self):
        s = make_situation([])
        result = find_replacement(s, [A, B, B, A], 0, "Adam")
        self.assertEqual(result["candidates"],
                         [{"name": "Cyril", "shifts": 1, "against_wishes": 0},
                          {"name": "Barbora", "shifts": 3, "against_wishes": 0}])

    def test_wishes_are_more_important_than_number_of_shifts(self):
        s = make_situation([])
        s["wishes"] = [{"who": "Cyril", "shift": "night"}]
        result = find_replacement(s, [A, B, B, A], 0, "Adam")
        self.assertEqual([c["name"] for c in result["candidates"]], ["Barbora", "Cyril"])

    def test_colleague_from_the_same_shift_is_not_offered(self):
        s = make_situation([], needed=2)
        ab, bc = ("Adam", "Barbora"), ("Barbora", "Cyril")
        result = find_replacement(s, [ab, bc, ab, bc], 0, "Adam")
        self.assertEqual([c["name"] for c in result["candidates"]], ["Cyril"])
        self.assertEqual(result["blocked"], [])

    def test_replacement_never_breaks_a_rule(self):
        generator = random.Random(1)
        for name in ("vt2", "vu3", "o4v"):
            s = load(SITUATIONS / f"{name}.json")
            for schedule in islice(search(s), 0, 300, 30):
                index = generator.randrange(len(schedule))
                doctor = generator.choice(schedule[index])
                result = find_replacement(s, schedule, index, doctor)
                offered = {c["name"] for c in result["candidates"]}
                for other in set(s["doctors"]) - set(schedule[index]):
                    changed = [list(slot) for slot in schedule]
                    changed[index][changed[index].index(doctor)] = other
                    with self.subTest(name, doctor=doctor, other=other):
                        self.assertEqual(other in offered, is_whole_schedule_valid(s, changed))

    def test_random_shift(self):
        s = make_situation([])
        schedule = [A, B, C, A]
        for _ in range(20):
            result = find_replacement(s, schedule)
            self.assertIn(result["doctor"], schedule[result["slot"]])

    def test_wrong_input(self):
        s = make_situation([ONE_PER_DAY])
        valid = [A, B, A, B]
        for schedule, slot, doctor in (([A, A, B, B], 0, "Adam"), ([A, B], 0, "Adam"),
                                       (valid, 0, "Barbora"), (valid, 9, "Adam"),
                                       (valid, -1, "Barbora"),
                                       ([("Nobody",), B, A, B], 0, "Nobody"),
                                       ([("Adam", "Cyril"), B, A, B], 0, "Adam")):
            with self.subTest(schedule=schedule, slot=slot), self.assertRaises(ValueError):
                find_replacement(s, schedule, slot, doctor)
        nobody_works = make_situation([], needed=0)
        with self.assertRaises(ValueError):
            find_replacement(nobody_works, [(), (), (), ()])


if __name__ == "__main__":
    unittest.main()
