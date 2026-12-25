"""Study opening corridors and subsequent resource exchanges in completed games."""
import argparse
from collections import Counter
import json
from pathlib import Path

from catanatron import Game

from catanatron.models.enums import ActionType as T, RESOURCES as ENGINE_RESOURCES

from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.trade_policy import PublicSeat, TradeTable

from .goal_v2sites import Candidate as Sites
from .hexbridge.position import color, xyz
from .hexbridge.replay import BUILD_COSTS
from .r_elite import Normal, features, geometry_for, snake_pairs


RANKED = ("48fa4adb44cb4c4c", "1146ff3a3114422a", "843189652a1348ca",
          "7f327bb4b00c4b2d", "951efdae4ab24319", "5a1305c596994a72")
ROAD_INPUTS = {"wood", "brick"}
RESOURCES = ("wood", "brick", "sheep", "wheat", "ore")


def paired_openings(replay, games):
    """Counterfactual fourth-seat drafts, keeping all earlier placements unchanged."""
    if replay["gameId"] != "843189652a1348ca":
        raise ValueError("Requires the archived fourth-seat case")
    rows = list(snake_pairs(replay))
    legal = [x for x in rows if x["production"]["pips"] >= 17
             and not x["shared"] and x["roads"] == 1]
    def flexibility(row):
        return row["24"]["flexible"]

    picks = {
        "sites": [18, 15],
        "flexible": max(legal, key=flexibility)["nodes"],
        "complete": max((x for x in legal if x["production"]["all_five"]), key=flexibility)["nodes"],
    }

    play_drafts(replay, games, picks, 40737000)


def complete_pair(rows, baseline):
    """Require full coverage, undiluted production and a free one-road exit."""
    origin = next(row for row in rows if row["nodes"] == baseline)
    if origin["production"]["all_five"]:
        return baseline
    eligible = [r for r in rows if not r["shared"] and r["roads"] == 1
                and r["production"]["all_five"]
                and r["production"]["pips"] >= origin["production"]["pips"]]
    if not eligible:
        return baseline
    return max(eligible, key=lambda r: r["24"]["flexible"])["nodes"]


def holdout(folder, games):
    """Use the other fourth-seat drafts through game 15. No future picks inform the rule."""
    from .r_elite import project_setup

    index = 0
    for path in sorted(folder.glob("*.json")):
        replay = json.loads(path.read_text())
        if (not qualifying(replay) or replay["gameId"] == "843189652a1348ca"
                or replay["completedAt"] > "2026-12-24T18:18:45.707497+00:00"):
            continue
        actor = replay["turnOrder"][-1]
        if not any(p["color"] == actor and p["name"] == "CatanOfflineExpert"
                   for p in replay["players"]):
            continue
        initial, _ = next((g, a) for g, a in project_setup(replay) if a.color == color(actor))
        draft = initial.copy()
        baseline = []
        for _ in range(3):
            move = Sites(color(actor)).decide(draft, draft.playable_actions)
            if move.action_type == T.BUILD_SETTLEMENT:
                baseline.append(move.value)
            draft.execute(move)
        alt = complete_pair(list(snake_pairs(replay)), baseline)
        seed = 40741000 + games * index
        index += 1
        if alt == baseline:
            for i in range(games):
                print(json.dumps(dict(game=replay["gameId"], seed=seed+i, seat=3,
                                      choices=dict(sites=baseline, trial=alt))), flush=True)
        else:
            play_drafts(replay, games, dict(sites=baseline, trial=alt), seed)


