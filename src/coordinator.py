"""Splits the search between worker processes and collects their results."""
import multiprocessing
import queue
import threading
import time
import traceback
from collections import deque

from config import check, check_number
from worker import MAX_SAVED, extensions, find_impossible_day, process_main

TASKS_PER_PROCESS = 8   # more tasks than processes, so that nobody waits for the slowest one
QUEUE_SIZE = 100        # messages waiting for the coordinator, it saves memory
STOP_TIME = 2           # seconds the workers have to end on their own
MAX_PROCESSES = 32      # more of them would only overload the computer
PROGRESS_INTERVAL = 5   # seconds between two progress records in the log


def check_settings(processes, limit, timeout):
    """Raises ValueError if the settings of a run are not valid."""
    check_number(processes, 1, "Number of processes")
    check(processes <= MAX_PROCESSES, f"Number of processes can be at most {MAX_PROCESSES}.")
    if limit is not None:
        check_number(limit, 1, "Limit")
    if timeout is not None:
        check(type(timeout) in (int, float) and timeout > 0, "Timeout must be greater than 0.")


def split(situation, wanted):
    """
    Splits the search into tasks. A task is the beginning of a schedule.
    All tasks are different, so nothing is searched twice, and a beginning is
    always replaced by all its extensions, so nothing is left out.
    :param situation: validated situation
    :param wanted: minimum number of tasks, a small situation can have fewer
    :return: list of tasks
    """
    tasks = deque([[]])
    while tasks and len(tasks) < wanted and len(tasks[0]) < len(situation["slots"]):
        shortest = tasks.popleft()
        tasks.extend(extensions(situation, shortest))
    return list(tasks)


