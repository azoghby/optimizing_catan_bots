import os
from pathlib import Path

from flask import send_from_directory
from catanatron.registry import REGISTRY
from catanatron.web import create_app
from tempfile import TemporaryDirectory
import sys

from practice.bookmarks import routes as bookmark_routes, upgrade_bookmarks
from player import BotPlayer
from versions import RELEASES, export_policy, load_release
from replay_learning import BASE, STORE, learned_seat, promoted_seats

root = Path(__file__).resolve().parent
os.environ["DATABASE_URL"] = "sqlite:///" + str(root / "games.sqlite")
release_cache = TemporaryDirectory(prefix="catan-releases-")
sys.path.insert(0, release_cache.name)
for label in RELEASES:
    REGISTRY.register(label, load_release(release_cache.name, label))
REGISTRY.register(BotPlayer.LABEL, BotPlayer)
# Old saves store the unversioned registry key. Seat them with the latest bot.
REGISTRY.register("WINTER", BotPlayer)
promotions = list(promoted_seats(STORE))
if promotions:
    export_policy(release_cache.name, BASE, "replay_base")
    from replay_base.player import BotPlayer as ReplayBase
    for label, rules in promotions:
        seat = learned_seat(ReplayBase, rules)
        seat.LABEL = label
        REGISTRY.register(label, seat)
dist = root / ".upstream/ui/dist"


def create_practice_app(config=None):
    app = create_app(config)
    with app.app_context():
        upgrade_bookmarks()
    app.register_blueprint(bookmark_routes)

    @app.get("/")
    @app.get("/games/<game_id>")
    @app.get("/games/<game_id>/states/<int:state_index>")
    def index(game_id=None, state_index=None):
        return send_from_directory(dist, "index.html")

    @app.get("/<path:path>")
    def asset(path):
        return send_from_directory(dist, path)

    return app


app = create_practice_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5071)
