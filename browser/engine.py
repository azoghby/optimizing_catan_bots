"""Single-worker local practice API. The worker mounts and flushes /saves."""
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from catanatron import Color, Game
from catanatron.apply_action import yield_resources
from catanatron.state_functions import player_key
from catanatron.models.map import PORT_DIRECTION_TO_NODEREFS, build_map
from catanatron.models.player import HumanPlayer
from catanatron.models.enums import ActionType
from catanatron.serialization import (
    SCHEMA_VERSION, action_from_json, action_record_from_json, state_from_json,
    state_to_json, web_view,
)
from bots.endgame import RoadGuard
from bots.practice import Normal as BaseNormal, Expert


class Normal(RoadGuard, BaseNormal):
    """Apply the pass check only in Normal. Keep Expert's search policy independent."""



MODES = {"NORMAL": Normal, "EXPERT": Expert}
LEGACY_MODES = {"FAST": "NORMAL", "V_17": "NORMAL", "ADVANCED": "EXPERT"}


def saved_mode(doc):
    mode = doc.get("mode", "NORMAL")
    return LEGACY_MODES.get(mode, mode)


SAVES = Path("/saves")
SEATS = ["HUMAN"] + ["NORMAL"] * 3
GAME_PATH = re.compile(r"/api/games/([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})/(.+)")


class Rejected(Exception):
    pass


def check(valid, status=400):
    if not valid:
        raise Rejected(status)


def players(mode="NORMAL"):
    return [HumanPlayer(c) if c == Color.RED else MODES[mode](c) for c in Color]


def save(document):
    # Only two checkpoints regardless of game length. The latest one carries
    # the single action log, ordered deck and RNG required for exact resumption.
    SAVES.mkdir(parents=True, exist_ok=True)
    path = SAVES / (document["head"]["game"]["id"] + ".json")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, separators=(",", ":")), encoding="utf8")
    temporary.replace(path)


def create(body):
    check(isinstance(body, dict) and isinstance(body.get("players"), list))
    keys = [str(p).upper() for p in body["players"]]
    check(len(keys) == 4 and keys[1] in MODES and keys == ["HUMAN"] + [keys[1]]*3)
    mode = keys[1]
    template = body.get("map_template", "BASE")
    discard = body.get("discard_limit", 7)
    target = body.get("vps_to_win", 10)
    friendly = body.get("friendly_robber", False)
    check(template in ("BASE", "MINI", "TOURNAMENT"))
    check(type(discard) is int and 5 <= discard <= 20)
    check(type(target) is int and 3 <= target <= 20 and type(friendly) is bool)
    game = Game(players(mode), catan_map=build_map(template), discard_limit=discard,
                vps_to_win=target, friendly_robber=friendly)
    initial = state_to_json(game)
    save(dict(mode=mode, base=initial, head=initial, controller="human", revision=0, assisted="no", notes={}, payouts={}))
    return 200, {"game_id": game.id}


def load(game_id):
    path = SAVES / (game_id + ".json")
    check(path.is_file(), 404)
    doc = json.loads(path.read_text(encoding="utf8"))
    for checkpoint in (doc["base"], doc["head"]):
        check(checkpoint["game"]["id"] == game_id and checkpoint["schema_version"] == SCHEMA_VERSION, 410)
    return doc


def roll_payout(board, bank, dice):
    # A roll leaves the board unchanged. Use the bank *before* payment.
    if sum(dice) == 7:
        return {}
    paid, _ = yield_resources(board, bank, sum(dice))
    return {color.value: counts for color, counts in paid.items() if any(counts)}


def checkpoint(doc, game):
    head = state_to_json(game)
    action, result = head["action_records"][-1]
    if action[1] == "ROLL":
        doc["payouts"][str(len(head["action_records"]))] = roll_payout(
            game.state.board, doc["head"]["resource_freqdeck"], result)
    doc["head"] = head


def restore(doc, index="latest"):
    mode = saved_mode(doc)
    records = doc["head"]["action_records"]
    if index == "latest" and "payouts" in doc:
        return state_from_json(doc["head"], players(mode))
    check(index == "latest" or re.fullmatch("[0-9]{1,10}", index))
    target = len(records) if index == "latest" else int(index)
    check(target <= len(records), 404)
    game = state_from_json(doc["base"], players(mode))
    # Backfill pre-dashboard saves during replay. Keep the authoritative
    # checkpoint (including its RNG) for resumed live play.
    payouts = doc.setdefault("payouts", {})
    for move, entry in enumerate(records[:target], 1):
        if entry[0][1] == "ROLL":
            payouts[str(move)] = roll_payout(game.state.board, game.state.resource_freqdeck, entry[1])
        record = action_record_from_json(entry)
        game.execute(record.action, validate_action=False, action_record=record)
    return state_from_json(doc["head"], players(mode)) if index == "latest" else game


