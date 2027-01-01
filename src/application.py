"""Controls the runs: start, pause, resume, restart, quit. It computes nothing itself."""
import threading

from config import check
from coordinator import Coordinator, check_settings
from log import RunLog, summarize
from replacement import find_replacement
from rules import against_wishes


class Application:
    """There is at most one run at a time, it is managed by a separate thread."""

    def __init__(self, log_folder):
        """
        :param log_folder: folder for the log files
        """
        self.log_folder = log_folder
        self.lock = threading.Lock()    # two commands must not start two runs at once
        self.coordinator = None
        self.thread = None
        self.log = None

    def start(self, situation, processes, limit=None, timeout=None):
        """Starts a new run, raises ValueError if another one is running."""
        with self.lock:
            if self.is_running():
                raise ValueError("The search is already running.")
            self.launch(situation, processes, limit, timeout)

    def restart(self, situation, processes, limit=None, timeout=None):
        """Stops the current run and starts again from the beginning."""
        # Wrong settings must not stop the current run.
        check_settings(processes, limit, timeout)
        with self.lock:
            self.stop_and_wait()
            self.launch(situation, processes, limit, timeout)

    def quit(self):
        """Stops the current run, no process is left after this."""
        with self.lock:
            self.stop_and_wait()

    def pause(self):
        if self.coordinator:
            self.coordinator.pause()

    def resume(self):
        if self.coordinator:
            self.coordinator.resume()

    def status(self):
        """Returns the current state of the run as a dictionary."""
        if self.coordinator is None:
            return {"state": "ready"}
        return {"run": self.log.path.stem, "log_error": self.log.error,
                **self.coordinator.status()}

    def schedule(self, index):
        """
        Prepares one of the saved schedules for the table on the page.
        :param index: order of the schedule, the ones that respect the wishes are first
        :return: dictionary with the number of saved schedules and the slots
        """
        if self.coordinator is None:
            return {"count": 0}
        situation = self.coordinator.situation
        with self.coordinator.lock:
            schedules = list(self.coordinator.schedules)
        if not 0 <= index < len(schedules):
            return {"count": len(schedules)}
        if situation.get("wishes"):
            schedules.sort(key=lambda schedule: against_wishes(situation, schedule))
        slots = [{**slot, "doctors": doctors}
                 for slot, doctors in zip(situation["slots"], schedules[index])]
        return {"count": len(schedules), "slots": slots,
                "has_wishes": bool(situation.get("wishes")),
                "against_wishes": against_wishes(situation, schedules[index])}

    def replacement(self, schedule, slot, doctor):
        """Finds a replacement in the schedule shown on the page, see find_replacement."""
        check(self.coordinator is not None, "Start the search first.")
        return find_replacement(self.coordinator.situation, schedule, slot, doctor)

    def history(self, count=10):
        """Returns summaries of the last logged runs, the newest first."""
        runs = []
        for path in sorted(self.log_folder.glob("*.jsonl"), reverse=True)[:count]:
            run = summarize(path)
            if self.is_running() and path == self.log.path:
                run["state"] = "running"
            runs.append(run)
        return runs

    def is_running(self):
        return self.thread is not None and self.thread.is_alive()

    def launch(self, situation, processes, limit, timeout):
        """Creates the coordinator and runs it in a new thread."""
        # Settings are checked first, so that wrong ones do not create an empty log.
        coordinator = Coordinator(situation, processes, limit, timeout)
        self.log = RunLog(self.log_folder)
        coordinator.log = self.log.write
        self.coordinator = coordinator
        self.thread = threading.Thread(target=self.run, args=(coordinator, self.log))
        self.thread.start()

    def run(self, coordinator, log):
        """Main function of the thread."""
        try:
            coordinator.run()
        finally:
            log.close()

    def stop_and_wait(self):
        if self.is_running():
            self.coordinator.stop()
            self.thread.join()
