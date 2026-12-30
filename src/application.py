"""Controls the runs: start, pause, resume, restart, quit. It computes nothing itself."""
import threading

from coordinator import Coordinator
from log import RunLog, summarize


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
        return self.coordinator.status() if self.coordinator else {"state": "ready"}

    def history(self):
        """Returns summaries of all logged runs, the newest first."""
        runs = []
        for path in sorted(self.log_folder.glob("*.jsonl"), reverse=True):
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
