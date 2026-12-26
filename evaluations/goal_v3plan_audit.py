"""Reconstruct filtered turn ends. No changed move or outcome enters any forecast."""
import csv
import json
from collections import Counter
from pathlib import Path
from time import monotonic

from catanatron.models.actions import maritime_trade_possibilities
from catanatron.models.enums import RESOURCES
from bots.endgame import rates
from bots.land_strategy import CITY
from bots.v23 import exchange, shortage
from .goal_rfund import production
from .goal_v3plan import forecast, outcomes, projects, reserve
from .hexbridge.position import bundle, color
from .r_valuelearn import Ledger


def games():
    root = Path(__file__).resolve().parents[1]
    with (root / "docs/auction_v22_ranked.csv").open() as source:
        for idx, row in enumerate(csv.DictReader(source), 1):
            path = root / ".local/ladder/live22/replays" / (row["game"] + ".json")
            yield idx, json.loads(path.read_text())


def audit():
    from .hexbridge import local

    stats = Counter()
    elapsed = []
    for idx, doc in games():
        actor = next(p["color"] for p in doc["players"] if p["name"] == "AuctionV22")
        order = doc["turnOrder"]
        board = local.convert_state_field_names({"board": doc["board"]})["board"]
        view = Ledger(board, order, actor)
        hero = color(actor)
        roll, remaining, spent = 0, 25, False
        for raw in doc["events"]:
            e = local.convert_event_field_names(local.filter_event_for_player(raw, actor))
            k = e["type"]
            if k == "diceRolled":
                roll += 1
                spent = False
            if k == "devCardBought":
                remaining -= 1
            if k == "bankTradeExecuted":
                spent = True
            if idx == 13 and k == "tradeExecuted" and e["tradeId"] in (260, 261):
                state = view.snapshot()
                prices = rates(state.board, hero)
                before = bundle(view.hand)
                if e['partner'] != actor:
                    raise ValueError('Expected our seat to supply the requested resources')
                after = exchange(before, bundle(e["requesting"]), bundle(e["offering"]))
                for hand in (before, after):
                    distribution = outcomes(production(state.board, hero), hand,
                                            state.resource_freqdeck, 7, rolls=1)
                    two = tuple(2 * n for n in CITY)
                    mass = sum(w for (h, b), w in distribution.items() if not shortage(h, two, prices, b))
                    print('game 13', e['tradeId'], hand, 'two cities mass / 36', mass, 'deck', remaining)
            if k == 'turnEnded' and e['player'] == actor:
                stats['turns'] += 1
                if not spent and sum(view.hand.values()) >= 7:
                    stats['high hand without prior bank'] += 1
                    state = view.snapshot()
                    state.current_turn_index = order.index(actor)
                    state.is_initial_build_phase = False
                    state.discard_limit = 7
                    state.action_records = []
                    state.development_listdeck = [None] * remaining
                    actions = maritime_trade_possibilities(state, hero)
                    started = monotonic()
                    move = reserve(state, hero, actions, float('inf'))
                    elapsed.append(monotonic() - started)
                    if move:
                        stats['changes'] += 1
                        hand, stock = bundle(view.hand), state.resource_freqdeck
                        law = production(state.board, hero)
                        costs = tuple(projects(state, hero))
                        prices = rates(state.board, hero)
                        give = tuple(move.value[:4].count(r) for r in RESOURCES)
                        take = tuple(int(r == move.value[-1]) for r in RESOURCES)
                        old = forecast(law, hand, stock, 7, prices, costs)
                        new = forecast(law, exchange(hand, give, take),
                                       exchange(stock, take, give), 7, prices, costs)
                        print(idx, roll, hand, move.value, 'safe', round(old.safe, 3),
                              round(new.safe, 3), 'ready', round(old.ready, 3),
                              round(new.ready, 3), 'build', round(old.building, 3),
                              round(new.building, 3))
            view.apply(e)
    print(stats, 'slowest ms', round(1000*max(elapsed), 2))


if __name__ == "__main__":
    audit()
