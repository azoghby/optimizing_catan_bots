"""Audit public opening decisions against Auction V2 on the same partial boards."""

import json
from collections import Counter
from math import comb
from pathlib import Path
from statistics import mean

from catanatron import Game
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.models.actions import generate_playable_actions

from browser.engine import Normal
from .goal_v2sites import Candidate as Sites
from .hexbridge.position import Geometry, color, xyz


def cached_games(cache):
    manifest = json.loads((cache / "manifest25.json").read_text())
    for leader in manifest["leaders"]:
        bot = leader["bot_id"]
        for ident in dict.fromkeys(manifest["games"][bot]):
            replay = json.loads((cache / f"{ident}.json").read_text())
            if (replay["status"] != "completed" or len(replay["players"]) != 4
                    or replay["config"]["victoryPoints"] != 10
                    or any(e["type"] == "playerLeft" for e in replay["events"])):
                continue
            seat = next(p for p in replay["players"] if p["botId"] == bot)
            yield replay, seat


def geometry_for(board):
    return Geometry({
        "tiles": [dict(t, hex=t["location"]) for t in board["tiles"]],
        "ports": [dict(p, edge=p["vertices"]) for p in board["ports"]],
    })


def project_setup(replay):
    geometry = geometry_for(replay["board"])
    order = tuple(map(color, replay["turnOrder"]))
    game = Game([Normal(c) for c in order], seed=71, catan_map=geometry.map)
    state = game.state
    state.colors = order
    state.players = [Normal(c) for c in order]
    state.color_to_index = {c: i for i, c in enumerate(order)}
    game.playable_actions = generate_playable_actions(state)
    for event in replay["events"]:
        if not state.is_initial_build_phase:
            return
        if event["type"] == "setupSettlementPlaced":
            value = geometry.nodes[xyz(event["vertex"])]
        elif event["type"] == "setupRoadPlaced":
            value = geometry.edge({"edge": event["vertices"]})
        else:
            continue
        action = next(a for a in game.playable_actions
                      if a.value == value and a.color == color(event["player"]))
        yield game, action
        game.execute(action)


def features(board, nodes):
    tiles = [t for n in nodes for t in board.map.adjacent_tiles[n] if t.resource]
    pips = Counter()
    for t in tiles:
        pips[t.resource.lower()] += 6 - abs(7 - t.number)
    ports = {r for r, ends in board.map.port_nodes.items() if ends.intersection(nodes)}
    return dict(
        **{r.lower(): pips[r.lower()] for r in RESOURCES},
        pips=sum(pips.values()), distinct=len(pips), numbers=len({t.number for t in tiles}),
        port=int(bool(ports)), startups=sum(bool(t.resource) for t in board.map.adjacent_tiles[nodes[-1]]),
        paired=min(pips["wood"], pips["brick"]),
        city=min(pips["ore"] * 2/3, pips["wheat"]),
        all_five=int(len(pips) == 5),
    )


def early_play(replay, hero, horizon=24):
    """Describe realized production investments and direct exchanges at a fixed roll."""
    rolls = 0
    counts = Counter()
    imported = Counter()
    exported = Counter()
    for event in replay["events"]:
        kind = event["type"]
        if kind == "diceRolled":
            rolls += 1
            if rolls > horizon:
                break
        if kind == "tradeExecuted" and hero in (event["player"], event["partner"]):
            give, receive = event["offering"], event["requesting"]
            if event["partner"] == hero:
                give, receive = receive, give
            imported.update(receive)
            exported.update(give)
            counts["deals"] += 1
        if event.get("player") == hero:
            counts[kind] += 1
    return dict(
        settlements=counts["settlementBuilt"], cities=counts["cityBuilt"],
        roads=counts["roadBuilt"], devs=counts["devCardBought"], deals=counts["deals"],
        bank=counts["bankTradeExecuted"], received=imported, paid=exported,
        reached=rolls >= horizon,
    )


