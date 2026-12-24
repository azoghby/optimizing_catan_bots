"""Replay the late road race using the local official engine and filtered seats."""
import argparse
import json
from pathlib import Path

from .goal_rbridge import Candidate, Sites
from .r_position import histories, post_production

EXAMPLE = Path(".local/ladder/live2/replays/cf012113a911409c.json")


def checkpoint(replay, roll=79):
    n = 0
    for i, e in enumerate(replay["events"]):
        if e["type"] == "diceRolled":
            n += 1
        if n == roll and e["type"] == "resourcesProduced":
            return i+1
    raise ValueError("Missing production checkpoint")


def trace(doc, policy, roll=79):
    from .hexbridge import local as ref
    stop = checkpoint(doc, roll)
    state = post_production(doc, stop)
    current = state.current_player
    hero = current.value
    hist = histories(doc, stop)[hero]
    engine = ref.OpenHexEngine()
    for _ in range(12):
        view = ref.convert_state_field_names(ref.filter_state_for_player(ref.to_json(state), hero))
        if any(p["color"] != hero and (p["hand"] or p["devCards"]) for p in view["players"]):
            raise ValueError("Unfiltered seat")
        seat = ref.Seat(view["board"], "expert")
        seat.policy = policy
        move = seat.decide(view, hero, hist)
        if move["type"] in ("proposeTrade", "endTurn"):
            return
        action = ref._action_from_json(dict(ref.normalize_action_fields(move), player=hero))
        result = engine.execute_action(state, action)
        if not result.success:
            raise ValueError(result.error)
        state = result.state
        for e in result.events:
            hist.append(ref.convert_event_field_names(ref.filter_event_for_player(ref.to_json(e), hero)))
        yield move, state.get_player(current).longest_road_length, state.compute_vp(current)


def continuations(doc, count):
    """Condition only on what the player knew after this production event."""
    from .goal_arena import Mixed
    from .r_position import branch
    from .v2field import field_for

    stop = checkpoint(doc)
    for i in range(count):
        seed = 40740000 + i
        seat = doc["turnOrder"].index(doc["events"][stop-2]["player"])
        field = ("normal", "mixed", "transfer")[i % 3]
        rivals = (None, Mixed, field_for(seed, seat))[i % 3]
        row = dict(seed=seed, seat=seat, field=field)
        for label, policy in (("sites", Sites), ("trial", Candidate)):
            row[label] = branch(doc, stop, policy, seed, rivals)
        print(json.dumps(row), flush=True)


def changes(folder):
    """Look for the first intervention on archived, filtered trajectories."""
    from catanatron.models.actions import generate_playable_actions
    from catanatron.models.enums import Action, ActionType as T
    from .goal_rbridge import next_road
    from .hexbridge.position import Geometry, color
    from .v2stress import read_trace

    kinds = {"endTurn": T.END_TURN, "proposeTrade": T.OFFER_TRADE, "buildRoad": T.BUILD_ROAD}
    for path in sorted(folder.glob("[0-9]*.jsonl.gz")):
        board, frames, summary = read_trace(path)
        geo = Geometry(board)
        result = {k: summary[k] for k in ("seed", "seat", "field", "winner", "hero", "actions")}
        events = []
        for frame in frames:
            events.extend(frame["delta"])
            move = frame["results"]["sites"]["move"]
            view, hero = frame["state"], frame["hero"]
            if move["type"] not in kinds or not view.get("longestRoadPlayer"):
                continue
            own = next(p for p in view["players"] if p["color"] == hero)
            if (own["longestRoadLength"] < 4 or sum(own["hand"].values()) < 2
                    or (move["type"] != "buildRoad" and view["longestRoadPlayer"] != hero)):
                continue
            g = geo.project(view, hero, events)
            actions = generate_playable_actions(g.state)
            edge = geo.edge(move) if move["type"] == "buildRoad" else None
            original = Action(color(hero), kinds[move["type"]], edge)
            decision = next_road(g.state, color(hero), actions, original)
            if decision:
                if decision not in actions:
                    raise ValueError("Illegal proposed action")
                result.update(turn=view["turnNumber"], previous=move["type"],
                              replacement=decision.action_type.name)
                break
        print(json.dumps(result), flush=True)


