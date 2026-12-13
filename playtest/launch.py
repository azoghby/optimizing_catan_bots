"""Start the volunteer's isolated table. No dependency installation here."""
import os
import webbrowser

from werkzeug.serving import make_server
from server import app


if __name__ == "__main__":
    with make_server("127.0.0.1", int(os.environ.get("PILOT_PORT", "5072")), app, threaded=True) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Your practice table is at {url}\nLeave this window open. Press Control-C to stop.", flush=True)
        if not os.environ.get("PILOT_NO_BROWSER"):
            webbrowser.open(url)
        server.serve_forever()
