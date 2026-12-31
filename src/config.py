"""Loads a situation from JSON, validates it and prepares the list of slots."""
import json
from datetime import date, timedelta

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SHIFTS = ["day", "night"]
PERIODS = ["day", "week", "total"]
MAX_DAYS = 100

# Required and optional fields of every rule type.
TIME_FIELDS = {"weekdays", "from", "to", "except", "shift"}
RULE_FIELDS = {
    "ban": ({"who"}, TIME_FIELDS),
    "count": ({"who", "period"}, {"min", "max", "shift"}),
    "qualification": ({"qualification", "min"}, TIME_FIELDS),
    "pair": ({"who", "with", "relation"}, TIME_FIELDS),
    "sequence": ({"who", "after", "forbidden"}, set()),
    "days_in_row": ({"who", "max"}, set()),
}


def load(path):
    """
    Loads a situation from a JSON file.
    :param path: path to the JSON file
    :return: validated situation ready for the search
    """
    with open(path, encoding="utf-8") as file:
        return prepare(json.load(file))


def prepare(situation):
    """
    Validates the situation and adds the list of slots to it.
    :param situation: dictionary with the same structure as the JSON file
    :return: the same dictionary with the new key "slots"
    """
    for key in ("doctors", "start", "day_count", "staffing", "rules"):
        check(key in situation, f"The situation is missing '{key}'.")
    check(len(situation["doctors"]) > 0, "Enter at least one doctor.")
    check("everyone" not in situation["doctors"], "A doctor cannot be named 'everyone'.")
    check_number(situation["day_count"], 1, "Number of days")
    check(situation["day_count"] <= MAX_DAYS, f"Number of days can be at most {MAX_DAYS}.")
    check_date(situation["start"])
    for day_type in ("weekday", "weekend"):
        for shift in SHIFTS:
            check_number(situation["staffing"][day_type][shift], 0, "Number of doctors in a slot")
    for rule in situation["rules"]:
        check_rule(rule, situation["doctors"])
    for wish in situation.get("wishes", []):
        # A wish has the same fields as a ban, it says when the doctor wants to work.
        check_rule({**wish, "type": "ban"}, situation["doctors"])
    situation["slots"] = create_slots(situation)
    return situation


def create_slots(situation):
    """
    Creates all slots in order: day 1 day shift, day 1 night shift, day 2 day shift...
    :param situation: validated situation
    :return: list of slots, one slot is one shift on one date
    """
    start = date.fromisoformat(situation["start"])
    slots = []
    for day in range(situation["day_count"]):
        current = start + timedelta(days=day)
        day_type = "weekend" if current.weekday() >= 5 else "weekday"
        for shift in SHIFTS:
            slots.append({
                "day": day,
                "week": day // 7,
                "date": current.isoformat(),
                "weekday": WEEKDAYS[current.weekday()],
                "shift": shift,
                "needed": situation["staffing"][day_type][shift],
            })
    return slots


def check_rule(rule, doctors):
    """
    Raises ValueError if the rule is not valid.
    :param rule: one rule from the situation
    :param doctors: dictionary of doctor names and their qualifications
    """
    rule_type = rule.get("type")
    check(rule_type in RULE_FIELDS, f"Unknown rule type '{rule_type}'.")
    required, optional = RULE_FIELDS[rule_type]
    fields = set(rule) - {"type"}
    check(required <= fields, f"Rule '{rule_type}' is missing: {sorted(required - fields)}")
    unknown = fields - required - optional
    check(not unknown, f"Rule '{rule_type}' has unknown fields: {sorted(unknown)}")

    if "who" in rule:
        for_everyone = (rule_type in ("count", "sequence", "days_in_row")
                        and rule["who"] == "everyone")
        check(for_everyone or rule["who"] in doctors, f"Unknown doctor '{rule['who']}'.")
    for name in rule.get("with", []):
        check(name in doctors, f"Unknown doctor '{name}'.")
    for weekday in rule.get("weekdays", []):
        check(weekday in WEEKDAYS, f"Unknown weekday '{weekday}'.")
    for key in ("shift", "after", "forbidden"):
        check(rule.get(key, "day") in SHIFTS, f"Unknown shift '{rule.get(key)}'.")
    for text in [rule.get("from"), rule.get("to")] + rule.get("except", []):
        if text is not None:
            check_date(text)
    for key in ("min", "max"):
        if key in rule:
            check_number(rule[key], 0, f"Field '{key}'")

    if rule_type == "count":
        check("min" in rule or "max" in rule, "Rule 'count' needs min or max.")
        check(rule.get("min", 0) <= rule.get("max", float("inf")), "Min is greater than max.")
        check(rule["period"] in PERIODS, f"Unknown period '{rule['period']}'.")
    if rule_type == "qualification":
        somebody_has_it = any(rule["qualification"] in q for q in doctors.values())
        check(somebody_has_it, f"No doctor has the qualification '{rule['qualification']}'.")
    if rule_type == "pair":
        check(rule["relation"] in ("never", "only"), "Relation must be 'never' or 'only'.")


def check(condition, message):
    """Raises ValueError with the message if the condition is not met."""
    if not condition:
        raise ValueError(message)


def check_number(value, minimum, name):
    """Checks that the value is a whole number and is not lower than the minimum."""
    check(type(value) is int and value >= minimum,
          f"{name} must be a whole number, at least {minimum}.")


def check_date(text):
    """Checks that the text is an existing date in the format YYYY-MM-DD."""
    try:
        date.fromisoformat(text)
    except (TypeError, ValueError):
        raise ValueError(f"Date '{text}' must have the format YYYY-MM-DD.") from None
