"""Web server for the page. It only passes commands to the application."""
import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlparse

from config import check, prepare

WEB_FOLDER = Path(__file__).resolve().parent / "web"
PAGE_FILES = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


class WebServer(ThreadingHTTPServer):
    """Every request has its own thread, so the page is never blocked by another request."""

    # On Windows this option would allow two running applications on the same port.
    allow_reuse_address = os.name != "nt"

    def __init__(self, port, app, situation_folder):
        """
        :param port: port number, OSError is raised if it is already used
        :param app: controlled application
        :param situation_folder: folder with the saved situations
        """
        # 127.0.0.1 means that other computers cannot connect.
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
        self.situation_folder = situation_folder

    def situation_path(self, name):
        """Returns the path of a saved situation, the name cannot lead to another folder."""
        check(re.fullmatch(r"[A-Za-z0-9_-]+", name),
              "The name can contain only letters without accents, digits, _ and -.")
        return self.situation_folder / f"{name}.json"

    # Every function below handles one address. The parameter contains the received data.

    def get_status(self, data):
        return self.app.status()

    def get_schedule(self, data):
        return self.app.schedule(int(data["index"]))

    def get_history(self, data):
        return self.app.history()

    def get_situations(self, data):
        return sorted(path.stem for path in self.situation_folder.glob("*.json"))

    def get_situation(self, data):
        return json.loads(self.situation_path(data["name"]).read_text(encoding="utf-8"))

    def save(self, data):
        path = self.situation_path(data["name"])
        prepare(dict(data["situation"]))    # only a check, the copy is not needed
        text = json.dumps(data["situation"], ensure_ascii=False, indent=2)
        # The old file is replaced only after the new one is complete, a full disk cannot damage it.
        temporary = path.with_suffix(".tmp")
        try:
            temporary.write_text(text + "\n", encoding="utf-8")
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def start(self, data):
        self.app.start(prepare(data["situation"]), data["processes"],
                       data["limit"], data["timeout"])

    def restart(self, data):
        self.app.restart(prepare(data["situation"]), data["processes"],
                         data["limit"], data["timeout"])

    def pause(self, data):
        self.app.pause()

    def resume(self, data):
        self.app.resume()

    def replacement(self, data):
        return self.app.replacement(data["schedule"], data["slot"], data["doctor"])

    def quit(self, data):
        self.app.quit()
        # shutdown() waits for the server, so it must be called from another thread.
        threading.Thread(target=self.shutdown).start()

    GET = {"/status": get_status, "/schedule": get_schedule, "/history": get_history,
           "/situations": get_situations, "/situation": get_situation}
    POST = {"/start": start, "/restart": restart, "/pause": pause, "/resume": resume,
            "/save": save, "/replacement": replacement, "/quit": quit}


class Handler(BaseHTTPRequestHandler):
    """Reads one request and sends the answer."""

    def do_GET(self):
        """Sends a file of the page or data in JSON."""
        url = urlparse(self.path)
        if url.path in PAGE_FILES:
            name, content_type = PAGE_FILES[url.path]
            self.send(200, (WEB_FOLDER / name).read_bytes(), content_type)
        else:
            self.execute(WebServer.GET.get(url.path), lambda: dict(parse_qsl(url.query)))

    def do_POST(self):
        """Executes a command from the page."""
        self.execute(WebServer.POST.get(self.path), self.read_json)

    def read_json(self):
        """Returns the data sent by the page."""
        # Other websites cannot send this type without permission, so they cannot control us.
        check(self.headers.get("Content-Type") == "application/json", "JSON is required.")
        return json.loads(self.rfile.read(int(self.headers["Content-Length"])))

    def execute(self, action, read_data):
        """
        Calls the function for the address and sends its result.
        :param action: function of WebServer, None if the address does not exist
        :param read_data: function that returns the data of the request
        """
        if action is None:
            self.send_json(404, {"error": "Unknown address."})
            return
        try:
            result = action(self.server, read_data())
        except (ValueError, OSError) as error:
            self.send_json(400, {"error": str(error)})
        except (KeyError, TypeError, AttributeError) as error:
            self.send_json(400, {"error": f"The data has a wrong structure: {error!r}"})
        else:
            self.send_json(200, result)

    def send_json(self, code, data):
        self.send(code, json.dumps(data).encode("utf-8"), "application/json")

    def send(self, code, body, content_type):
        """Sends the whole answer."""
        self.send_response(code)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *arguments):
        """The page asks for the status every second, so requests are not printed."""
