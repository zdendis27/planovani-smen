import unittest

from helpers import make_situation
from rules import against_wishes, is_valid, is_whole_schedule_valid

A, B, C = ("Adam",), ("Barbora",), ("Cyril",)


class TestRules(unittest.TestCase):
    def test_ban_on_weekday(self):
        s = make_situation([{"type": "ban", "who": "Adam", "weekdays": ["mon"]}])
        self.assertFalse(is_valid(s, [A]))
        self.assertTrue(is_valid(s, [B]))
        self.assertTrue(is_valid(s, [B, C, A]))  # Tuesday

    def test_ban_on_shift(self):
        s = make_situation([{"type": "ban", "who": "Adam", "shift": "day"}])
        self.assertFalse(is_valid(s, [A]))
        self.assertTrue(is_valid(s, [B, A]))

    def test_ban_in_date_range_with_exception(self):
        s = make_situation([{"type": "ban", "who": "Adam", "from": "2027-01-05",
                             "to": "2027-01-07", "except": ["2027-01-06"]}], day_count=5)
        allowed = [is_valid(s, [B] * (2 * day) + [A]) for day in range(5)]
        self.assertEqual(allowed, [True, False, True, False, True])

    def test_count_max_per_day(self):
        s = make_situation([{"type": "count", "who": "everyone", "max": 1, "period": "day"}])
        self.assertFalse(is_valid(s, [A, A]))
        self.assertTrue(is_valid(s, [A, B, A]))

    def test_count_min_total(self):
        s = make_situation([{"type": "count", "who": "Adam", "min": 2, "period": "total"}])
        self.assertTrue(is_valid(s, [B, B]))        # two slots remain, still possible
        self.assertFalse(is_valid(s, [B, B, B]))    # one slot remains, no longer possible
        self.assertTrue(is_valid(s, [B, B, A, A]))

    def test_count_min_of_one_shift(self):
        s = make_situation([{"type": "count", "who": "Adam", "min": 1, "shift": "day",
                             "period": "total"}])
        self.assertFalse(is_whole_schedule_valid(s, [B, A, B]))
        self.assertTrue(is_whole_schedule_valid(s, [B, A, A]))

    def test_count_per_week_starts_again_next_week(self):
        s = make_situation([{"type": "count", "who": "Adam", "max": 1, "period": "week"}],
                           day_count=8)
        self.assertFalse(is_valid(s, [A] + [B] * 12 + [A]))
        self.assertTrue(is_valid(s, [A] + [B] * 13 + [A]))

    def test_qualification(self):
        s = make_situation([{"type": "qualification", "qualification": "surgery", "min": 1}],
                           doctors={"Adam": ["surgery"], "Barbora": [], "Cyril": []})
        self.assertTrue(is_valid(s, [("Adam", "Barbora")]))
        self.assertFalse(is_valid(s, [("Barbora", "Cyril")]))

    def test_pair_never_together(self):
        s = make_situation([{"type": "pair", "who": "Adam", "with": ["Barbora"],
                             "relation": "never"}])
        self.assertFalse(is_valid(s, [("Adam", "Barbora")]))
        self.assertTrue(is_valid(s, [("Adam", "Cyril")]))
        self.assertTrue(is_valid(s, [("Barbora", "Cyril")]))

    def test_pair_only_with(self):
        s = make_situation([{"type": "pair", "who": "Adam", "with": ["Barbora"],
                             "relation": "only"}])
        self.assertTrue(is_valid(s, [("Adam", "Barbora")]))
        self.assertFalse(is_valid(s, [("Adam", "Cyril")]))
        self.assertTrue(is_valid(s, [("Barbora", "Cyril")]))

    def test_sequence(self):
        s = make_situation([{"type": "sequence", "who": "everyone", "after": "night",
                             "forbidden": "day"}])
        self.assertFalse(is_valid(s, [B, A, A]))
        self.assertTrue(is_valid(s, [B, A, B, A]))

    def test_days_in_row(self):
        s = make_situation([{"type": "days_in_row", "who": "Adam", "max": 2}], day_count=4)
        self.assertTrue(is_valid(s, [A, B, B, A]))
        self.assertFalse(is_valid(s, [A, B, B, A, A]))
        self.assertTrue(is_valid(s, [A, B, B, A, B, B, A]))

    def test_whole_schedule_finds_error_in_the_middle(self):
        s = make_situation([{"type": "ban", "who": "Adam", "weekdays": ["mon"]}])
        self.assertFalse(is_whole_schedule_valid(s, [A, B, C, B]))
        self.assertTrue(is_whole_schedule_valid(s, [C, B, A, B]))

    def test_against_wishes(self):
        s = make_situation([])
        s["wishes"] = [{"who": "Adam", "shift": "night"}, {"who": "Barbora", "weekdays": ["tue"]}]
        self.assertEqual(against_wishes(s, [B, A, B, A]), 1)    # Barbora on Monday
        self.assertEqual(against_wishes(s, [A, B, A, C]), 3)


if __name__ == "__main__":
    unittest.main()
