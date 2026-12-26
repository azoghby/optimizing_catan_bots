"""Descriptive comparison of seats sharing a game. No policies or continuations."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import fmean

from .v3_style import HERO, LEADERS, TYPES, collect, digest

LIVE = Path('.local/ladder/live22/replays')
ELITE = Path('.local/v3/elite')


def summarize(rows):
    games = defaultdict(list)
    for row in rows:
        games[row.game].append(row)

    def game_mean(metric):
        return fmean(fmean(metric(r) for r in seats) for seats in games.values())

    return dict(seats=len(rows), games=len(games),
                first=[sum(r.first == i for r in rows) for i in range(4)],
                built=sum(r.growth_turn is not None for r in rows),
                dev_game_pct=round(100 * game_mean(lambda r: r.first == 0), 1),
                built_game_pct=round(100 * game_mean(lambda r: r.growth_turn is not None), 1))


def followup(folder, rows):
    """Classify the second nonroad investment by the same six-turn cutoff."""
    counts = Counter()
    built = 0
    for row in rows:
        if row.group != (1, 1) or row.first != 0:
            continue
        game = json.loads((folder / f'{row.game}.json').read_text())
        seat = next(p['color'] for p in game['players'] if p['botId'] == row.bot)
        purchases = []
        turns = 0
        for e in game['events']:
            if e.get('player') != seat:
                continue
            if e['type'] == 'turnEnded':
                turns += 1
                if turns == 6:
                    break
            elif e['type'] in TYPES:
                purchases.append(e['type'])
        if turns != 6 or purchases[:1] != [TYPES[0]] or len(purchases) != sum(row.totals):
            raise ValueError('Inconsistent six-turn investment history')
        counts[purchases[1] if len(purchases) > 1 else 'none'] += 1
        built += row.growth_turn is not None
    return dict(second=dict(counts), built=built, seats=sum(counts.values()))


def report():
    seats = collect(LIVE, lambda n: n == HERO or n in LEADERS)
    hero = [r for r in seats if r.name == HERO]
    rivals = [r for r in seats if r.name in LEADERS]
    shared = {r.game for r in hero} & {r.game for r in rivals}
    paired = [r for r in hero if r.game in shared]
    others = [r for r in rivals if r.game in shared]
    if not shared or len(paired) != len(shared):
        raise ValueError('Expected one Auction seat per shared game')
    elite = collect(ELITE, lambda n: n in LEADERS)
    if {r.game for r in elite} & {r.game for r in hero}:
        raise ValueError('Overlapping comparison archives')
    print('Shared games and ID digest', digest(paired))
    print('Auction on shared boards', summarize(paired))
    print('Comparison seats on shared boards', summarize(others))
    print('Both pairs, dev first, all Auction games', followup(LIVE, hero))
    print('Both pairs, dev first, separate elite archive', followup(ELITE, elite))


if __name__ == '__main__':
    report()
