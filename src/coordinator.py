"""Splits the search between worker processes and collects their results."""
import multiprocessing
import queue
import time
from collections import deque

from worker import MAX_SAVED, extensions, find_impossible_day, run_worker

TASKS_PER_PROCESS = 8   # more tasks than processes, so that nobody waits for the slowest one
QUEUE_SIZE = 100        # messages waiting for the coordinator, it saves memory
STOP_TIME = 2           # seconds the workers have to end on their own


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
    """One run of the search. A new run needs a new coordinator."""

    def __init__(self, situation, processes, limit=None, timeout=None):
        """
        :param situation: validated situation
        :param processes: number of worker processes
        :param limit: stop after this number of schedules, None means find all
        :param timeout: stop after this number of seconds, None means no time limit
        """
        for name, value in (("processes", processes), ("limit", limit), ("timeout", timeout)):
            if value is not None and value <= 0:
                raise ValueError(f"Setting '{name}' must be greater than 0.")
        self.situation = situation
        self.processes = processes
        self.limit = limit
        self.timeout = timeout
        self.state = "ready"
        self.found = 0              # all schedules found
        self.schedules = []         # the first MAX_SAVED of them
        self.tasks_total = 0
        self.tasks_done = 0
        self.impossible_day = None
        self.error = None
        self.elapsed = 0
        self.workers = []

    def run(self):
        """Runs the whole search and waits for the result."""
        start = time.monotonic()
        self.state = "running"
        self.impossible_day = find_impossible_day(self.situation)
        tasks = []
        if self.impossible_day is None:
            tasks = split(self.situation, self.processes * TASKS_PER_PROCESS)
        self.tasks_total = len(tasks)
        if tasks:
            self.start_workers(tasks)
            try:
                self.state = self.collect(start)
            finally:
                self.stop_workers()
        else:
            self.state = "complete"
        self.elapsed = time.monotonic() - start

    def start_workers(self, tasks):
        """Fills the task queue and starts the processes."""
        # "spawn" is the only method on Windows, so it is used everywhere.
        context = multiprocessing.get_context("spawn")
        self.stop = context.Event()
        self.messages = context.Queue(QUEUE_SIZE)
        # No size limit here. If both queues were full, everybody would wait forever.
        self.tasks = context.Queue()
        for task in tasks + [None] * self.processes:
            self.tasks.put(task)
        for number in range(1, self.processes + 1):
            worker = context.Process(
                target=run_worker, daemon=True,
                args=(number, self.situation, self.tasks, self.messages, self.stop))
            worker.start()
            self.workers.append(worker)

    def collect(self, start):
        """
        Reads messages until the search ends.
        :param start: time when the run started
        :return: final state of the run
        """
        working = set(range(1, self.processes + 1))
        while working:
            if self.timeout is not None and time.monotonic() - start >= self.timeout:
                return "timeout"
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
            if kind == "found":
                self.add(*data)
                if self.found == self.limit:
                    return "limit reached"
            elif kind == "done":
                self.tasks_done += 1
            elif kind == "end":
                working.remove(number)
            elif kind == "error":
                self.error = data
                return "error"
        return "complete"

    def add(self, count, schedules):
        """Adds one batch, but never goes over the limit."""
        if self.limit is not None:
            count = min(count, self.limit - self.found)
        self.found += count
        free = MAX_SAVED - len(self.schedules)
        self.schedules.extend(schedules[:min(count, free)])

    def stop_workers(self):
        """Stops all processes, those that do not react in time are terminated."""
        self.stop.set()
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
        # The remaining tasks are not needed, do not wait until somebody reads them.
        self.tasks.cancel_join_thread()
        self.tasks.close()
        self.messages.close()