class Coordinator:
    """One run of the search. A new run needs a new coordinator.

    run() is executed by one thread, the other methods can be called from any thread.
    Everything both sides use is protected by the lock.
    """

    def __init__(self, situation, processes, limit=None, timeout=None):
        """
        :param situation: validated situation
        :param processes: number of worker processes
        :param limit: stop after this number of schedules, None means find all
        :param timeout: stop after this number of seconds, None means no time limit
        """
        check_settings(processes, limit, timeout)
        self.situation = situation
        self.processes = processes
        self.limit = limit
        self.timeout = timeout
        self.log = lambda event, **data: None   # the application replaces it by a real log
        self.lock = threading.Lock()
        self.state = "running"
        self.found = 0              # all schedules found
        self.schedules = []         # the first MAX_SAVED of them
        self.tasks_total = 0
        self.tasks_done = 0
        self.activity = {}          # what every process is doing
        self.impossible_day = None
        self.error = None
        self.workers = []
        self.started = time.monotonic()
        self.stopped_at = None      # time when the clock was stopped by a pause or the end
        self.stop_requested = False
        # "spawn" is the only method on Windows, so it is used everywhere.
        self.context = multiprocessing.get_context("spawn")
        self.stop_event = self.context.Event()
        self.pause_event = self.context.Event()

    def pause(self):
        """Pauses the workers and the clock."""
        with self.lock:
            if self.state == "running":
                self.state = "paused"
                self.stopped_at = time.monotonic()
                self.pause_event.set()
                self.log("paused", found=self.found)

    def resume(self):
        """Continues after a pause."""
        with self.lock:
            if self.state == "paused":
                self.state = "running"
                # The start is moved by the length of the pause, so the pause is not counted.
                self.started += time.monotonic() - self.stopped_at
                self.stopped_at = None
                self.pause_event.clear()
                self.log("resumed")

    def stop(self):
        """Asks the run to end, it also works during a pause."""
        self.stop_requested = True

    def elapsed(self):
        """Returns the number of seconds without pauses."""
        return (self.stopped_at or time.monotonic()) - self.started

    def status(self):
        """Returns a copy of the current state for the user interface."""
        with self.lock:
            return {
                "state": self.state,
                "found": self.found,
                "saved": len(self.schedules),
                "elapsed": self.elapsed(),
                "tasks_done": self.tasks_done,
                "tasks_total": self.tasks_total,
                "activity": dict(self.activity),
                "impossible_day": self.impossible_day,
                "error": self.error,
            }

    def run(self):
        """Runs the whole search and waits for the result."""
        try:
            state = self.compute()
        except Exception:
            self.error = traceback.format_exc()
            state = "error"
        with self.lock:
            self.state = state
            self.stopped_at = self.stopped_at or time.monotonic()
            self.log("run ended", state=state, found=self.found, error=self.error)

    def compute(self):
        """
        Splits the work, starts the workers and collects their results.
        :return: final state of the run
        """
        situation = {key: value for key, value in self.situation.items() if key != "slots"}
        self.log("run started", title=self.situation.get("title", ""), situation=situation,
                 processes=self.processes, limit=self.limit, timeout=self.timeout)
        self.impossible_day = find_impossible_day(self.situation)
        if self.impossible_day:
            return "complete"
        tasks = split(self.situation, self.processes * TASKS_PER_PROCESS)
        if not tasks:
            return "complete"
        self.tasks_total = len(tasks)
        self.log("work split", tasks=dict(enumerate(tasks, start=1)))
        try:
            self.start_workers(tasks)
            return self.collect()
        finally:
            self.stop_workers()

    def start_workers(self, tasks):
        """Fills the task queue and starts the processes."""
        self.messages = self.context.Queue(QUEUE_SIZE)
        # No size limit here. If both queues were full, everybody would wait forever.
        self.tasks = self.context.Queue()
        for task in list(enumerate(tasks, start=1)) + [None] * self.processes:
            self.tasks.put(task)
        for number in range(1, self.processes + 1):
            worker = self.context.Process(
                target=process_main, daemon=True,
                args=(number, self.situation, self.tasks, self.messages,
                      self.stop_event, self.pause_event))
            worker.start()
            self.workers.append(worker)
            with self.lock:
                self.activity[number] = "starting"
            self.log("process started", process=number, pid=worker.pid)

    def collect(self):
        """
        Reads messages until the search ends.
        :return: final state of the run
        """
        working = set(range(1, self.processes + 1))
        next_progress = PROGRESS_INTERVAL
        while working:
            if self.stop_requested:
                return "stopped by user"
            with self.lock:
                elapsed = self.elapsed()
            if self.timeout is not None and elapsed >= self.timeout:
                return "timeout"
            if elapsed >= next_progress:
                next_progress = elapsed + PROGRESS_INTERVAL
                self.log("progress", found=self.found, tasks_done=self.tasks_done)
            # Must be found out before reading: a dead process sends nothing more,
            # so if the queue is empty after this, its "end" message is missing.
            dead = [n for n in working if not self.workers[n - 1].is_alive()]
            try:
                number, kind, data = self.messages.get(timeout=0.1)
            except queue.Empty:
                if dead:
                    self.error = f"Process {dead[0]} ended unexpectedly."
                    return "error"
                continue
            if kind == "error":
                self.error = data
                return "error"
            self.process_message(number, kind, data)
            if kind == "end":
                working.remove(number)
            if self.found == self.limit:
                return "limit reached"
        return "complete"

    def process_message(self, number, kind, data):
        """
        Updates the state according to a message from a worker.
        :param number: number of the worker
        :param kind: "start", "found", "done" or "end"
        :param data: task number, or (count, schedules) for "found"
        """
        with self.lock:
            if kind == "found":
                self.add(*data)
            elif kind == "start":
                self.activity[number] = f"searching task {data}"
                self.log("task started", process=number, task=data)
            elif kind == "done":
                self.tasks_done += 1
                self.log("task done", process=number, task=data, found=self.found)
            elif kind == "end":
                self.activity[number] = "finished"
                self.log("process ended", process=number)

    def add(self, count, schedules):
        """Adds one batch, but never goes over the limit."""
        if self.limit is not None:
            count = min(count, self.limit - self.found)
        self.found += count
        free = MAX_SAVED - len(self.schedules)
        self.schedules.extend(schedules[:min(count, free)])

    def stop_workers(self):
        """Stops all processes, those that do not react in time are terminated."""
        self.stop_event.set()
        deadline = time.monotonic() + STOP_TIME
        while any(w.is_alive() for w in self.workers) and time.monotonic() < deadline:
            # A worker cannot end while its messages do not fit into the queue.
            try:
                self.messages.get(timeout=0.05)
            except queue.Empty:
                pass
        for worker in self.workers:
            worker.terminate()
            worker.join()
        with self.lock:
            self.activity = {number: "finished" for number in self.activity}
        # The remaining tasks are not needed, do not wait until somebody reads them.
        self.tasks.cancel_join_thread()
        self.tasks.close()
        self.messages.close()
