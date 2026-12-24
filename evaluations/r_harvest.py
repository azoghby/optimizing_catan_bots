"""Measure city timing and deterministic scoring options from the sixteenth game."""
import argparse
from collections import Counter
import json
from pathlib import Path

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY
from bots.turn_search import fund
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import army_possible
from .hexbridge.position import color
from .r_bridge import checkpoint
from .r_position import branch, histories, post_production, sample_prefix

EXAMPLE = Path(".local/ladder/live2/replays/99020721c9bd4873.json")
ZERO = (0,) * 5


def income(doc, breaks=(58, 70, 74, 76)):
    """Separate gross dice exposure from actual transfers in fixed windows."""
    from .hexbridge.position import OFFSETS, TERRAIN, xyz
    from .r_corridors import account

    hero = next(p["color"] for p in doc["players"] if p["name"] == "CatanOfflineExpert")
    hands = {p: Counter() for p in doc["turnOrder"]}
    claims = Counter()
    tiles = {}
    for tile in doc["board"]["tiles"]:
        resource = TERRAIN[tile["terrain"]]
        if not resource:
            continue
        for offset in OFFSETS.values():
            node = tuple(a+b for a, b in zip(xyz(tile["location"]), offset))
            tiles.setdefault(node, []).append((tile["number"], resource.lower()))

    def blank():
        return {key: Counter() for key in ("gross", "expected", "actual", "to_bank", "from_bank",
                                           "to_rivals", "from_rivals")}

    rows = {n: blank() for n in breaks}
    n = 0
    for event in doc["events"]:
        kind, actor = event["type"], event.get("player")
        account(hands, event)
        if kind == "diceRolled":
            n += 1
        row = rows[next(stop for stop in breaks if n <= stop)]
        if kind == "diceRolled":
            for (number, resource), count in claims.items():
                row["expected"][resource] += count * (6 - abs(7-number))
                if event["die1"] + event["die2"] == number:
                    row["gross"][resource] += count
        if kind in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt") and actor == hero:
            claims.update(tiles[xyz(event["vertex"])])
        if kind == "resourcesProduced":
            row["actual"].update(event["production"].get(hero, {}))
        if kind == "bankTradeExecuted" and actor == hero:
            row["to_bank"].update(event["offering"])
            row["from_bank"].update(event["requesting"])
        if kind == "tradeExecuted" and hero in (actor, event["partner"]):
            row["to_rivals"].update(event["offering" if actor == hero else "requesting"])
            row["from_rivals"].update(event["requesting" if actor == hero else "offering"])
        if n in breaks and kind in ("turnEnded", "gameWon"):
            row["end_hand"] = +hands[hero]
    for row in rows.values():
        row["expected"] = {key: round(value/36, 4) for key, value in row["expected"].items()}
    return rows


def upgrade(policy_turn, site):
    """One-shot intervention from the selected roll through its first city only."""
    class Force(Sites):
        LABEL = "City branch"

        def decide(self, game, playable_actions):
            state = game.state
            if (state.num_turns == policy_turn and state.colors[state.current_turn_index] == self.color
                    and any(a.action_type == T.END_TURN for a in playable_actions)
                    and state.board.buildings.get(site) == (self.color, "SETTLEMENT")):
                payment = fund(CITY, tuple(sf.get_player_freqdeck(state, self.color)),
                               state.resource_freqdeck, rates(state.board, self.color), ZERO)
                if not payment:
                    raise ValueError("Unfunded city branch")
                kind, value = (T.MARITIME_TRADE, payment[2]) if payment[2] else (T.BUILD_CITY, site)
                return next(a for a in playable_actions if a.action_type == kind and a.value == value)
            return super().decide(game, playable_actions)
    return Force


def options(state, hero):
    """Optimistic resources, free roads and extra points from at most one held play."""
    hand = tuple(sf.get_player_freqdeck(state, hero))
    yield hand, 0, 0

    def has(kind):
        return sf.player_can_play_dev(state, hero, kind)

    if has("ROAD_BUILDING"):
        yield hand, 2, 0
    if has("MONOPOLY"):
        for j, stock in enumerate(state.resource_freqdeck):
            yield hand[:j] + (19-stock,) + hand[j+1:], 0, 0
    if has("KNIGHT"):
        for i in range(5):
            yield tuple(h + int(i == j) for j, h in enumerate(hand)), 0, 2*army_possible(state, hero)
    if has("YEAR_OF_PLENTY"):
        for i in range(5):
            for j in range(i, 5):
                yield tuple(h + (i == k) + (j == k) for k, h in enumerate(hand)), 0, 0


