import multiprocessing
import queue
import signal
import threading
import time
import unittest

from helpers import SITUATIONS, make_situation
from config import load
from coordinator import Coordinator, split
from worker import run_worker, search

ONE_PER_DAY = {"type": "count", "who": "everyone", "max": 1, "period": "day"}


def as_set(schedules):
    return {tuple(schedule) for schedule in schedules}


def four_days_of_vt2():
    """Has 7612 schedules."""
    s = load(SITUATIONS / "vt2.json")
    return make_situation(s["rules"], s["doctors"], day_count=4)


def endless():
    """Has no schedule, but the search needs a very long time to find it out."""
    doctors = {name: [] for name in ("Adam", "Barbora", "Cyril", "David", "Eva")}
    rules = [ONE_PER_DAY] + [{"type": "count", "who": name, "min": 6, "period": "total"}
                             for name in doctors]
    return make_situation(rules, doctors, day_count=14)


class TestSplit(unittest.TestCase):
    def test_tasks_cover_everything_exactly_once(self):
        s = four_days_of_vt2()
        tasks = split(s, 32)
        self.assertGreaterEqual(len(tasks), 32)
        found = [schedule for task in tasks for schedule in search(s, task)]
        self.assertEqual(len(found), 7612)
        self.assertEqual(as_set(found), as_set(search(s)))

    def test_small_situation_has_fewer_tasks(self):
        self.assertEqual(len(split(load(SITUATIONS / "vo1.json"), 32)), 4)


class TestCoordinator(unittest.TestCase):
    def tearDown(self):
        self.assertEqual(multiprocessing.active_children(), [])

    def test_same_result_with_any_number_of_processes(self):
        s = four_days_of_vt2()
        expected = as_set(search(s))
        for processes in (1, 2, 4):
            with self.subTest(processes=processes):
                c = Coordinator(s, processes)
                c.run()
                self.assertEqual((c.state, c.found), ("complete", 7612))
                self.assertEqual(len(c.schedules), 7612)
                self.assertEqual(as_set(c.schedules), expected)

    def test_vo1(self):
        c = Coordinator(load(SITUATIONS / "vo1.json"), 2)
        c.run()
        self.assertEqual((c.state, c.found), ("complete", 4))

    def test_r5x_says_which_day_is_impossible(self):
        c = Coordinator(load(SITUATIONS / "r5x.json"), 2)
        c.run()
        self.assertEqual((c.state, c.found, c.impossible_day), ("complete", 0, "2027-01-08"))

    def test_limit_returns_exactly_n_different_schedules(self):
        for limit in (1, 10, 1000):
            with self.subTest(limit=limit):
                c = Coordinator(four_days_of_vt2(), 3, limit=limit)
                c.run()
                self.assertEqual((c.state, c.found), ("limit reached", limit))
                self.assertEqual(len(as_set(c.schedules)), limit)

    def test_limit_higher_than_number_of_schedules(self):
        c = Coordinator(load(SITUATIONS / "vo1.json"), 2, limit=100)
        c.run()
        self.assertEqual((c.state, c.found), ("complete", 4))

    def test_timeout_works_even_if_nothing_is_found(self):
        c = Coordinator(endless(), 2, timeout=1)
        start = time.monotonic()
        c.run()
        self.assertEqual((c.state, c.found), ("timeout", 0))
        self.assertLess(time.monotonic() - start, 3)

    def test_killed_process_is_reported_as_error(self):
        c = Coordinator(endless(), 2, timeout=20)
        thread = threading.Thread(target=c.run)
        thread.start()
        while len(c.workers) < 2 or not c.workers[1].is_alive():
            time.sleep(0.05)
        c.workers[1].kill()
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(c.state, "error")

    def test_invalid_settings(self):
        for settings in ({"processes": 0}, {"processes": 1, "limit": 0},
                         {"processes": 1, "timeout": 0}):
            with self.subTest(settings), self.assertRaises(ValueError):
                Coordinator(load(SITUATIONS / "vo1.json"), **settings)


class TestRunWorker(unittest.TestCase):
    def test_exception_is_sent_to_the_coordinator(self):
        # run_worker turns Ctrl+C off, the tests need it back
        self.addCleanup(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))
        tasks, messages = queue.Queue(), queue.Queue()
        tasks.put([])
        run_worker(1, {"broken": True}, tasks, messages, threading.Event())
        kinds = [messages.get()[1] for _ in range(messages.qsize())]
        self.assertEqual(kinds, ["start", "error"])


if __name__ == "__main__":
    unittest.main()
