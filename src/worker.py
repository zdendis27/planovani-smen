"""Search for valid schedules using backtracking."""
from itertools import combinations

from rules import is_valid


def search(situation, schedule=()):
    """
    Generates all valid schedules that begin with the given slots.
    :param situation: validated situation
    :param schedule: already filled beginning of the schedule
    :return: generator of complete schedules
    """
    schedule = list(schedule)
    if len(schedule) == len(situation["slots"]):
        yield schedule
        return
    needed = situation["slots"][len(schedule)]["needed"]
    for doctors in combinations(situation["doctors"], needed):
        extended = schedule + [doctors]
        if is_valid(situation, extended):
            yield from search(situation, extended)


def find_impossible_day(situation):
    """
    Finds the first day that cannot be filled even on its own.
    Without this check the search would try all previous days again and again.
    Only rules that do not depend on other days are used.
    :param situation: validated situation
    :return: date of the day, or None if there is no such day
    """
    rules = [rule for rule in situation["rules"]
             if rule["type"] in ("ban", "qualification", "pair") or rule.get("period") == "day"]
    for i in range(0, len(situation["slots"]), 2):
        one_day = {"doctors": situation["doctors"], "rules": rules,
                   "slots": situation["slots"][i:i + 2]}
        if next(search(one_day), None) is None:
            return situation["slots"][i]["date"]
    return None
