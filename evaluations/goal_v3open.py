"""Isolated Auction V2.2 draft experiment. Charge for expensive surplus exports."""

from functools import lru_cache

from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.trade_policy import PublicSeat, TradeTable
from .goal_auctionv22 import Candidate as Frozen
from .goal_v2land import return_adjustment


def exposure(income, prices):
    """Lost flexibility of income above half the portfolio, versus a 2:1 port."""
    dominant = max(income, key=income.get)
    excess = max(0., income[dominant] - .5 * sum(income.values()))
    return dominant, excess * (1 - 2 / prices[RESOURCES.index(dominant)])


def pair_cost(land, first, second, *, returning):
    board = land.board
    economy = land.draft.economy
    yields = board.map.node_production
    income = {r: yields[first].get(r, 0.) + yields[second].get(r, 0.) for r in RESOURCES}
    prices = tuple(map(min, economy.port_rates[first], economy.port_rates[second]))
    dominant, loss = exposure(income, prices)
    if not returning or loss <= 0:
        return loss
    # Only discount future port access if the actual free road or an available
    # direction from the second settlement opens a short, affordable route.
    draft = land.draft
    index = RESOURCES.index(dominant)
    rebate = 0.
    for roads, sites in enumerate(draft.expansion_routes(second)):
        for n in sites:
            ratio = economy.port_rates[n, index]
            if ratio >= prices[index]:
                continue
            saved = (2 / ratio - 2 / prices[index]) / (1 - 2 / prices[index])
            chance = economy.expansion_chance(first, 12, roads)[second]
            contested = any(n in options for options in draft.rival_expansions)
            rebate = max(rebate, saved * chance * (.5 if contested else 1.))
    return loss * (1 - rebate)


def draft_scores(state, hero, actions):
    seats = tuple(PublicSeat(c, 0, 0) for c in state.colors)
    table = TradeTable(seats, hero, initial=True)
    rates = dict(zip(RESOURCES, production_rates(state.board, state.colors)[hero]))
    land = LandPlan(hero, (0,) * 5, state.board, table, rates)

    if not land.own:
        # Both land.score() and the export check need the same projected picks.
        # The draft and this cache are private to this single setup decision.
        land.draft.return_options = lru_cache(maxsize=54)(land.draft.return_options)

    def tiles(node):
        return tuple(t for t in state.board.map.adjacent_tiles[node] if t.resource)

    for move in actions:
        node = move.value
        original = land.score(move)
        if land.own:
            first = next(iter(land.own))
            original += return_adjustment(tiles(first), tiles(node))
            loss = pair_cost(land, first, node, returning=True)
        else:
            # Repeat the incumbent's projected rival picks. Average the pair
            # adjustment over those scenarios without observing future picks.
            options = land.draft.return_options(node)
            loss = sum(pair_cost(land, node, second, returning=False)
                       for second, _ in options) / max(1, len(options))
        yield move, float(original), float(loss)


class Candidate(Frozen):
    LABEL = "Auction V3 port-aware opening"

    def decide(self, game, playable_actions):
        s = game.state
        if (s.is_initial_build_phase and len(s.colors) == 4 and game.vps_to_win == 10
                and playable_actions[0].action_type == T.BUILD_SETTLEMENT):
            self.last_search = None
            scores = draft_scores(s, self.color, playable_actions)
            return max(scores, key=lambda item: item[1] - item[2])[0]
        return super().decide(game, playable_actions)


def audit():
    """Compare each pick on the actual historical prefix, with no changed replies."""
    import csv
    import json
    from pathlib import Path
    from .r_elite import color, features, project_setup

    root = Path(__file__).resolve().parents[1]
    with (root / "docs/auction_v22_ranked.csv").open() as source:
        for idx, row in enumerate(csv.DictReader(source), 1):
            path = root / ".local/ladder/live22/replays" / (row["game"] + ".json")
            doc = json.loads(path.read_text())
            hero = color(next(p["color"] for p in doc["players"] if p["name"] == "AuctionV22"))
            for game, actual in project_setup(doc):
                if actual.color != hero or actual.action_type != T.BUILD_SETTLEMENT:
                    continue
                scores = list(draft_scores(game.state, hero, game.playable_actions))
                old = max(scores, key=lambda item: item[1])
                new = max(scores, key=lambda item: item[1] - item[2])
                if old[0] != actual:
                    raise AssertionError((idx, actual, old))
                if old != new:
                    homes = [n for n, (c, _) in game.state.board.buildings.items() if c == hero]
                    print('game', idx, 'win', row['won'], 'pick', len(homes)+1,
                          'bank paid', row['bank_paid'])
                    for move, base, cost in (old, new):
                        f = features(game.state.board, homes + [move.value])
                        print('node', move.value, 'base', round(base, 4), 'cost', round(cost, 4),
                              'pips', [f[r.lower()] for r in RESOURCES])


def stress_audit():
    """Check exposure on all 200 cached local boards, including unchanged games."""
    from collections import Counter
    from time import monotonic

    from .hexbridge.position import Geometry, color, xyz
    from .r_valuelearn import DATA
    from .v2stress import BASE, read_trace

    counts = Counter()
    times = []
    for seed in range(BASE, BASE + 200):
        board, frames, summary = read_trace(DATA / f"v2stress/{seed}.jsonl.gz")
        geometry = Geometry(board)
        events = []
        changed = []
        for frame in frames[:4]:
            events.extend(frame["delta"])
            move = frame["results"]["sites"]["move"]
            if move["type"] != "placeInitialSettlement":
                continue
            state = geometry.project(frame["state"], frame["hero"], events).state
            hero = color(frame["hero"])
            actions = [Action(hero, T.BUILD_SETTLEMENT, n) for n in state.board.board_buildable_ids]
            start = monotonic()
            scores = list(draft_scores(state, hero, actions))
            times.append(monotonic() - start)
            old = max(scores, key=lambda item: item[1])
            new = max(scores, key=lambda item: item[1] - item[2])
            if old[0].value != geometry.nodes[xyz(move["vertex"])]:
                raise AssertionError((seed, old, move))
            changed.append(old != new)
        if len(changed) != 2:
            raise AssertionError("Missing opening")
        counts["first"] += changed[0]
        counts["second"] += changed[1]
        counts["either"] += any(changed)
        counts["both"] += all(changed)
        if any(changed):
            counts["seat " + str(summary["seat"])] += 1
    print("local 200", counts, "pick ms p50/p95", [round(sorted(times)[i]*1000, 2) for i in (199,379)])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    audit()
    if args.stress:
        stress_audit()