def analyze(replay, seat):
    from .goal_relite import Candidate

    hero = color(seat["color"])
    row = dict(game=replay["gameId"], bot=seat["name"], won=seat["botId"] == replay["winnerBotId"])
    row["early"] = early_play(replay, seat["color"])
    own = []
    for game, action in project_setup(replay):
        if action.color != hero or action.action_type != T.BUILD_SETTLEMENT:
            continue
        sites = Sites(hero).decide(game, game.playable_actions)
        board = game.state.board
        key = "first" if not own else "second"
        row[key] = {"elite": features(board, own + [action.value]),
                    "sites": features(board, own + [sites.value]), "same": sites == action}
        if not own:
            trial = Candidate(hero).decide(game, game.playable_actions)
            row[key].update(trial=features(board, [trial.value]), changed=trial != sites,
                            trial_same=trial == action)
        own.append(action.value)
    return row


def distance_to_site(board, hero):
    """Minimum extra roads to a free site with no further rival builds."""
    from collections import deque

    sources = {n for n, (owner, _) in board.buildings.items() if owner == hero}
    for edge, owner in board.roads.items():
        if owner == hero:
            sources.update(edge)
    closed = {n for n, (owner, _) in board.buildings.items() if owner != hero}
    queue = deque((n, 0) for n in sorted(sources - closed))
    seen = sources | closed
    while queue:
        node, depth = queue.popleft()
        if node in board.board_buildable_ids:
            return depth
        for target in board.buildable_subgraph[node]:
            if target not in seen and board.get_edge_color((node, target)) is None:
                queue.append((target, depth+1))
                seen.add(target)
    return None


