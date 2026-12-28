"""Temporary command line launcher: py src/main.py situations/vo1.json --limit 10"""
import argparse
import os

from config import load
from coordinator import Coordinator

SHOWN = 10      # schedules printed at most


def main():
    """Runs the search with the settings from the arguments and prints the result."""
    parser = argparse.ArgumentParser(description="Searches for valid shift schedules.")
    parser.add_argument("situation", help="JSON file with the situation")
    parser.add_argument("--processes", type=int, default=max(1, os.cpu_count() - 1))
    parser.add_argument("--limit", type=int, help="stop after this number of schedules")
    parser.add_argument("--timeout", type=float, help="stop after this number of seconds")
    arguments = parser.parse_args()
    try:
        coordinator = Coordinator(load(arguments.situation), arguments.processes,
                                  arguments.limit, arguments.timeout)
    except (OSError, ValueError) as error:
        print("The search cannot start:", error)
        return
    try:
        coordinator.run()
    except KeyboardInterrupt:
        print("Stopped by the user.")
        return
    print_result(coordinator)


def print_result(coordinator):
    """Prints the first schedules and a summary of the run."""
    slots = coordinator.situation["slots"]
    for number, schedule in enumerate(coordinator.schedules[:SHOWN], start=1):
        print(f"\nSchedule {number}")
        for slot, doctors in zip(slots, schedule):
            print(f"  {slot['date']} {slot['weekday']} {slot['shift']}: {', '.join(doctors)}")
    if coordinator.impossible_day:
        print(f"{coordinator.impossible_day} cannot be filled without breaking a rule.")
    if coordinator.error:
        print(coordinator.error)
    print(f"\nState: {coordinator.state}")
    print(f"Schedules found: {coordinator.found}")
    print(f"Tasks done: {coordinator.tasks_done}/{coordinator.tasks_total}")
    print(f"Processes: {coordinator.processes}, time: {coordinator.elapsed:.1f} s")


# Without this condition every new process would start the whole program again on Windows.
if __name__ == "__main__":
    main()
