"""Temporary command line launcher: py src/main.py situations/vo1.json 10"""
import sys
from itertools import islice

from config import load
from worker import find_impossible_day, search


def main():
    """Loads the situation from the arguments and prints the schedules found."""
    if len(sys.argv) != 3 or not sys.argv[2].isdigit():
        print("Usage: py src/main.py <situation file> <maximum number of schedules>")
        return
    try:
        situation = load(sys.argv[1])
    except (OSError, ValueError) as error:
        print("The situation cannot be loaded:", error)
        return
    impossible_day = find_impossible_day(situation)
    if impossible_day:
        print(f"No schedule exists: {impossible_day} cannot be filled without breaking a rule.")
        return
    found = 0
    for schedule in islice(search(situation), int(sys.argv[2])):
        found += 1
        print(f"\nSchedule {found}")
        for slot, doctors in zip(situation["slots"], schedule):
            print(f"  {slot['date']} {slot['weekday']} {slot['shift']}: {', '.join(doctors)}")
    print(f"\nSchedules printed: {found}")


if __name__ == "__main__":
    main()