def can_cut(board, hero):
    """A new settlement can break a holder's line only at a junction on it."""
    rival = board.road_color
    return (rival not in (None, hero)
            and any(sum(board.get_edge_color((n, a)) == rival for a in board.buildable_subgraph[n]) >= 2
                    for n in board.board_buildable_ids))


def relaxed(state, hero):
    """Upper bound on immediate scoring without negotiations or a lucky draw.

    Ignore piece limits, settlement spacing and all road geometry except total
    pieces, existing award and possible cut vertices. Allow every resource to
    trade 2:1, an unlimited bank and the best possible theft. Never use any
    rival's private development or resource identity.
    """
    board = state.board
    existing = sum(c == hero for c in board.roads.values()) // 2
    allow_cut = can_cut(board, hero)
    points = sf.get_actual_victory_points(state, hero)
    best = points
    for hand, free, army in options(state, hero):
        for settlements in range(1 + sum(hand)//4):
            for cities in range(1 + (sum(hand) - 4*settlements)//5):
                for road in (False, True):
                    if road and board.road_color == hero:
                        continue
                    length = 5 if not board.road_color or (settlements and allow_cut) else board.road_length+1
                    paid = max(0, length-existing-free) if road else 0
                    cost = (paid + settlements, paid + settlements, settlements,
                            settlements + 2*cities, 3*cities)
                    if fund(cost, hand, (19,)*5, (2,)*5, ZERO):
                        best = max(best, points + settlements + cities + army + 2*road)
    return best


def start(doc, roll, seed):
    """Reconstruct one compatible world and filter the result before projection."""
    from .hexbridge import local as ref
    stop = checkpoint(doc, roll)
    sampled = sample_prefix(doc, stop, seed)
    state = post_production(sampled, stop)
    actor = state.current_player.value
    view = ref.convert_state_field_names(ref.filter_state_for_player(ref.to_json(state), actor))
    hist = histories(sampled, stop)[actor]
    if any(p["color"] != actor and (p["hand"] or p["devCards"]) for p in view["players"]):
        raise ValueError("Rival hand present in projection")
    return ref.Seat(view["board"], "expert").geometry.project(view, actor, hist)


def audit(doc):
    from catanatron.models.actions import generate_playable_actions
    from catanatron.models.enums import ActionPrompt
    from .goal_rproof import finish
    hero = next(p["color"] for p in doc["players"] if p["name"] == "CatanOfflineExpert")
    actor = color(hero)
    roll = 0
    for i, event in enumerate(doc["events"]):
        if event["type"] != "diceRolled":
            continue
        roll += 1
        if event["player"] != hero or doc["events"][i+1]["type"] != "resourcesProduced":
            continue
        game = start(doc, roll, 40742000+roll)
        state = game.state
        state.current_prompt = ActionPrompt.PLAY_TURN
        actions = generate_playable_actions(state)
        points = sf.get_actual_victory_points(state, actor)
        hand = tuple(sf.get_player_freqdeck(state, actor))
        city = fund(CITY, hand, state.resource_freqdeck, rates(state.board, actor), ZERO)
        proof = finish(state, actor, actions, 10-points) if 6 <= points < 10 else None
        yield dict(roll=roll, points=points, hand=hand, relaxed=relaxed(state, actor),
                   city=bool(city), proof=proof.action_type.name if proof else None)


def drafts(doc, samples=32768):
    """Hold the six earlier choices only. Let Normal make the last placement."""
    from .r_elite import complete, funding, project_setup, sample_draws

    hero = color(doc["turnOrder"][1])
    game, _ = next((g, a) for g, a in project_setup(doc) if len(g.state.board.buildings) == 6
                   and a.color == hero and a.action_type == T.BUILD_SETTLEMENT)
    draws = sample_draws(40746000, samples)
    baseline = Sites(hero).decide(game, game.playable_actions)
    for action in game.playable_actions:
        board = complete(game, hero, Sites, action.value)
        yield dict(node=action.value, sites=action == baseline, **funding(board, hero, draws))


def draft_start(doc):
    """Prefix of six settlement/road pairs from the penultimate drafter's view."""
    from .goal_replay import setup

    state, seat, _ = setup(doc)
    if seat != 1:
        raise ValueError("Requires the penultimate drafter")
    moves = []
    for event in doc["events"]:
        if event["type"] == "setupSettlementPlaced":
            move = dict(type="placeInitialSettlement", vertex=event["vertex"])
        elif event["type"] == "setupRoadPlaced":
            move = dict(type="placeInitialRoad", edge=event["vertices"])
        elif event["type"] == "setupResourcesGranted":
            continue
        else:
            raise ValueError("Incomplete opening")
        moves.append((event["player"], move))
        if len(moves) == 12:
            return state, seat, moves
    raise ValueError("Missing prior placements")


def draft_runs(doc, games):
    """Compare production, city and expansion returns on matching future streams."""
    from .goal_arena import Mixed
    from .hexbridge.local import run
    from .hexbridge.position import xyz
    from .r_elite import geometry_for
    from .v2field import field_for

    choices = list(drafts(doc))
    picks = {"sites": next(r["node"] for r in choices if r["sites"]),
             "city": max(choices, key=lambda r: r["24"]["city_and_build"])["node"],
             "expansion": max(choices, key=lambda r: r["24"]["settlement"])["node"]}
    if len(set(picks.values())) != 3:
        raise ValueError("Expected three distinct objectives")
    geo = geometry_for(doc["board"])
    for i in range(games):
        seed = 40747000+i
        row = dict(seed=seed, seat=1, field=("normal", "mixed", "transfer")[i % 3],
                   choices=picks, roll=0)
        for label, node in picks.items():
            state, seat, prefix = draft_start(doc)
            rivals = (None, Mixed, field_for(seed, seat))[i % 3]
            if geo.nodes[xyz(geo.vertices[node])] != node:
                raise ValueError("Vertex mismatch")
            prefix.append((doc["turnOrder"][seat], dict(type="placeInitialSettlement",
                                                       vertex=geo.vertices[node])))
            row[label] = run(seed, "expert", seat, initial=state, prefix=prefix,
                             hero_policy=Sites, rival_policy=rivals, action_limit=6000, matched=True)
        print(json.dumps(row), flush=True)


def runs(doc, games, roll):
    from .goal_arena import Mixed
    from .v2field import field_for
    stop = checkpoint(doc, roll)
    seat = doc["turnOrder"].index(doc["events"][stop-2]["player"])
    turn = start(doc, roll, 40742000+roll).state.num_turns
    for i in range(games):
        seed = 40743000 + (roll - 58)*100 + i
        field = ("normal", "mixed", "transfer")[i % 3]
        rivals = (None, Mixed, field_for(seed, seat))[i % 3]
        row = dict(seed=seed, seat=seat, field=field, roll=roll)
        for label, policy in (("sites", Sites), ("trial", upgrade(turn, 10)), ("wheat", upgrade(turn, 0))):
            row[label] = branch(doc, stop, policy, seed, rivals)
        print(json.dumps(row), flush=True)


def report(path):
    from .r_elite import compare
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if len({r["roll"] for r in rows}) != 1:
        raise ValueError("Separate starting positions")
    for key in (("trial", "wheat") if rows[0]["roll"] else ("city", "expansion")):
        for field in (None, "normal", "mixed", "transfer"):
            group = [dict(r, trial=r[key]) for r in rows if field is None or r["field"] == field]
            if group:
                print(json.dumps(dict(city=key, field=field, **compare(group))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int)
    parser.add_argument("--drafts", action="store_true")
    parser.add_argument("--roll", type=int, choices=(58, 70), default=58)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.report:
        report(args.report)
    elif args.drafts and args.games:
        draft_runs(json.loads(EXAMPLE.read_text()), args.games)
    elif args.drafts:
        for row in drafts(json.loads(EXAMPLE.read_text())):
            print(json.dumps(row))
    elif args.games:
        runs(json.loads(EXAMPLE.read_text()), args.games, args.roll)
    else:
        print(json.dumps(income(json.loads(EXAMPLE.read_text()))))
        for row in audit(json.loads(EXAMPLE.read_text())):
            print(json.dumps(row))
