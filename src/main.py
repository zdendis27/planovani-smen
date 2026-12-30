"""Temporary command line control: py src/main.py situations/vo1.json --limit 10"""
import argparse
import os
from pathlib import Path

from application import Application
from config import load

LOG_FOLDER = Path(__file__).resolve().parent.parent / "data" / "logs"
SHOWN = 10      # schedules or runs printed at most
HELP = "Commands: start, status, pause, resume, restart, show, log, quit"


def main():
    """Reads commands from the user until quit."""
    parser = argparse.ArgumentParser(description="Searches for valid shift schedules.")
    parser.add_argument("situation", help="JSON file with the situation")
    parser.add_argument("--processes", type=int, default=max(1, os.cpu_count() - 1))
    parser.add_argument("--limit", type=int, help="stop after this number of schedules")
    parser.add_argument("--timeout", type=float, help="stop after this number of seconds")
    settings = parser.parse_args()
    app = Application(LOG_FOLDER)
    print(HELP)
    try:
        while True:
            command = input("> ").strip().lower()
            if command == "quit":
                break
            try:
                execute(command, app, settings)
            except (OSError, ValueError) as error:
                print("Error:", error)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        app.quit()
    print("Everything has been stopped.")


def execute(command, app, settings):
    """
    Executes one command.
    :param command: text from the user
    :param app: controlled application
    :param settings: arguments of the program
    """
    if command in ("start", "restart"):
        # The file is loaded again, so a restart uses the current rules.
        action = app.start if command == "start" else app.restart
        action(load(settings.situation), settings.processes, settings.limit, settings.timeout)
    elif command == "pause":
        app.pause()
    elif command == "resume":
        app.resume()
    elif command == "show":
        print_schedules(app.coordinator)
    elif command == "log":
        for run in app.history()[:SHOWN]:
            print(f"{run['file']}  {run['title']}  {run['state']}, found {run['found']}")
            if run["state"] == "not ended properly":
                print(f"  last record: {run['last_record']}")
                for process, task in run["unfinished"].items():
                    print(f"  process {process} was searching task {task}")
        return
    elif command != "status":
        print(HELP)
        return
    print_status(app.status())


def print_status(status):
    """Prints the state of the run and the activity of all processes."""
    print("State:", status["state"])
    if status["state"] == "ready":
        return
    print(f"Found: {status['found']}, time: {status['elapsed']:.1f} s, "
          f"tasks: {status['tasks_done']}/{status['tasks_total']}")
    if status["impossible_day"]:
        print(f"{status['impossible_day']} cannot be filled without breaking a rule.")
    if status["error"]:
        print(status["error"])
    for process, activity in status["activity"].items():
        print(f"  Process {process}: {activity}")


def print_schedules(coordinator):
    """Prints the first schedules found."""
    if coordinator is None:
        return
    slots = coordinator.situation["slots"]
    for number, schedule in enumerate(coordinator.schedules[:SHOWN], start=1):
        print(f"\nSchedule {number}")
        for slot, doctors in zip(slots, schedule):
            print(f"  {slot['date']} {slot['weekday']} {slot['shift']}: {', '.join(doctors)}")
    print()


# Without this condition every new process would start the whole program again on Windows.
if __name__ == "__main__":
    main()
