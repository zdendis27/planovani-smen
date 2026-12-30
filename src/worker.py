"""Worker process: search for valid schedules using backtracking."""
import multiprocessing
import os
import signal
import threading
import time
import traceback
from itertools import combinations

from rules import is_valid

BATCH_SIZE = 500        # schedules sent in one message at most
CHECK_INTERVAL = 0.1    # seconds between two checks of the events
MAX_SAVED = 10000       # schedules kept in memory, the others are only counted


class Stopped(Exception):
    """Raised inside the search when the coordinator wants to stop it."""


def extensions(situation, schedule):
    """
    Fills the next slot in all allowed ways.
    :param situation: validated situation
    :param schedule: already filled beginning of the schedule
    :return: generator of schedules longer by one slot
    """
    needed = situation["slots"][len(schedule)]["needed"]
    for doctors in combinations(situation["doctors"], needed):
        extended = schedule + [doctors]
        if is_valid(situation, extended):
            yield extended


def search(situation, schedule=(), checkpoint=lambda: None):
    """
    Generates all valid schedules that begin with the given slots.
    :param situation: validated situation
    :param schedule: already filled beginning of the schedule
    :param checkpoint: function called in every step, it can stop the search by an exception
    :return: generator of complete schedules
    """
    checkpoint()
    schedule = list(schedule)
    if len(schedule) == len(situation["slots"]):
        yield schedule
        return
    for extended in extensions(situation, schedule):
        yield from search(situation, extended, checkpoint)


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


def process_main(*arguments):
    """Main function of a worker process, it has the same parameters as run_worker."""
    # Ctrl+C is handled by the main process, which then stops the workers.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    threading.Thread(target=exit_with_parent, daemon=True).start()
    run_worker(*arguments)


def exit_with_parent():
    """Ends this process if the main process was killed and could not stop it."""
    multiprocessing.parent_process().join()
    os._exit(1)


def run_worker(number, situation, tasks, messages, stop, paused):
    """
    Searches the tasks and reports how it ended.
    :param number: number of the worker, it is part of every message
    :param situation: validated situation
    :param tasks: queue of (task number, schedule beginning), None means no more work
    :param messages: queue for messages (number, kind, data) to the coordinator
    :param stop: event, it is set when the search has to stop
    :param paused: event, it is set while the search is paused
    """
    try:
        Worker(number, situation, tasks, messages, stop, paused).run()
    except Stopped:
        pass
    except Exception:
        messages.put((number, "error", traceback.format_exc()))
        return
    messages.put((number, "end", None))


class Worker:
    """Takes tasks from the queue and sends the schedules found in batches."""

    def __init__(self, number, situation, tasks, messages, stop, paused):
        self.number = number
        self.situation = situation
        self.tasks = tasks
        self.messages = messages
        self.stop = stop
        self.paused = paused
        self.batch = []
        self.count = 0          # schedules found since the last message
        self.saved = 0          # schedules sent so far, the others are only counted
        self.next_check = 0

    def run(self):
        """Searches all tasks until None comes from the queue."""
        for task, beginning in iter(self.tasks.get, None):
            self.messages.put((self.number, "start", task))
            for schedule in search(self.situation, beginning, self.checkpoint):
                self.count += 1
                if self.saved < MAX_SAVED:
                    self.saved += 1
                    self.batch.append(schedule)
                if self.count == BATCH_SIZE:
                    self.send_batch()
            self.send_batch()
            self.messages.put((self.number, "done", task))

    def checkpoint(self):
        """Every CHECK_INTERVAL sends the batch, waits during a pause and checks the end."""
        if time.monotonic() < self.next_check:
            return
        self.send_batch()
        while self.paused.is_set() and not self.stop.is_set():
            time.sleep(CHECK_INTERVAL)
        if self.stop.is_set():
            raise Stopped
        self.next_check = time.monotonic() + CHECK_INTERVAL

    def send_batch(self):
        """Sends the schedules found since the last message."""
        if self.count > 0:
            self.messages.put((self.number, "found", (self.count, self.batch)))
            self.count = 0
            self.batch = []