def play_drafts(replay, games, picks, start):
    from .goal_arena import Mixed
    from .goal_replay import setup
    from .hexbridge.local import run
    from bots.practice import Normal

    class Forced(Sites):
        def decide(self, game, playable_actions):
            state = game.state
            if state.is_initial_build_phase and playable_actions[0].action_type == T.BUILD_SETTLEMENT:
                n = sum(owner == self.color for owner, _ in state.board.buildings.values())
                if label == "sites":
                    choice = super().decide(game, playable_actions)
                    if choice.value != pair[n]:
                        raise ValueError("Unexpected Sites proposal")
                    return choice
                return next(a for a in playable_actions if a.value == pair[n])
            return super().decide(game, playable_actions)

    for i in range(games):
        seed = start + i
        row = dict(game=replay["gameId"], seed=seed, seat=3, field="mixed" if i % 2 else "normal", choices=picks)
        for label, pair in picks.items():
            state, seat, prefix = setup(replay)
            if seat != 3 or len(prefix) != 6:
                raise ValueError("Expected three earlier placements")
            row[label] = run(seed, "expert", seat, hero_policy=Forced, matched=True,
                             rival_policy=Mixed if i % 2 else Normal, action_limit=6000,
                             initial=state, prefix=prefix)
        print(json.dumps(row), flush=True)


def qualifying(replay):
    return (replay["status"] == "completed" and replay["config"]["victoryPoints"] == 10
            and len(replay["players"]) == 4
            and not any(e["type"] == "playerLeft" for e in replay["events"]))


def cohort(folder):
    seen = set()
    for path in sorted((folder / "opponents").glob("*.json")):
        doc = json.loads(path.read_text())
        if (not qualifying(doc) or doc["completedAt"] > "2026-12-24T07:28:30.289145+00:00"
                or doc["gameId"] in seen):
            continue
        seen.add(doc["gameId"])
        yield "public", doc
    for ident in RANKED:
        doc = json.loads((folder / "replays" / f"{ident}.json").read_text())
        if ident in seen or not qualifying(doc):
            raise ValueError(f"Invalid holdout game {ident}")
        yield "ranked", doc


def targets(board, hero):
    """Legal building sites reached now or after placing one more road."""
    nodes = {n for n, (owner, _) in board.buildings.items() if owner == hero}
    for edge, owner in board.roads.items():
        if owner == hero:
            nodes.update(edge)
    starts = nodes - {n for n, (owner, _) in board.buildings.items() if owner != hero}
    sites = nodes & board.board_buildable_ids
    for start in starts:
        for end in board.buildable_subgraph[start]:
            if end in board.board_buildable_ids and board.get_edge_color((start, end)) is None:
                sites.add(end)
    return sites


def corridors(board, seats):
    possible = {c: targets(board, c) for c in seats}
    result = {}
    for c in seats:
        danger = set().union(*(possible[r] for r in seats if r != c))
        safe = {v for v in possible[c] if v not in danger
                and danger.isdisjoint(board.buildable_subgraph[v])}
        result[c] = possible[c], safe
    return result


def site_features(board, hero, sites, safe):
    """Public route options immediately after setup, before any rolls or trades."""
    own = [n for n, (owner, _) in board.buildings.items() if owner == hero]
    if len(own) != 2:
        raise ValueError("Expected a completed opening")
    opening = features(board, own)
    prices = board.get_player_port_resources(hero)
    colors = tuple(dict.fromkeys(c for c, _ in board.buildings.values()))
    seats = tuple(PublicSeat(c, 2, 0) for c in colors)
    rates = dict(zip(ENGINE_RESOURCES, production_rates(board, colors)[hero]))
    land = LandPlan(hero, (0,) * 5, board, TradeTable(seats, hero), rates)
    candidates = {}
    for n in sorted(sites):
        f = features(board, [n])
        ports = {r for r, ends in board.map.port_nodes.items() if n in ends} - prices
        candidates[n] = dict(
            value=36 * land.site(n), pips=f["pips"], safe=n in safe, new=sum(f[r] for r in RESOURCES if not opening[r]),
            port=bool(ports), useful=any(
                r is None or opening[r.lower()] + f[r.lower()] >= 5 for r in ports
            ),
        )
    return dict(opening=opening, candidates=candidates, choices=len(sites), safe=len(safe))


