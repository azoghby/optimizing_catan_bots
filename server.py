import os
from pathlib import Path

from flask import send_from_directory
from catanatron.registry import REGISTRY
from catanatron.web import create_app
from tempfile import TemporaryDirectory
import sys

from player import BotPlayer
from versions import RELEASES, load_release

root = Path(__file__).resolve().parent
os.environ["DATABASE_URL"] = "sqlite:///" + str(root / "games.sqlite")
release_cache = TemporaryDirectory(prefix="catan-releases-")
sys.path.insert(0, release_cache.name)
for label in RELEASES:
    REGISTRY.register(label, load_release(release_cache.name, label))
REGISTRY.register(BotPlayer.LABEL, BotPlayer)
# Old saves store the unversioned registry key. Seat them with the latest bot.
REGISTRY.register("WINTER", BotPlayer)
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
