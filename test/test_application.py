import multiprocessing
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from helpers import ROOT, SITUATIONS, endless
from application import Application
from config import load
from log import RunLog, summarize


class TestApplication(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = Application(Path(folder.name))
        self.addCleanup(self.app.quit)

    def wait_for_end(self):
        while self.app.status()["state"] in ("running", "paused"):
            time.sleep(0.02)

    def test_nothing_runs_before_start(self):
        self.assertEqual(self.app.status()["state"], "ready")
        self.assertEqual(multiprocessing.active_children(), [])
        for button in (self.app.pause, self.app.resume):
            button()
        self.assertEqual(self.app.history(), [])

    def test_start_and_log(self):
        self.app.start(load(SITUATIONS / "vo1.json"), 2)
        self.wait_for_end()
        self.assertEqual(self.app.status()["found"], 4)
        run = self.app.history()[0]
        self.assertEqual((run["state"], run["found"], run["unfinished"]), ("complete", 4, {}))

    def test_second_start_is_refused(self):
        self.app.start(endless(), 1)
        with self.assertRaises(ValueError):
            self.app.start(endless(), 1)
        self.assertEqual(self.app.history()[0]["state"], "running")

    def test_restart_from_pause(self):
        self.app.start(endless(), 2)
        self.app.pause()
        self.app.restart(load(SITUATIONS / "vo1.json"), 2)
        self.wait_for_end()
        self.assertEqual((self.app.status()["state"], self.app.status()["found"]),
                         ("complete", 4))
        self.assertEqual([run["state"] for run in self.app.history()],
                         ["complete", "stopped by user"])

    def test_wrong_restart_does_not_stop_the_current_run(self):
        self.app.start(endless(), 1)
        with self.assertRaises(ValueError):
            self.app.restart(endless(), 0)
        self.assertEqual(self.app.status()["state"], "running")

    def test_schedules_are_sorted_by_wishes(self):
        s = load(SITUATIONS / "vo1.json")
        s["wishes"] = [{"who": "Adam", "shift": "night"}]
        self.app.start(s, 2)
        self.wait_for_end()
        broken = [self.app.schedule(i)["against_wishes"] for i in range(4)]
        self.assertEqual(broken, [0, 1, 1, 2])

    def test_quit_from_pause_leaves_no_process(self):
        self.app.start(endless(), 3)
        self.app.pause()
        start = time.monotonic()
        self.app.quit()
        self.assertLess(time.monotonic() - start, 4)
        self.assertEqual(multiprocessing.active_children(), [])

    def test_full_disk_does_not_stop_the_search(self):
        with patch("log.os.fsync", side_effect=OSError("No space left on device")):
            self.app.start(load(SITUATIONS / "vo1.json"), 2)
            self.wait_for_end()
        status = self.app.status()
        self.assertEqual((status["state"], status["found"]), ("complete", 4))
        self.assertIn("No space left", status["log_error"])

    def test_search_works_even_if_the_log_cannot_be_created(self):
        file = self.app.log_folder / "file"
        file.write_text("This is not a folder.", encoding="utf-8")
        self.app.log_folder = file
        self.app.start(load(SITUATIONS / "vo1.json"), 2)
        self.wait_for_end()
        status = self.app.status()
        self.assertEqual((status["state"], status["found"]), ("complete", 4))
        self.assertTrue(status["log_error"])

    def test_no_log_error_in_a_normal_run(self):
        self.app.start(load(SITUATIONS / "vo1.json"), 1)
        self.wait_for_end()
        self.assertIsNone(self.app.status()["log_error"])


class TestCrash(unittest.TestCase):
    def test_log_and_processes_after_the_main_process_is_killed(self):
        program = """if __name__ == "__main__":
    import sys, time
    from pathlib import Path
    sys.path[:0] = [sys.argv[1], sys.argv[2]]
    from application import Application
    from helpers import endless
    Application(Path(sys.argv[3])).start(endless(), 2)
    time.sleep(60)
"""
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "program.py"
            script.write_text(program, encoding="utf-8")
            process = subprocess.Popen(
                [sys.executable, str(script), str(ROOT / "src"), str(ROOT / "test"), folder],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.addCleanup(process.kill)
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                logs = list(Path(folder).glob("*.jsonl"))
                if logs and len(summarize(logs[0])["unfinished"]) == 2:
                    break
                time.sleep(0.1)
            process.kill()
            # The workers hold the same output, so this ends only when they are gone too.
            process.communicate(timeout=10)
            run = summarize(logs[0])
        self.assertEqual(run["state"], "not ended properly")
        self.assertEqual(set(run["unfinished"]), {1, 2})


class TestLog(unittest.TestCase):
    def test_half_written_last_line_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            log = RunLog(Path(folder))
            log.write("run started", title="Test")
            log.write("task started", process=1, task=7)
            log.close()
            with open(log.path, "a", encoding="utf-8") as file:
                file.write('{"time": "2026-')
            run = summarize(log.path)
        self.assertEqual((run["title"], run["state"], run["unfinished"]),
                         ("Test", "not ended properly", {1: 7}))


if __name__ == "__main__":
    unittest.main()
