"""Lucky day: one doctor gets a day off and somebody else takes the shift."""
import random

from config import check
from rules import against_wishes, broken_rule


def find_replacement(situation, schedule, slot=None, doctor=None):
    """
    Finds everybody who can take the shift without breaking any rule.
    Only this one shift changes, the rest of the schedule stays the same.
    :param situation: validated situation
    :param schedule: complete valid schedule
    :param slot: index of the slot with the shift, None means a random shift
    :param doctor: doctor who gets the day off
    :return: dictionary with the shift, sorted candidates and the reasons of the others
    """
    check_schedule(situation, schedule)
    if slot is None:
        shifts = [(i, name) for i, names in enumerate(schedule) for name in names]
        check(shifts, "Nobody works in this schedule.")
        slot, doctor = random.choice(shifts)
    check(0 <= slot < len(schedule) and doctor in schedule[slot],
          "The doctor does not work in this shift.")

    candidates = []
    blocked = []
    for other in situation["doctors"]:
        if other in schedule[slot]:
            continue
        changed = list(schedule)
        changed[slot] = [other if name == doctor else name for name in schedule[slot]]
        rule = broken_rule(situation, changed)
        if rule:
            blocked.append({"name": other, "rule": rule})
        else:
            candidates.append({"name": other, "shifts": sum(other in names for names in changed),
                               "against_wishes": against_wishes(situation, changed)})
    # The best one respects the wishes and has the fewest shifts.
    candidates.sort(key=lambda c: (c["against_wishes"], c["shifts"]))
    return {"slot": slot, "doctor": doctor, "candidates": candidates, "blocked": blocked}


def check_schedule(situation, schedule):
    """Raises ValueError if the schedule does not belong to the situation."""
    slots = situation["slots"]
    belongs = len(schedule) == len(slots) and all(
        len(names) == len(set(names)) == slot["needed"] and set(names) <= set(situation["doctors"])
        for slot, names in zip(slots, schedule))
    check(belongs and broken_rule(situation, schedule) is None,
          "The schedule does not belong to the current run.")
