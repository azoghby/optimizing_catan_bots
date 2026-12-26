"""Read-only supplier audit of public completed replays. Never used by a policy."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from catanatron import state_functions as sf
from bots.endgame import rates
from bots.land_strategy import ROAD
from bots.player import unseen_development
from bots.v23 import exchange, shortage

from .goal_v3retry import dominated, failures
from .goal_v3trade import projects
from .hexbridge import local
from .hexbridge.position import Geometry, bundle, color, terms
from .r_corridors import account
from .r_position import _restore

GROUPS = ('hexlab-contable-v1', 'hexlab-heuristico-v1')


def inspect(doc, stop, player, previous, new):
    """Rebuild the supplier's observation before the proposal and compare recipes."""
    prefix = doc['events'][:stop]
    roll = next(e for e in reversed(prefix) if e['type'] == 'diceRolled')
    state = _restore(doc, prefix, roll)
    view = local.convert_state_field_names(local.filter_state_for_player(local.to_json(state), player))
    history = [local.convert_event_field_names(local.filter_event_for_player(e, player)) for e in prefix]
    s = Geometry(view['board']).project(view, player, history).state
    c = color(player)
    cards = tuple(sf.get_player_freqdeck(s, c))
    prices = rates(s.board, c)
    menu = tuple(projects(s, c, unseen_development(s, c)))

    def gap(hand):
        gaps = {p.kind: shortage(hand, p.cost, prices, s.resource_freqdeck) for p in menu}
        if sum(owner == c for owner in s.board.roads.values()) < 30 and s.board.buildable_edges(c):
            gaps['road'] = shortage(hand, ROAD, prices, s.resource_freqdeck)
        return gaps

    old, sold = (exchange(cards, price[5:], price[:5]) for price in (previous, new))
    if min(sold) < 0 or any(a < b for a, b in zip(old, sold)):
        raise ValueError('Invalid supplier comparison')
    before, cheaper, after = map(gap, (cards, old, sold))
    return dict(cards=cards, old=old, sold=sold,
                unlocked=[k for k in before if before[k] and not after[k]],
                lost=[k for k in before if not before[k] and after[k]],
                discard_threshold=sum(cards) == 8 and sum(sold) == 7, gaps={
        k: (before[k], cheaper[k], after[k]) for k in before
        if len({before[k], cheaper[k], after[k]}) > 1})


def study(doc, name, counts, details=False):
    players = {p['color']: p['name'] for p in doc['players']}
    actor = next(c for c, n in players.items() if n == name)
    rivals = set(players) - {actor}
    hands = {c: Counter() for c in players}
    events = doc['events']
    offers = {}
    for i, event in enumerate(events):
        kind = event['type']
        tid = event.get('tradeId')
        if kind == 'tradeProposed' and event.get('counterTo') is None and event['player'] == actor:
            new = terms(event)
            previous = next((old for old in failures(events[:i], actor, rivals)
                             if dominated(new, old)), None)
            size = (sum(new[:5]), sum(new[5:]))
            category = 'retry' if previous else str(size)
            eligible = {c for c in rivals if all(a >= b for a, b in zip(bundle(hands[c]), new[5:]))}
            offers[tid] = i, category, eligible, previous, new
            for c in rivals:
                group = players[c] if players[c] in GROUPS else 'others'
                counts[group, category]['offers'] += 1
                counts[group, category]['affordable'] += c in eligible
        if tid in offers and kind in ('tradeAccepted', 'tradeExecuted'):
            start, category, eligible, old, new = offers[tid]
            seat = event['player'] if kind == 'tradeAccepted' else event['partner']
            if seat not in eligible:
                raise ValueError('Unexpected acceptance without stock')
            group = players[seat] if players[seat] in GROUPS else 'others'
            counts[group, category][kind] += 1
            if details and kind == 'tradeExecuted' and category == 'retry':
                print(doc['gameId'], tid, players[seat], inspect(doc, start, seat, old, new))
        account(hands, event)


def main():
    for folder, name in [('live22', 'AuctionV22'), ('live2', 'CatanOfflineExpert')]:
        directory = Path('.local/ladder') / folder / 'replays'
        totals = defaultdict(Counter)
        count = 0
        ledgers = (['auction_v22_ranked'] if folder == 'live22'
                   else ['auction_ranked_games', 'auction_v21_followup'])
        games = []
        for ledger in ledgers:
            with Path(f'docs/{ledger}.csv').open() as source:
                games.extend(row['game'] for row in csv.DictReader(source))
        if len(set(games)) != len(games):
            raise ValueError('Duplicate game ID')
        for game in games:
            doc = json.loads((directory / f'{game}.json').read_text())
            if doc['status'] != 'completed' or any(e['type'] == 'playerLeft' for e in doc['events']):
                continue
            study(doc, name, totals, folder == 'live22')
            count += 1
        print(folder, count, 'games')
        for group in (*GROUPS, 'others'):
            for category in ('(1, 1)', '(1, 2)', 'retry'):
                print(group, category, dict(totals[group, category]))


if __name__ == '__main__':
    main()