def replay_changes(path):
    """Replay affected boards from the start and verify the original outcome."""
    from .hexbridge.local import run
    from .v2stress import assignment, BASE

    for line in path.read_text().splitlines():
        row = json.loads(line)
        if "replacement" in row:
            job = assignment(row["seed"] - BASE)
            for name, policy in (("sites", Sites), ("trial", Candidate)):
                row[name] = run(job.seed, "expert", job.seat, hero_policy=policy,
                                rival_policy=job.rivals(), action_limit=6000, matched=True)
            row["reproduced"] = all(row["sites"][k] == row[k] for k in ("winner", "hero", "actions"))
        print(json.dumps(row), flush=True)


def award_windows(doc):
    """Classify public geometry at each claim, then observe the following orbit."""
    from collections import Counter
    from catanatron import Game
    from bots.endgame import rates
    from bots.land_strategy import ROAD
    from bots.turn_search import fund
    from bots.v20_5 import PlanningBoard
    from .goal_rbridge import advancing, capture_in_two
    from .r_corridors import RESOURCES, Normal, account, color, geometry_for, update_bank, xyz

    if any(e["type"] == "playerLeft" for e in doc["events"]):
        raise ValueError("Requires uninterrupted play")
    geo = geometry_for(doc["board"])
    names = {p["color"]: p for p in doc["players"]}
    board = Game([Normal(color(c)) for c in names], seed=71, catan_map=geo.map).state.board
    hands = {c: Counter() for c in names}
    stock = Counter({r: 19 for r in RESOURCES})
    roll = 0
    window = None
    out = []
    for event in doc["events"]:
        kind = event["type"]
        actor = event.get("player")
        hero = color(actor) if actor else None
        account(hands, event)
        update_bank(stock, event)
        if kind == "diceRolled":
            roll += 1
            if window and window["owner"] == actor and window["ended"]:
                window["next_turn"] = True
                window = None
        elif kind in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
            board.build_road(hero, geo.edge({"edge": event["vertices"]}))
            if window and actor == window["owner"] and not window["ended"]:
                window["extended"] |= board.road_lengths[hero] > window["length"]
        elif kind in ("setupSettlementPlaced", "settlementBuilt"):
            board.build_settlement(hero, geo.nodes[xyz(event["vertex"])],
                                   kind == "setupSettlementPlaced")
        elif kind == "cityBuilt":
            board.build_city(hero, geo.nodes[xyz(event["vertex"])])
        elif kind == "turnEnded" and window and actor == window["owner"]:
            window["ended"] = True
        elif kind == "longestRoadAwarded":
            if window and actor != window["owner"]:
                window["lost"] = True
                window = None
            if not actor:
                continue
            if board.road_lengths[hero] != event["length"]:
                raise ValueError("Reconstructed path length disagrees with public record")
            trial = PlanningBoard.snapshot(board)
            pressure = any(c != hero and trial.road_lengths.get(c, 0) >= event["length"]-1
                           and capture_in_two(trial, c) <= 2 for c in map(color, names))
            hand = tuple(hands[actor][r] for r in RESOURCES)
            bank = tuple(stock[r] for r in RESOURCES)
            pieces = 15 - sum(c == hero for c in board.roads.values())//2
            funds = fund(ROAD, hand, bank, rates(board, hero), (0,)*5)
            exit_edge = pieces > 0 and next(advancing(trial, hero, 1, None), None) is not None
            window = dict(game=doc["gameId"], owner=actor, name=names[actor]["name"], roll=roll,
                          length=event["length"], pressure=pressure, extension=exit_edge,
                          funded=bool(funds), lost=False, ended=False, extended=False, next_turn=False)
            out.append(window)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--games", type=int)
    mode.add_argument("--changes", type=Path)
    mode.add_argument("--awards", type=Path)
    mode.add_argument("--replay", type=Path)
    parser.add_argument("--through", help="Include only replays completed by this UTC timestamp")
    args = parser.parse_args()
    if args.awards:
        from .r_corridors import qualifying
        for path in sorted(args.awards.glob("*.json")):
            doc = json.loads(path.read_text())
            if qualifying(doc) and (not args.through or doc["completedAt"] <= args.through):
                for row in award_windows(doc):
                    print(json.dumps(row))
    elif args.changes:
        changes(args.changes)
    elif args.replay:
        replay_changes(args.replay)
    elif args.games:
        continuations(json.loads(EXAMPLE.read_text()), args.games)
    else:
        for policy in (Sites, Candidate):
            print(policy.LABEL, list(trace(json.loads(EXAMPLE.read_text()), policy)))
