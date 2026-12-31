"""Planning rules, every rule type has one function.

A schedule is a list of slots and every slot is a tuple of doctor names.
The rule functions check only the last added slot, the previous ones were
already checked. All of them have the same parameters:
    rule       one rule from the situation
    situation  validated situation
    schedule   schedule filled so far
and return True if the rule is not broken.
"""
from config import SHIFTS


def ban(rule, situation, schedule):
    """The doctor must not work in the given days or shifts."""
    return rule["who"] not in schedule[-1]


def count(rule, situation, schedule):
    """The doctor has at least min and at most max slots in the period."""
    slots = situation["slots"]
    last = len(schedule) - 1
    in_period = [i for i, slot in enumerate(slots)
                 if in_same_period(slot, slots[last], rule["period"])
                 and rule.get("shift", slot["shift"]) == slot["shift"]]
    filled = [i for i in in_period if i <= last]
    remaining = len(in_period) - len(filled)
    for doctor in affected(rule, situation["doctors"]):
        worked = sum(doctor in schedule[i] for i in filled)
        if worked > rule.get("max", worked):
            return False
        if worked + remaining < rule.get("min", 0):
            return False
    return True


def qualification(rule, situation, schedule):
    """There are enough doctors with the qualification in the slot."""
    doctors = situation["doctors"]
    qualified = [name for name in schedule[-1] if rule["qualification"] in doctors[name]]
    return len(qualified) >= rule["min"]


def pair(rule, situation, schedule):
    """The doctor never works with the others, or works only with one of them."""
    if rule["who"] not in schedule[-1]:
        return True
    together = any(name in schedule[-1] for name in rule["with"])
    return together if rule["relation"] == "only" else not together


def sequence(rule, situation, schedule):
    """After the given shift the doctor must not work the forbidden shift the next day."""
    slot = situation["slots"][len(schedule) - 1]
    if slot["shift"] != rule["forbidden"] or slot["day"] == 0:
        return True
    yesterday = schedule[(slot["day"] - 1) * 2 + SHIFTS.index(rule["after"])]
    return not any(name in yesterday for name in affected(rule, schedule[-1]))


def days_in_row(rule, situation, schedule):
    """The doctor must not work more than max days in a row."""
    today = situation["slots"][len(schedule) - 1]["day"]
    for doctor in affected(rule, schedule[-1]):
        day = today
        while day >= 0 and any(doctor in slot for slot in schedule[day * 2:day * 2 + 2]):
            day -= 1
        if today - day > rule["max"]:
            return False
    return True


RULE_FUNCTIONS = {
    "ban": ban,
    "count": count,
    "qualification": qualification,
    "pair": pair,
    "sequence": sequence,
    "days_in_row": days_in_row,
}


def affected(rule, names):
    """
    Selects the doctors the rule applies to.
    :param rule: rule with the key "who"
    :param names: doctor names to choose from
    :return: list of names
    """
    return [name for name in names if rule["who"] in ("everyone", name)]


def in_same_period(slot, other, period):
    """Returns True if both slots are in the same day, week or in the whole schedule."""
    return period == "total" or slot[period] == other[period]


def applies_to(rule, slot):
    """Returns True if the rule applies to the date, weekday and shift of the slot."""
    day = slot["date"]
    return (slot["weekday"] in rule.get("weekdays", [slot["weekday"]])
            and slot["shift"] == rule.get("shift", slot["shift"])
            and rule.get("from", day) <= day <= rule.get("to", day)
            and day not in rule.get("except", []))


def is_valid(situation, schedule):
    """
    Checks that the last slot does not break any rule.
    :param situation: validated situation
    :param schedule: schedule with at least one slot filled
    :return: True if all rules are met
    """
    return first_broken(situation, schedule) is None


def first_broken(situation, schedule):
    """Returns the first rule broken by the last slot, or None."""
    slot = situation["slots"][len(schedule) - 1]
    for rule in situation["rules"]:
        if applies_to(rule, slot) and not RULE_FUNCTIONS[rule["type"]](rule, situation, schedule):
            return rule
    return None


def broken_rule(situation, schedule):
    """Checks the schedule from the beginning, returns the first broken rule or None."""
    for i in range(1, len(schedule) + 1):
        rule = first_broken(situation, schedule[:i])
        if rule:
            return rule
    return None


def against_wishes(situation, schedule):
    """
    Counts how many times a doctor works at a time they did not wish for.
    Wishes never exclude a schedule, they only decide which one is shown first.
    :param situation: validated situation
    :param schedule: complete schedule
    :return: number of slots against the wishes, 0 is the best
    """
    return sum(wish["who"] in doctors and not applies_to(wish, slot)
               for wish in situation.get("wishes", [])
               for slot, doctors in zip(situation["slots"], schedule))


def is_whole_schedule_valid(situation, schedule):
    """Returns True if no slot of the schedule breaks a rule."""
    return broken_rule(situation, schedule) is None
