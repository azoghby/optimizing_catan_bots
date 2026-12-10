import os
from pathlib import Path

from flask import send_from_directory
from catanatron.registry import REGISTRY
from catanatron.web import create_app
from winter import WinterPlayer

root = Path(__file__).resolve().parent
os.environ["DATABASE_URL"] = "sqlite:///" + str(root / "games.sqlite")
REGISTRY.register("WINTER", WinterPlayer)
app = create_app()
dist = root / ".upstream/ui/dist"


@app.get("/")
@app.get("/games/<game_id>")
def index(game_id=None):
    return send_from_directory(dist, "index.html")


@app.get("/<path:path>")
def asset(path):
    return send_from_directory(dist, path)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5071)