def status(game, doc):
    return dict(seat="RED", mode=saved_mode(doc), assisted=doc.get("assisted", "unknown"), controller=doc["controller"], revision=doc["revision"],
                state_index=len(game.state.action_records), current_color=game.state.current_color().value,
                finished=game.winning_color() is not None)


def view(game, doc, latest=True):
    data = web_view(game, "RED")
    for entry in data["tiles"]:
        if entry["tile"]["type"] == "PORT":
            port = game.state.board.map.tiles[tuple(entry["coordinate"])]
            entry["tile"]["port_nodes"] = [port.nodes[n] for n in PORT_DIRECTION_TO_NODEREFS[port.direction]]
    data["roll_payouts"] = {k: v for k, v in doc["payouts"].items() if int(k) <= data["state_index"]}
    winner = game.winning_color()
    if winner is not None:
        data["final_points"] = {
            c.value: game.state.player_state[f"{player_key(game.state, c)}_ACTUAL_VICTORY_POINTS"]
            for c in game.state.colors
        }
        data["winner_points"] = data["final_points"][winner.value]
    data["development_listdeck"] = {"UNKNOWN": len(game.state.development_listdeck)}
    for index, entry in enumerate(data["action_records"]):
        action = entry[0]
        # The base client hides all opponents' steal results. Red also knows
        # which card left their own hand. Leave all other victims redacted.
        if action[1] == "MOVE_ROBBER" and action[2][1] == "RED":
            entry[1] = game.state.action_records[index].result
        if action[0] != "RED" and action[1] == "DISCARD_RESOURCE":
            action[2] = entry[1] = None
    if latest:
        data["seat_control"] = status(game, doc)
    if (not latest or doc["controller"] != "human" or data["current_color"] != "RED"
            or data["winning_color"]):
        data["current_playable_actions"] = []
    return 200, data


def control(doc, body, switch):
    fields = {"revision", "state_index"}
    check(isinstance(body, dict) and set(body) == (fields | {"controller"} if switch else fields))
    check(all(type(body[k]) is int and body[k] >= 0 for k in fields))
    game = restore(doc)
    cursor = status(game, doc)
    check(not cursor["finished"] and all(body[k] == cursor[k] for k in fields), 409)
    if switch:
        target = body["controller"]
        check(target in ("human", "v_17"))
        if doc["controller"] != target:
            doc["controller"] = target
            doc["revision"] += 1
    else:
        check(doc["controller"] == "v_17", 409)
        if game.state.current_player().is_bot:
            game.play_tick()
        else:
            game.play_tick(decide_fn=lambda _, g, actions: MODES[saved_mode(doc)](Color.RED).decide(g, actions))
            doc["assisted"] = "yes"
        checkpoint(doc, game)
    save(doc)
    return 200, status(game, doc)


def check_counter(doc, body):
    """Ask the proposer about a price without consuming Red's formal reply."""
    check(isinstance(body, dict) and set(body) == {"state_index", "terms"})
    terms = body["terms"]
    check(isinstance(terms, list) and len(terms) == 10 and
          all(type(n) is int and 0 <= n <= 19 for n in terms))
    # This restore is disposable. Never checkpoint the quote or advance live RNG.
    game = restore(doc)
    check(doc["controller"] == "human" and game.winning_color() is None and
          type(body["state_index"]) is int and body["state_index"] == len(game.state.action_records)
          and any(a.color == Color.RED and a.action_type == ActionType.REJECT_TRADE
                  for a in game.playable_actions), 409)
    try:
        game.execute(action_from_json(["RED", "COUNTER_TRADE", terms]))
    except ValueError:
        raise Rejected(400) from None
    # Keep existing replies. Don't predict or query the hands of remaining seats.
    while True:
        decline = next((a for a in game.playable_actions if a.action_type == ActionType.REJECT_TRADE), None)
        if decline is None:
            break
        game.execute(decline)
    choice = game.state.current_player().decide(game, game.playable_actions)
    return 200, {"interested": choice.action_type == ActionType.CONFIRM_TRADE and
                 choice.value[10] == Color.RED}