def affordable(hand, price, cost):
    """Whole bank lots can cover deficits only after reserving the chosen recipe."""
    import numpy as np

    balance = hand - np.array(cost)
    return (np.maximum(balance, 0) // price).sum(axis=-1) >= np.maximum(-balance, 0).sum(axis=-1)


def funding(board, hero, draws):
    """Gross first-build resources in the opening position under common fair rolls."""
    import numpy as np

    nodes = [n for n, (owner, _) in board.buildings.items() if owner == hero]
    if len(nodes) != 2:
        raise ValueError("Expected a completed draft")
    ports = board.get_player_port_resources(hero)
    prices = np.array([2 if r in ports else 3 if None in ports else 4 for r in RESOURCES])
    payouts = np.zeros((13, 5), dtype=np.int16)
    initial = np.zeros(5, dtype=np.int16)
    for n in nodes:
        for tile in board.map.adjacent_tiles[n]:
            if tile.resource:
                r = RESOURCES.index(tile.resource)
                payouts[tile.number, r] += 1
                initial[r] += n == nodes[-1]
    roads = distance_to_site(board, hero)
    out = dict(nodes=nodes, roads=roads, prices=prices.tolist(), initial=initial.tolist(),
               production=features(board, nodes))
    for horizon, rolls in draws.items():
        hand = initial + rolls @ payouts
        city = affordable(hand, prices, (0, 0, 0, 2, 3))
        dev = affordable(hand, prices, (0, 0, 1, 1, 1))
        house = np.zeros(len(hand), dtype=bool)
        if roads is not None:
            house = affordable(hand, prices, (1+roads, 1+roads, 1, 1, 0))
        twin_city = affordable(hand, prices, (0, 0, 0, 4, 6))
        mixed = np.zeros(len(hand), dtype=bool)
        if roads is not None:
            mixed = affordable(hand, prices, (1+roads, 1+roads, 1, 3, 3))
        out[horizon] = dict(city=float(city.mean()), settlement=float(house.mean()),
                            either=float((city | house).mean()), flexible=float((city & house).mean()),
                            dev=float(dev.mean()),
                            both=float(mixed.mean()), cities=float(twin_city.mean()),
                            city_and_build=float((mixed | twin_city).mean()))
    return out


def complete(game, hero, policy, override=None):
    """Branch before the contested pick and redraft all later actions legally."""
    draft = game.copy()
    while draft.state.is_initial_build_phase:
        actor = draft.state.current_color()
        if override is not None:
            pick = next(a for a in draft.playable_actions
                        if a.color == hero and a.action_type == T.BUILD_SETTLEMENT
                        and a.value == override)
            override = None
        else:
            bot = (policy if actor == hero else Normal)(actor)
            pick = bot.decide(draft, draft.playable_actions)
        draft.execute(pick)
    return draft.state.board


def sample_draws(seed, samples):
    import numpy as np

    rng = np.random.default_rng(seed)
    dice = rng.integers(1, 7, size=(samples, 24, 2)).sum(axis=-1)
    return {str(h): np.stack([(dice[:, :h] == n).sum(axis=1) for n in range(13)],
                             axis=1).astype(np.int16) for h in (12, 24)}


def case_study(replay, samples=32768):
    """Inspect both choices in one completed public game, without reusing later moves."""
    from .goal_relite import Candidate

    if replay["status"] != "completed":
        raise ValueError("Use a completed game")
    hero = color(next(p["color"] for p in replay["players"] if p["name"] == "CatanOfflineExpert"))
    geometry = geometry_for(replay["board"])
    draws = sample_draws(801891, samples)
    out = {"game": replay["gameId"], "samples": samples}
    for game, move in project_setup(replay):
        if move.color != hero or move.action_type != T.BUILD_SETTLEMENT:
            continue
        key = "first" if "first" not in out else "second"
        sites = Sites(hero).decide(game, game.playable_actions)
        trial = Candidate(hero).decide(game, game.playable_actions)
        result = dict(observed=move.value, sites=sites.value, trial=trial.value,
                      legal=len(game.playable_actions))
        for label, choice in (("sites", sites), ("trial", trial)):
            result[label + "_xyz"] = xyz(geometry.vertices[choice.value])
        if key == "first":
            for label, policy in (("sites", Sites), ("trial", Candidate)):
                board = complete(game, hero, policy)
                result[label + "_redraft"] = funding(board, hero, draws)
        else:
            if len(game.state.board.buildings) != 7:
                raise ValueError("This return comparison requires the final pick")
            options = {}
            for a in game.playable_actions:
                board = complete(game, hero, Sites, a.value)
                options[a.value] = dict(xyz=xyz(geometry.vertices[a.value]),
                                        **funding(board, hero, draws))
            result["options"] = options
        out[key] = result
    if "second" not in out:
        raise ValueError("Missing return pick")
    return out


def snake_pairs(replay, samples=2048):
    """Enumerate the fourth player's ordered sites. Give Sites both free roads."""
    if replay["status"] != "completed":
        raise ValueError("Use a completed game")
    hero = next(p["color"] for p in replay["players"] if p["name"] == "CatanOfflineExpert")
    if replay["turnOrder"][-1] != hero:
        raise ValueError("Requires the last drafter")
    actor = color(hero)
    geo = geometry_for(replay["board"])
    draws = sample_draws(892710, samples)
    game, _ = next((g, a) for g, a in project_setup(replay) if a.color == actor)
    for first in game.playable_actions:
        draft = game.copy()
        draft.execute(first)
        draft.execute(Sites(actor).decide(draft, draft.playable_actions))
        for second in draft.playable_actions:
            if second.color != actor or second.action_type != T.BUILD_SETTLEMENT:
                raise ValueError("Unexpected intervening choice")
            pair = draft.copy()
            pair.execute(second)
            pair.execute(Sites(actor).decide(pair, pair.playable_actions))
            board = pair.state.board
            tiles = board.map.adjacent_tiles
            shared = set(tiles[first.value]).intersection(tiles[second.value])
            yield dict(vertices=[geo.vertices[first.value], geo.vertices[second.value]],
                       shared=sum(6-abs(7-t.number) for t in shared if t.resource),
                       **funding(board, actor, draws))


def before_last(replay):
    """Replay only the public placements before our final settlement."""
    from .goal_replay import setup

    state, seat, prefix = setup(replay)
    if seat != 0:
        raise ValueError("Expected the first drafter to place the final settlement")
    for event in replay["events"]:
        actor = event["player"]
        if event["type"] == "setupSettlementPlaced":
            move = dict(type="placeInitialSettlement", vertex=event["vertex"])
        elif event["type"] == "setupRoadPlaced":
            move = dict(type="placeInitialRoad", edge=event["vertices"])
        elif event["type"] == "setupResourcesGranted":
            continue
        else:
            raise ValueError("Incomplete setup")
        prefix.append((actor, move))
        if len(prefix) == 14:
            return state, seat, prefix
    raise ValueError("Missing setup prefix")


def branches(path, games):
    """Compare legal return choices in matched full games on the observed board."""
    from .goal_arena import Mixed
    from .hexbridge.local import run
    from bots.practice import Normal as Rival

    replay = json.loads(path.read_text())
    study = case_study(replay)["second"]
    options = study["options"]
    viable = [n for n, v in options.items() if v["24"]["settlement"] >= .50]
    if not viable:
        raise ValueError("No accessible expansion option")
    choices = {
        "sites": study["observed"],
        "expansion": max(options, key=lambda n: options[n]["24"]["settlement"]),
        "balanced": max(viable, key=lambda n: options[n]["12"]["city"]),
    }
    if study["observed"] != study["sites"] or len(set(choices.values())) != 3:
        raise ValueError("Expected three distinct return choices and a reproduced Sites decision")
    for i in range(games):
        seed = 40735000 + i
        field = "mixed" if i % 2 else "normal"
        row = dict(seed=seed, field=field, choices=choices)
        for label, node in choices.items():
            state, seat, prefix = before_last(replay)
            vertex = dict(zip("xyz", options[node]["xyz"]))
            move = dict(type="placeInitialSettlement", vertex=vertex)
            prefix.append((replay["turnOrder"][seat], move))
            row[label] = run(seed, "expert", seat, hero_policy=Sites,
                             rival_policy=Mixed if i % 2 else Rival, matched=True,
                             initial=state, prefix=prefix, action_limit=6000)
        print(json.dumps(row), flush=True)


def replayed_returns(folder):
    """Yield the historical prompt before each stress-board hero's second placement."""
    import gzip

    for path in sorted(folder.glob("[0-9]*.jsonl.gz")):
        with gzip.open(path) as stream:
            record = json.loads(next(stream))
            geometry = Geometry(record["board"])
            events = []
            for line in stream:
                frame = json.loads(line)
                events.extend(frame["delta"])
                action = frame["results"]["sites"]["move"]
                if action["type"] != "placeInitialSettlement":
                    continue
                hero = frame["hero"]
                if any(e["type"] == "setupSettlementPlaced" and e["player"] == hero
                       for e in events):
                    game = geometry.project(frame["state"], hero, events)
                    game.playable_actions = generate_playable_actions(game.state)
                    expected = geometry.nodes[xyz(action["vertex"])]
                    yield record["job"], game, color(hero), expected
                    break
            else:
                raise ValueError("Missing recorded second pick")


def port_audit(folder):
    """Validate economic forecasts on independent dice after legal draft completion."""
    from time import perf_counter
    from .goal_rport import Candidate

    draws = sample_draws(337915, 8192)
    for job, game, hero, expected in replayed_returns(folder):
        data = dict(job)
        choices = {}
        for label, bot in (("sites", Sites), ("trial", Candidate)):
            start = perf_counter()
            action = bot(hero).decide(game, game.playable_actions)
            data[label + "_ms"] = (perf_counter() - start) * 1000
            if action not in game.playable_actions:
                raise ValueError("Illegal return choice")
            choices[label] = action.value
        if expected != choices["sites"]:
            raise ValueError("Baseline differs from recorded Sites action")
        if choices["sites"] != choices["trial"]:
            for label, node in choices.items():
                board = complete(game, hero, Sites, node)
                data[label] = funding(board, hero, draws)
        data["choices"] = choices
        print(json.dumps(data), flush=True)


def historical_funding(folder):
    """Pair pre-roll funding with actual early purchases and winner on archived boards."""
    import gzip

    draws = sample_draws(975423, 4096)
    for path in sorted(folder.glob("[0-9]*.jsonl.gz")):
        with gzip.open(path) as stream:
            header = json.loads(next(stream))
            events = []
            for line in stream:
                frame = json.loads(line)
                if "summary" in frame:
                    break
                events.extend(frame["delta"])
            else:
                raise ValueError("Missing completion record")
        summary = frame["summary"]
        geometry = Geometry(header["board"])
        setup = [e for e in events if e["type"] in ("setupSettlementPlaced", "setupRoadPlaced")]
        seats = [e["player"] for e in setup if e["type"] == "setupSettlementPlaced"][:4]
        if len(setup) != 16 or len(set(seats)) != 4:
            raise ValueError("Incomplete draft")
        game = Game([Normal(color(c)) for c in seats], seed=71, catan_map=geometry.map)
        geometry.history(game.state, setup)
        for index, name in enumerate(seats):
            economic = funding(game.state.board, color(name), draws)
            early = early_play({"events": events}, name)
            print(json.dumps(dict(seed=summary["seed"], field=summary["field"], seat=index,
                                  hero=name == summary["hero"], won=name == summary["winner"],
                                  early=early, **economic)), flush=True)


def screen(seed, games, field, port=False, aligned=False):
    """Run full continuations only if the experimental settlement pick differed.

    Both variants differ from Sites at exactly one decision per game. If that
    action matches, subsequent policies coincide and win difference is zero.
    """
    from .goal_arena import Mixed
    if port and aligned:
        raise ValueError("Choose one experimental pick")
    if aligned:
        from .goal_rcorridor import Candidate
    elif port:
        from .goal_rport import Candidate
    else:
        from .goal_relite import Candidate
    from .hexbridge.local import run
    from bots.practice import Normal as Rival

    class NoChange(Exception):
        pass

    class Compared(Candidate):
        def decide(self, game, playable_actions):
            a = super().decide(game, playable_actions)
            if (game.state.is_initial_build_phase and a.action_type == T.BUILD_SETTLEMENT
                    and (len(game.state.board.buildings) >= 4) == port):
                b = Sites(self.color).decide(game, playable_actions)
                if a == b:
                    raise NoChange
            return a

    for i in range(games):
        seat = i % 4
        kind = ("normal", "mixed")[i // 4 % 2] if field == "vary" else field
        if kind == "transfer":
            from .v2field import field_for
            rival = field_for(seed + i, seat)
        else:
            rival = {"normal": Rival, "mixed": Mixed}[kind]
        opts = dict(rival_policy=rival, matched=True, action_limit=6000)
        row = dict(seed=seed+i, seat=seat, field=kind)
        if port or aligned:
            row["policy"] = "rport" if port else "rcorridor"
        try:
            row["trial"] = run(seed+i, "expert", seat, hero_policy=Compared, **opts)
        except NoChange:
            pass
        else:
            row["sites"] = run(seed+i, "expert", seat, hero_policy=Sites, **opts)
        print(json.dumps(row), flush=True)


def compare(rows):
    """All scheduled seats form the denominator. Compare complete divergent pairs."""
    if not rows or len({r["seed"] for r in rows}) != len(rows):
        raise ValueError("Expected distinct screen seeds")
    if len({r.get("policy", "relite") for r in rows}) != 1:
        raise ValueError("Mixed candidates in the same screen")
    changed = []
    for row in rows:
        if "trial" not in row and "sites" not in row:
            continue
        for key in ("trial", "sites"):
            arm = row.get(key)
            if (not arm or not arm["matched"] or arm["seed"] != row["seed"]
                    or arm["seat"] != row["seat"] or arm["hero"] != row["trial"]["hero"]):
                raise ValueError("Missing or inconsistent matched result")
        changed.append(row)

    def wins(arm):
        return int(arm["hero"] == arm["winner"])

    changes = Counter(wins(row["trial"]) - wins(row["sites"]) for row in changed)
    flips = changes[1] + changes[-1]
    tail = sum(comb(flips, k) for k in range(min(changes[1], changes[-1])+1))
    result = dict(scheduled=len(rows), changed=len(changed), gains=changes[1], losses=changes[-1],
                  delta_pp=100 * (changes[1] - changes[-1]) / len(rows),
                  exact_p=min(1., 2 * tail / 2**flips))
    for key in ("sites", "trial"):
        arms = [r[key] for r in changed]
        if not arms:
            continue
        result[key] = dict(wins=sum(map(wins, arms)), max_ms=max(a["hero_max_ms"] for a in arms),
                           mean_p95_ms=mean(a["hero_p95_ms"] for a in arms),
                           **{move: sum(a["hero_moves"].get(move, 0) for a in arms)
                              for move in ("buildSettlement", "buildCity", "buildRoad",
                                           "buyDevCard", "confirmTrade", "proposeTrade")})
    return result


def summarize(rows):
    """Summarize cached decisions by outcome, policy and actual paired production."""
    if not rows or len({row["game"] for row in rows}) != len(rows):
        raise ValueError("Expected one leader per distinct completed game")
    if not all(row["early"]["reached"] for row in rows):
        raise ValueError("A game ended before the early play window")
    result = {}
    groups = {"all": rows, "wins": [r for r in rows if r["won"]],
              "losses": [r for r in rows if not r["won"]]}
    groups.update({name: [r for r in rows if r["bot"] == name]
                   for name in sorted({r["bot"] for r in rows})})
    for label, games in groups.items():
        if not games:
            continue
        result[label] = dict(n=len(games), wins=sum(r["won"] for r in games))
        for key in ("first", "second"):
            picks = [g[key] for g in games]
            data = {"matches": sum(p["same"] for p in picks)}
            if key == "first":
                data.update(changes=sum(p["changed"] for p in picks),
                            trial_matches=sum(p["trial_same"] for p in picks))
            for policy in ("elite", "sites", "trial") if key == "first" else ("elite", "sites"):
                data[policy] = {k: round(mean(p[policy][k] for p in picks), 3)
                                for k in picks[0][policy]}
            result[label][key] = data
    for key in ("first", "second"):
        for paired in (False, True):
            games = [g for g in rows if bool(g[key]["elite"]["paired"]) == paired]
            result[f"{key}_paired_{paired}"] = dict(
                games=len(games), wins=sum(g["won"] for g in games),
                expanded=sum(g["early"]["settlements"] > 0 for g in games),
                cities=sum(g["early"]["cities"] for g in games),
                devs=sum(g["early"]["devs"] for g in games),
            )
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--seed", type=int)
    mode.add_argument("--case", type=Path)
    mode.add_argument("--snake", type=Path)
    mode.add_argument("--port-audit", type=Path)
    mode.add_argument("--history", type=Path)
    mode.add_argument("--branches", type=Path)
    mode.add_argument("--report", type=Path)
    mode.add_argument("--summary", type=Path)
    parser.add_argument("--games", type=int, default=480)
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument("--port", action="store_true", help="Screen the return pick instead")
    experiment.add_argument("--aligned", action="store_true", help="Screen aligned return forecasts")
    parser.add_argument("--field", choices=["vary", "normal", "mixed", "transfer"], default="vary")
    args = parser.parse_args()
    if args.snake:
        for pair in snake_pairs(json.loads(args.snake.read_text())):
            print(json.dumps(pair))
    elif args.history:
        historical_funding(args.history)
    elif args.port_audit:
        port_audit(args.port_audit)
    elif args.branches:
        branches(args.branches, args.games)
    elif args.case:
        print(json.dumps(case_study(json.loads(args.case.read_text())), indent=2))
    elif args.report:
        rows = list(map(json.loads, args.report.read_text().splitlines()))
        print(json.dumps(compare(rows), indent=2))
    elif args.summary:
        rows = list(map(json.loads, args.summary.read_text().splitlines()))
        print(json.dumps(summarize(rows), indent=2))
    elif args.seed is None:
        for replay, seat in cached_games(Path(".local/openhex/competition")):
            print(json.dumps(analyze(replay, seat)), flush=True)
    else:
        screen(args.seed, args.games, args.field, args.port, args.aligned)
