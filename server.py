import os
from pathlib import Path

from flask import Blueprint, abort, jsonify, request, send_from_directory
from catanatron.serialization import action_from_json, web_view
from catanatron.web.models import db, get_game_state, upsert_game_state
from catanatron.registry import REGISTRY
from catanatron.web import create_app
from tempfile import TemporaryDirectory
import sys

from practice.bookmarks import routes as bookmark_routes, upgrade_bookmarks
from bots.player import BotPlayer
from versions import RELEASES, export_policy, load_release
from bots.replay_learning import BASE, STORE, learned_seat, promoted_seats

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


class SeatControl(db.Model):
    """The original player specs remain authoritative for ownership and replay."""
    __tablename__ = "practice_seat_control"
    game_id = db.Column(db.String(64), primary_key=True)
    seat = db.Column(db.String(12), nullable=False)
    controller = db.Column(db.String(12), nullable=False)
    revision = db.Column(db.Integer, nullable=False)


control_routes = Blueprint("control", __name__, url_prefix="/api/games/<game_id>")


def _lock():
    # Acquire the SQLite writer lock before reading either cursor. A switch and
    # an ordinary browser action must never race on two copies of one prompt.
    db.session.connection().exec_driver_sql("BEGIN IMMEDIATE")


def _local_request():
    origin = request.headers.get("Origin")
    if origin and origin != request.host_url.rstrip("/"):
        abort(403)


def _control(game):
    humans = [p.color.value for p in game.state.players if not p.is_bot]
    if len(humans) != 1:
        abort(409, description="Requires exactly one human seat")
    control = db.session.get(SeatControl, game.id)
    if control is None:
        control = SeatControl(game_id=game.id, seat=humans[0], controller="human", revision=0)
    if control.seat != humans[0]:
        abort(409)
    return control


def _status(game, control):
    return dict(seat=control.seat, controller=control.controller, revision=control.revision,
                state_index=len(game.state.action_records), current_color=game.state.current_color().value,
                finished=game.winning_color() is not None)


@control_routes.route("/controller", methods=["GET", "PUT"])
@control_routes.post("/controller/step")
def controller(game_id):
    _local_request()
    if request.method in ("GET", "HEAD"):
        game = get_game_state(game_id)
        return _status(game, _control(game))

    data = request.get_json(silent=True)
    fields = {"state_index", "revision"}
    if request.method == "PUT":
        fields.add("controller")
    if (not isinstance(data, dict) or set(data) != fields
            or any(type(data[k]) is not int or data[k] < 0 for k in ("state_index", "revision"))):
        abort(400)
    _lock()
    game = get_game_state(game_id)
    control = _control(game)
    if (data["state_index"] != len(game.state.action_records)
            or data["revision"] != control.revision or game.winning_color() is not None):
        abort(409, description="Refresh controller status before continuing")

    if request.method == "PUT":
        target = data["controller"]
        if target not in ("human", "v_17"):
            abort(400)
        if control.controller != target:
            control.controller = target
            control.revision += 1
            db.session.add(control)
        response = _status(game, control)
        db.session.commit()
        return response

    if control.controller == "human":
        abort(409)
    # Execute one legal decision, even for multi-step cards or negotiations.
    # Existing opponents continue using their original saved policies.
    player = game.state.current_player()
    if not player.is_bot:
        replacement = REGISTRY.build(control.controller, player.color)
        game.play_tick(decide_fn=lambda _, view, actions: replacement.decide(view, actions))
    else:
        game.play_tick()
    response = _status(game, control)
    upsert_game_state(game)
    return response


def _managed_game():
    if request.endpoint not in ("api.post_action_endpoint", "api.get_game_endpoint"):
        return
    if request.method == "OPTIONS":
        return
    game_id = request.view_args["game_id"]
    if request.method == "POST":
        _lock()
    index = request.view_args.get("state_index", "latest")
    if index != "latest" and (not index.isdecimal() or len(index) > 10):
        abort(400)
    game = get_game_state(game_id, None if index == "latest" else int(index))
    if sum(not player.is_bot for player in game.state.players) != 1:
        return
    _local_request()
    control = _control(game)
    if request.args.get("as", control.seat).upper() != control.seat:
        abort(403)
    if request.method == "POST":
        if control.controller != "human":
            abort(409, description="Reclaim the seat before using normal controls")
        if game.winning_color() is None:
            body = request.get_json(silent=True)
            if game.state.current_player().is_bot:
                if request.data and body != {}:
                    abort(409)
                game.play_tick()
            else:
                if not isinstance(body, list) or len(body) != 3:
                    abort(409)
                try:
                    action = action_from_json(body)
                    if action.color != game.state.current_color():
                        abort(409)
                    game.execute(action)
                except (ValueError, IndexError, TypeError, KeyError):
                    abort(400)
            upsert_game_state(game)
    view = web_view(game, control.seat)
    # Even an unordered count by card type can identify a rival's only draw.
    view["development_listdeck"] = {"UNKNOWN": len(game.state.development_listdeck)}
    if index == "latest":
        view["seat_control"] = _status(game, control)
    if control.controller != "human" or game.state.current_color().value != control.seat:
        view["current_playable_actions"] = []
    return jsonify(view)


def create_practice_app(config=None):
    app = create_app(config)
    with app.app_context():
        upgrade_bookmarks()
    app.register_blueprint(bookmark_routes)
    app.register_blueprint(control_routes)
    app.before_request(_managed_game)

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
