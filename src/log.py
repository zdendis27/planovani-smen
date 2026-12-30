"""Log of the runs. Every run has its own file and every line is one event in JSON."""
import json
import os
import threading
from datetime import datetime


class RunLog:
    """Log file of one run."""

    def __init__(self, folder):
        """
        Creates a new file named after the current time.
        :param folder: folder for the log files, it is created if it does not exist
        """
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f.jsonl")
        self.lock = threading.Lock()    # events come from more than one thread
        self.file = open(self.path, "w", encoding="utf-8")

    def write(self, event, **data):
        """
        Writes one event to the disk immediately, so it survives even a power failure.
        :param event: name of the event
        :param data: other information about the event
        """
        record = {"time": datetime.now().isoformat(timespec="milliseconds"),
                  "event": event, **data}
        with self.lock:
            self.file.write(json.dumps(record, ensure_ascii=False) + "\n")
            self.file.flush()               # from Python to the operating system
            os.fsync(self.file.fileno())    # from the operating system to the disk

    def close(self):
        self.file.close()


def read(path):
    """Returns all events of the file. The last line can be incomplete after a crash."""
    events = []
    with open(path, encoding="utf-8", errors="replace") as file:
        for line in file:
            try:
                events.append(json.loads(line))
            except ValueError:
                break
    return events


def summarize(path):
    """
    Finds out how the run ended and what the processes were doing at the end.
    :param path: path to the log file
    :return: dictionary, "unfinished" contains the last task of the interrupted processes
    """
    run = {"file": path.name, "title": "", "state": "not ended properly",
           "found": 0, "last_record": None, "unfinished": {}}
    for event in read(path):
        run["last_record"] = event["time"]
        run["found"] = event.get("found", run["found"])
        if event["event"] == "run started":
            run["title"] = event["title"]
        elif event["event"] == "task started":
            run["unfinished"][event["process"]] = event["task"]
        elif event["event"] == "task done":
            run["unfinished"].pop(event["process"], None)
        elif event["event"] == "run ended":
            run["state"] = event["state"]
    return run