def act(doc, body):
    # Browser moves carry the position seen by this tab. Older callers send raw actions.
    if isinstance(body, dict) and body:
        check(set(body) == {"state_index", "revision", "action"})
        check(type(body["state_index"]) is int and type(body["revision"]) is int)
        if (body["state_index"] != len(doc["head"]["action_records"])
                or body["revision"] != doc["revision"]):
            return 409, {"error": "Stale position", "stale": True}
        body = body["action"]
    check(doc["controller"] == "human", 409)
    game = restore(doc)
    if game.winning_color() is not None:
        return view(game, doc)
    if game.state.current_player().is_bot:
        check(body is None or body == {}, 409)
        game.play_tick()
    else:
        check(isinstance(body, list) and len(body) == 3, 409)
        try:
            action = action_from_json(body)
            check(action.color == Color.RED, 409)
            game.execute(action)
        except (ValueError, TypeError, KeyError, IndexError):
            raise Rejected(400) from None
    checkpoint(doc, game)
    save(doc)
    return view(game, doc)


def route(method, path, body):
    url = urlsplit(path)
    query = parse_qs(url.query, keep_blank_values=True)
    if method == "GET" and url.path == "/api/players":
        return 200, [dict(key=key, name=name, is_bot=key != "HUMAN", source="local",
                          params=[], description=name) for key, name in (("HUMAN", "Human"),
                          *((key, cls.LABEL) for key, cls in MODES.items()))]
    if method == "POST" and url.path == "/api/games":
        return create(body)
    match = GAME_PATH.fullmatch(url.path)
    check(match, 404)
    game_id, resource = match.groups()
    check(all(seat.upper() == "RED" for seat in query.get("as", [])), 403)
    doc = load(game_id)
    if method == "GET" and resource.startswith("analysis/"):
        check(restore(doc).winning_color() is not None, 409)
        index = resource[9:]
        records = doc["head"]["action_records"]
        check(re.fullmatch("[0-9]{1,10}", index) and 1 <= int(index) <= len(records))
        before = restore(doc, str(int(index)-1))
        chosen = action_record_from_json(records[int(index)-1]).action
        if __package__:
            from .review import compare
        else:
            from review import compare
        comparison = compare(before, chosen)
        check(comparison is not None, 404)
        return 200, comparison
    if method == "GET" and resource == "analysis":
        check(restore(doc).winning_color() is not None, 409)
        if __package__:
            from .review import analyze
        else:  # The browser archive loads engine as a top-level module.
            from review import analyze
        initial = state_from_json(doc["base"], players(saved_mode(doc)))
        return 200, analyze(initial, doc["head"]["action_records"])
    if method == "GET" and resource.startswith("states/"):
        index = resource[7:]
        return view(restore(doc, index), doc, index == "latest")
    if method == "GET" and resource == "controller":
        return 200, status(restore(doc), doc)
    if method == "PUT" and resource == "controller":
        return control(doc, body, True)
    if method == "POST" and resource == "controller/step":
        return control(doc, body, False)
    if method == "POST" and resource == "counter-check":
        return check_counter(doc, body)
    if method == "POST" and resource == "actions":
        return act(doc, body)
    notes = doc["notes"]
    if method == "GET" and resource == "bookmarks":
        moves = sorted(map(int, notes))
        if query.get("include") == ["notes"]:
            return 200, [dict(move=i, note=notes[str(i)]) for i in moves]
        return 200, moves
    mark = re.fullmatch(r"bookmarks/([1-9][0-9]{0,9})(/note)?", resource)
    if method == "PUT" and mark:
        key = mark[1]
        check(int(key) <= len(doc["head"]["action_records"]), 404)
        if mark[2]:
            check(key in notes, 404)
            check(isinstance(body, dict) and isinstance(body.get("note"), str))
            notes[key] = body["note"]
        else:
            notes.setdefault(key, "")
        save(doc)
        return 204, None
    raise Rejected(404)


def request(method, path, body=None):
    """Return the HTTP status and a JSON-safe body. Never expose save contents on errors."""
    try:
        return route(method.upper(), path, body)
    except Rejected as error:
        code = error.args[0]
        return code, {"error": {400: "Invalid request", 403: "Only Red's view is available",
                                404: "Not found", 409: "Refresh the current turn before continuing",
                                410: "Incompatible save"}.get(code, "Request failed")}
