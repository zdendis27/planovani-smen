"""Starts the application and opens its page in the browser."""
import webbrowser
from pathlib import Path

from application import Application
from server import WebServer

PORT = 8765
ROOT = Path(__file__).resolve().parent.parent


def main():
    """Runs the web server until the user quits the application."""
    address = f"http://127.0.0.1:{PORT}/"
    app = Application(ROOT / "data" / "logs")
    try:
        server = WebServer(PORT, app, ROOT / "situations")
    except OSError:
        # The port also works as a lock against a second running application.
        print(f"The application is already running, or port {PORT} is used by another program.")
        webbrowser.open(address)
        return
    print(f"The application is running at {address}")
    print("Use the Quit button on the page or Ctrl+C to end it.")
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.quit()
        server.server_close()
    print("Everything has been stopped.")


# Without this condition every new process would start the whole program again on Windows.
if __name__ == "__main__":
    main()
