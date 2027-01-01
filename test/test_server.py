import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from helpers import SITUATIONS
from application import Application
from server import WebServer


class TestServer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.app = Application(self.folder / "logs")
        self.server = WebServer(0, self.app, self.folder)     # 0 = any free port
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.app.quit)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)
        self.vo1 = json.loads((SITUATIONS / "vo1.json").read_text(encoding="utf-8"))

    def request(self, path, data=None, content_type="application/json"):
        """Returns the status code and the decoded answer."""
        body = None if data is None else json.dumps(data).encode()
        url = f"http://127.0.0.1:{self.server.server_port}{path}"
        try:
            with urlopen(Request(url, body, {"Content-Type": content_type}), timeout=10) as answer:
                return answer.status, json.loads(answer.read())
        except HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_page_files(self):
        for path, text in (("/", b"<html"), ("/app.js", b"fetch("), ("/style.css", b"table")):
            with urlopen(f"http://127.0.0.1:{self.server.server_port}{path}", timeout=10) as answer:
                self.assertIn(text, answer.read())
        self.assertEqual(self.request("/../main.py")[0], 404)

    def test_whole_run(self):
        self.assertEqual(self.request("/status")[1]["state"], "ready")
        self.assertEqual(self.request("/schedule?index=0")[1], {"count": 0})
        code, _ = self.request("/start", {"situation": self.vo1, "processes": 2,
                                          "limit": None, "timeout": None})
        self.assertEqual(code, 200)
        deadline = time.monotonic() + 15
        while self.request("/status")[1]["state"] == "running" and time.monotonic() < deadline:
            time.sleep(0.05)
        status = self.request("/status")[1]
        self.assertEqual((status["state"], status["found"]), ("complete", 4))
        schedule = self.request("/schedule?index=3")[1]
        self.assertEqual((schedule["count"], len(schedule["slots"])), (4, 4))
        self.assertEqual(len(schedule["slots"][0]["doctors"]), 1)
        self.assertEqual(self.request("/history")[1][0]["state"], "complete")
        shown = [slot["doctors"] for slot in schedule["slots"]]
        code, result = self.request("/replacement", {"schedule": shown, "slot": None,
                                                     "doctor": None})
        self.assertEqual((code, result["candidates"]), (200, []))   # VO1 has only two doctors
        self.assertEqual(len(result["blocked"]), 1)

    def test_replacement_without_a_run_is_refused(self):
        data = {"schedule": [["Adam"]], "slot": 0, "doctor": "Adam"}
        self.assertEqual(self.request("/replacement", data)[0], 400)

    def test_wrong_input_is_refused(self):
        wrong = [
            {"situation": self.vo1, "processes": 0, "limit": None, "timeout": None},
            {"situation": self.vo1, "processes": 1000, "limit": None, "timeout": None},
            {"situation": self.vo1, "processes": "2", "limit": None, "timeout": None},
            {"situation": {**self.vo1, "doctors": {}}, "processes": 1, "limit": None, "timeout": None},
            {"situation": {**self.vo1, "staffing": {}}, "processes": 1, "limit": None, "timeout": None},
            {"situation": [], "processes": 1, "limit": None, "timeout": None},
            {},
        ]
        for data in wrong:
            with self.subTest(data):
                code, answer = self.request("/start", data)
                self.assertEqual(code, 400)
                self.assertTrue(answer["error"])
        self.assertEqual(self.request("/status")[1]["state"], "ready")

    def test_save_and_load(self):
        self.assertEqual(self.request("/save", {"name": "my_test", "situation": self.vo1})[0], 200)
        self.assertEqual(self.request("/situations")[1], ["my_test"])
        self.assertEqual(self.request("/situation?name=my_test")[1], self.vo1)

    def test_failed_save_keeps_the_old_file(self):
        def full_disk(path, text, **options):
            path.open("w").close()
            raise OSError("No space left on device")

        self.request("/save", {"name": "my_test", "situation": self.vo1})
        with patch.object(Path, "write_text", full_disk):
            code, answer = self.request("/save", {"name": "my_test", "situation": self.vo1})
        self.assertEqual(code, 400)
        self.assertIn("No space left", answer["error"])
        self.assertEqual(self.request("/situation?name=my_test")[1], self.vo1)
        self.assertEqual(list(self.folder.glob("*.tmp")), [])

    def test_file_name_cannot_leave_the_folder(self):
        for name in ("../secret", "a/b", "", "C:\\x"):
            with self.subTest(name):
                self.assertEqual(self.request("/save", {"name": name, "situation": self.vo1})[0], 400)
        self.assertEqual(self.request("/situation?name=../vo1")[0], 400)
        self.assertEqual(self.request("/situation?name=missing")[0], 400)

    def test_other_websites_cannot_send_commands(self):
        self.assertEqual(self.request("/quit", {}, content_type="text/plain")[0], 400)
        self.assertTrue(self.thread.is_alive())

    def test_second_instance_cannot_use_the_same_port(self):
        with self.assertRaises(OSError):
            WebServer(self.server.server_port, self.app, self.folder)

    def test_quit_ends_the_server(self):
        self.assertEqual(self.request("/quit", {})[0], 200)
        self.thread.join(5)
        self.assertFalse(self.thread.is_alive())


if __name__ == "__main__":
    unittest.main()