def update_bank(stock, event):
    """Maintain bank inventory from public changes without reconstructing any hand."""
    kind = event["type"]
    if kind in BUILD_COSTS:
        stock.update(BUILD_COSTS[kind])
    elif kind in ("setupResourcesGranted", "yearOfPlentyPlayed"):
        stock.subtract(event["resources"])
    elif kind == "resourcesDiscarded":
        stock.update(event["resources"])
    elif kind == "bankTradeExecuted":
        stock.update(event["offering"])
        stock.subtract(event["requesting"])
    elif kind == "resourcesProduced":
        for cards in event["production"].values():
            stock.subtract(cards)
    if not all(0 <= n <= 19 for n in stock.values()):
        raise ValueError("Bank accounting mismatch")


def bank_cost(give, receive, ports, stock):
    """Minimum cards from this exact payment bundle for the same immediate imports."""
    if any(stock[r] < count for r, count in receive.items()):
        return None
    rates = []
    for resource, count in give.items():
        rate = 2 if resource.upper() in ports else 3 if None in ports else 4
        rates.extend([rate] * (count // rate))
    need = sum(receive.values())
    return sum(sorted(rates)[:need]) if len(rates) >= need else None


def domestic(player, event, ports, stock, active):
    """Summarize each side independently. Only the active player can use the bank."""
    give, receive = event["offering"], event["requesting"]
    if event["partner"] == player:
        give, receive = receive, give
    elif event["player"] != player:
        raise ValueError("Player outside exchange")
    price = bank_cost(give, receive, ports, stock) if active == player else None
    paid, got = sum(give.values()), sum(receive.values())
    return dict(
        own=active == player, paid=paid, got=got, premium=paid > got,
        road=any(receive.get(k, 0) > 0 for k in ROAD_INPUTS),
        cheaper=price is not None and price < paid, equal=price == paid,
    )


def account(hands, event):
    """Update each seat's own ledger. No later action or other hand enters a forecast."""
    kind, actor = event["type"], event.get("player")
    if kind in BUILD_COSTS:
        hands[actor].subtract(BUILD_COSTS[kind])
    elif kind in ("setupResourcesGranted", "yearOfPlentyPlayed"):
        hands[actor].update(event["resources"])
    elif kind == "resourcesDiscarded":
        hands[actor].subtract(event["resources"])
    elif kind == "resourcesProduced":
        for name, cards in event["production"].items():
            hands[name].update(cards)
    elif kind in ("tradeExecuted", "bankTradeExecuted"):
        hands[actor].subtract(event["offering"])
        hands[actor].update(event["requesting"])
        if kind == "tradeExecuted":
            hands[event["partner"]].update(event["offering"])
            hands[event["partner"]].subtract(event["requesting"])
    elif kind == "resourceStolen":
        resource = event["resource"]
        hands[event["target"]][resource] -= 1
        hands[actor][resource] += 1
    elif kind == "monopolyPlayed":
        resource = event["resource"]
        for name, n in event.get("collected", {}).items():
            hands[name][resource] -= n
            hands[actor][resource] += n
    if any(min(hand.values(), default=0) < 0 for hand in hands.values()):
        raise ValueError("Invalid hand ledger")


def route_budget(hand, stock, prices, roads):
    """Calculate imports still missing after selling every spare whole bank lot."""
    lots = deficit = spare = 0
    for r, cost in zip(RESOURCES, (1+roads, 1+roads, 1, 1, 0)):
        balance = hand[r] - cost
        if balance < 0:
            deficit -= balance
        else:
            lots += balance // prices[r]
            spare += balance % prices[r]
    shortage = sum(max(0, cost - hand[r] - stock[r])
                   for r, cost in zip(RESOURCES, (1+roads, 1+roads, 1, 1, 0)))
    gap = max(shortage, deficit - lots)
    return gap, spare


def parity_routes(hand, stock, prices, roads):
    """One-for-one prices that fully fund the route with publicly possible supply."""
    for give in RESOURCES:
        if not hand[give]:
            continue
        for get in RESOURCES:
            if get == give or stock[get] + hand[get] >= 19:
                continue
            after = hand.copy()
            after[give] -= 1
            after[get] += 1
            if route_budget(after, stock, prices, roads)[0] == 0:
                yield give, get


def funding_window(board, owner, hand, stock, event, turn):
    """Track available purchases before voluntary spending, execution or a pass."""
    sites = targets(board, owner)
    if not sites:
        return
    ports = board.get_player_port_resources(owner)
    prices = {r: 2 if r.upper() in ports else 3 if None in ports else 4 for r in RESOURCES}
    roads = int(not board.buildable_node_ids(owner))
    gap, spare = route_budget(hand, stock, prices, roads)
    turn["ready"] |= gap == 0
    turn["near"] |= gap == 1 and spare > 0
    if gap == 1 and spare:
        turn["market"] |= any(parity_routes(hand, stock, prices, roads))
    if gap == 1 and spare and event["type"] == "tradeProposed":
        give, receive = event["offering"], event["requesting"]
        after = hand.copy()
        after.subtract(give)
        after.update(receive)
        if min(after.values()) >= 0 and route_budget(after, stock, prices, roads)[0] == 0:
            turn["bid"] = True
            if sum(give.values()) >= sum(receive.values()):
                turn["parity_or_more"] = True


def audit(replay, limit=24):
    """Freeze route features at setup and each turn start. Keep later labels separate."""
    if not qualifying(replay):
        raise ValueError("Expected a completed four-seat game with no departures")
    geo = geometry_for(replay["board"])
    colors = {p["color"]: color(p["color"]) for p in replay["players"]}
    seats = tuple(colors.values())
    board = Game([Normal(c) for c in seats], seed=71, catan_map=geo.map).state.board
    stock = Counter({r: 19 for r in RESOURCES})
    hands = {c: Counter() for c in colors}
    roles = {p["color"]: p for p in replay["players"]}
    rows = {}
    count = 0
    turn = active = None
    for e in replay["events"]:
        kind, actor = e["type"], e.get("player")
        owner = colors.get(actor)
        if (active and rows[active]["first"] is None
                and (kind == "tradeExecuted" or (active == actor and
                     kind in (*BUILD_COSTS, "tradeProposed", "bankTradeExecuted", "turnEnded")))):
            funding_window(board, colors[active], hands[active], stock, e, turn)
        if kind == "diceRolled":
            count += 1
            if count > limit:
                break
            routes = corridors(board, seats)
            if not rows:
                for name, c in colors.items():
                    p = roles[name]
                    rows[name] = dict(
                        game=replay["gameId"], date=replay["completedAt"], bot=p["name"],
                        seat=p["seat"], won=p["botId"] == replay["winnerBotId"],
                        turns=[], deals=[], first=None, builds=Counter(), bank_fees=0, road_fees=0,
                        **site_features(board, c, *routes[c]),
                    )
            active = actor
            sites, safe = routes[owner]
            turn = dict(roll=count, choices=len(sites), safe=len(safe),
                        before_expansion=rows[actor]["first"] is None, premium=0, road_fees=0,
                        ready=False, near=False, market=False, bid=False, parity_or_more=False,
                        expanded=False)
            rows[actor]["turns"].append(turn)
        elif kind in ("setupSettlementPlaced", "settlementBuilt"):
            node = geo.nodes[xyz(e["vertex"])]
            board.build_settlement(owner, node, kind == "setupSettlementPlaced")
            if kind == "settlementBuilt" and rows[actor]["first"] is None:
                rows[actor]["first"] = dict(node=node, roll=count)
                turn["expanded"] = True
        elif kind in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
            board.build_road(owner, geo.edge({"edge": e["vertices"]}))
        elif kind == "cityBuilt":
            board.build_city(owner, geo.nodes[xyz(e["vertex"])])
        elif kind == "tradeExecuted":
            for name in (actor, e["partner"]):
                ports = board.get_player_port_resources(colors[name])
                trade = domestic(name, e, ports, stock, active)
                rows[name]["deals"].append(dict(roll=count, **trade))
                if trade["premium"] and trade["road"] and trade["own"]:
                    turn["premium"] += 1
        elif kind == "bankTradeExecuted":
            fee = sum(e["offering"].values()) - sum(e["requesting"].values())
            rows[actor]["bank_fees"] += fee
            if any(e["requesting"].get(k, 0) for k in ROAD_INPUTS):
                rows[actor]["road_fees"] += fee
                turn["road_fees"] += fee
        if kind in BUILD_COSTS:
            rows[actor]["builds"][kind] += 1
        if kind == "turnEnded":
            active = None
        update_bank(stock, e)
        account(hands, e)
    if count < limit:
        raise ValueError("Early window incomplete")
    return list(rows.values())


def route_samples(rows):
    """One outcome per first settlement within the setup choice set."""
    import numpy as np

    for row in rows:
        first = row["first"]
        sites = {int(n): site for n, site in row["candidates"].items()}
        if not first or first["node"] not in sites or len(sites) < 2:
            continue
        keys = sorted(sites)
        x = np.array([[sites[k]["pips"]/4, sites[k]["value"]/4, sites[k]["new"]/4,
                       sites[k]["safe"], sites[k]["port"], sites[k]["useful"]]
                      for k in keys], dtype=float)
        yield x, keys.index(first["node"])


def fit_routes(rows):
    """Ridge-regularized conditional logit. Each board belongs to one split."""
    import numpy as np

    public = [r for r in rows if r["group"] == "public"]
    games = sorted({(r["date"], r["game"]) for r in public})
    train = {ident for _, ident in games[:35]}
    samples = list(route_samples([r for r in public if r["game"] in train]))
    test = list(route_samples([r for r in public if r["game"] not in train]))
    if not samples or not test:
        raise ValueError("Need training and holdout choices")
    w = np.zeros(samples[0][0].shape[1])
    for _ in range(20):
        gradient = -w
        curvature = np.eye(len(w))
        for x, y in samples:
            scores = x @ w
            p = np.exp(scores - scores.max())
            p /= p.sum()
            centered = x - p @ x
            gradient += centered[y]
            curvature += (centered.T * p) @ centered
        step = np.linalg.solve(curvature, gradient)
        w += step
        if np.max(np.abs(step)) < 1e-9:
            break

    def score(dataset):
        return dict(n=len(dataset), pips=sum(int(np.argmax(x[:, 0])) == y for x, y in dataset),
                    land=sum(int(np.argmax(x[:, 1])) == y for x, y in dataset),
                    fitted=sum(int(np.argmax(x @ w)) == y for x, y in dataset))

    return dict(weights=w.tolist(), training=score(samples), holdout=score(test),
                ranked=score(list(route_samples([r for r in rows if r["group"] == "ranked"]))))


def route_report(rows):
    """Cluster intervals by complete public game. Hold ranked games apart."""
    import numpy as np

    public = [r for r in rows if r["group"] == "public"]
    games = sorted({r["game"] for r in public})
    labels = ("expanded", "won", "road_premiums", "road_bank_fees")
    totals = np.zeros((len(games), 2, len(labels)+1))
    for row in public:
        premiums = sum(d["own"] and d["road"] and d["premium"] for d in row["deals"])
        totals[games.index(row["game"]), int(bool(row["safe"]))] += (
            bool(row["first"]), row["won"], premiums, row["road_fees"], 1,
        )
    if not len(games) or (totals[:, :, -1].sum(axis=0) == 0).any():
        raise ValueError("Expected both types of route availability")
    rng = np.random.default_rng(38391)
    boot = totals[rng.integers(len(games), size=(10000, len(games)))].sum(axis=1)
    boot = boot[(boot[:, :, -1] > 0).all(axis=1)]
    rates = boot[:, :, :-1] / boot[:, :, -1:]
    delta = rates[:, 0] - rates[:, 1]
    report = dict(
        sites={key: dict(zip((*labels, "seats"), counts)) for key, counts in zip(
            ("exposed", "protected"), totals.sum(axis=0).astype(int).tolist())},
        intervals={k: np.quantile(delta[:, i], [.025, .975]).tolist() for i, k in enumerate(labels)},
    )
    for label, group in (
        ("public", public),
        ("our_seat", [r for r in rows if r["group"] == "ranked" and r["bot"] == "CatanOfflineExpert"]),
        ("other_ranked", [r for r in rows if r["group"] == "ranked" and r["bot"] != "CatanOfflineExpert"]),
    ):
        turns = [t for row in group for t in row["turns"] if t["before_expansion"]]
        deals = [d for row in group for d in row["deals"]]
        report[label] = dict(
            seats=len(group), turns=len(turns), deals=len(deals),
            cheaper=sum(d["cheaper"] for d in deals), equal=sum(d["equal"] for d in deals),
            road_premiums=sum(d["road"] and d["premium"] for d in deals),
            road_fees=sum(row["road_fees"] for row in group),
            **{key: sum(t[key] for t in turns) for key in ("ready", "near", "market", "expanded")},
        )
    return report


def predict_returns(folder):
    """Score forecasts made at the actual first pick, before observing any later picks."""
    import gzip
    from time import perf_counter
    from bots.opening_plan import OpeningDraft, terrain_economy
    from catanatron.models.actions import generate_playable_actions
    from .goal_rcorridor import AlignedDraft, Candidate
    from .hexbridge.position import Geometry

    for path in sorted(folder.glob("[0-9]*.jsonl.gz")):
        with gzip.open(path) as stream:
            header = json.loads(next(stream))
            geo = Geometry(header["board"])
            first = json.loads(next(stream))
            name = first["hero"]
            actor = color(name)
            game = geo.project(first["state"], name, first["delta"])
            actions = generate_playable_actions(game.state)
            game.playable_actions = actions
            expected = geo.nodes[xyz(first["results"]["sites"]["move"]["vertex"])]
            row = dict(header["job"])
            row["first"] = expected
            seats = tuple(PublicSeat(c, 0, 0) for c in game.state.colors)
            for title, policy, draft in (("sites", Sites, OpeningDraft),
                                         ("trial", Candidate, AlignedDraft)):
                terrain_economy.cache_clear()
                start = perf_counter()
                choice = policy(actor).decide(game, actions)
                row[title + "_ms"] = 1000 * (perf_counter()-start)
                if choice not in actions or (title == "sites" and choice.value != expected):
                    raise ValueError("Unexpected first-placement action")
                row[title + "_pick"] = choice.value
                options = draft(game.state.board, actor, seats).return_options(expected)
                row[title] = [int(n) for n, _ in options]
            for line in stream:
                move = json.loads(line)["results"]["sites"]["move"]
                if move["type"] == "placeInitialSettlement":
                    row["observed"] = geo.nodes[xyz(move["vertex"])]
                    break
            else:
                raise ValueError("Missing return pick")
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path(".local/ladder/live2"))
    parser.add_argument("--snake", type=Path)
    parser.add_argument("--holdout", type=Path)
    parser.add_argument("--fit", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--forecast", type=Path)
    parser.add_argument("--games", type=int, default=32)
    args = parser.parse_args()
    if args.report:
        print(json.dumps(route_report(list(map(json.loads, args.report.read_text().splitlines()))), indent=2))
    elif args.forecast:
        predict_returns(args.forecast)
    elif args.fit:
        print(json.dumps(fit_routes(list(map(json.loads, args.fit.read_text().splitlines()))), indent=2))
    elif args.holdout:
        holdout(args.holdout, args.games)
    elif args.snake:
        paired_openings(json.loads(args.snake.read_text()), args.games)
    else:
        for group, replay in cohort(args.folder):
            for row in audit(replay):
                print(json.dumps(dict(group=group, **row)))
