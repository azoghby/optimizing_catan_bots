"""Offline response prediction on chronologically held-out elite games."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import log
from pathlib import Path

from .goal_v3adapt import COUNTS, OUTCOMES, probabilities, replies


def score(events):
    """Predict before adding each reply. Reset all seat-specific counts per game."""
    seen, pooled = Counter(), Counter()
    totals = Counter()
    for seat, terms, result in replies(events):
        if terms not in COUNTS:
            continue
        actual = OUTCOMES.index(result)
        totals['responses'] += 1
        totals['familiar' if any(seen[seat, terms, r] for r in OUTCOMES) else 'new'] += 1
        for name, counts in [('population', pooled), ('adaptive', seen)]:
            p = probabilities(seat, terms, counts)
            totals[name, 'log'] -= log(p[actual])
            totals[name, 'brier'] += sum((prediction - (actual == i)) ** 2
                                         for i, prediction in enumerate(p))
            totals[name, 'accept'] += (p[0] - (actual == 0)) ** 2
        seen[seat, terms, result] += 1
    return totals


def prompts():
    """One archived premium bid per board, through the V2.2 shortlist only."""
    from .goal_opposition import bid
    from .goal_v2threat import posterior
    from .goal_v3adapt import Candidate, Champion, Population
    from .hexbridge.position import Geometry, color
    from .v2stress import BASE, ROOT, read_trace

    total = Counter()
    for index in range(200):
        board, frames, _ = read_trace(ROOT / f'{BASE+index}.jsonl.gz')
        events = []
        for f in frames:
            events.extend(f['delta'])
            view, seat = f['state'], f['hero']
            site = f['results']['sites']['move']
            if (view['turnNumber'] < 20 or view['currentPlayer'] != seat
                    or view['trades'] or site['type'] != 'proposeTrade'
                    or sum(site['offering'].values()) != 1 or sum(site['requesting'].values()) != 2):
                continue
            hero = color(seat)
            game = Geometry(board).project(view, seat, events)
            agent = Candidate(hero)
            agent.observe_openhex(game, events)
            worlds = posterior(game, hero, agent._hand_memory)
            total['roots'] += 1
            if not worlds:
                total['missing'] += 1
                break
            actions = []
            for cls in (Champion, Population, Candidate):
                policy = cls(hero)
                policy._hand_memory = agent._hand_memory
                policy._messages = events
                actions.append(bid(game, hero, worlds, True, rank=policy.rank, limit=policy.limit))
            base, pooled, adapted = actions
            total['population_changes'] += base != pooled
            total['adaptive_changes'] += base != adapted
            total['seat_history_changes'] += pooled != adapted
            for name, action in zip(('base', 'population', 'adaptive'), actions):
                if action is not None:
                    total[name, sum(action.value[:5]), sum(action.value[5:])] += 1
            break
    print(total)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=Path('.local/v3/elite'))
    parser.add_argument('--prompts', action='store_true')
    args = parser.parse_args()
    if args.prompts:
        return prompts()
    docs = sorted((json.loads(path.read_text()) for path in args.cache.glob('*.json')),
                  key=lambda d: (d['completedAt'], d['gameId']))
    if len(docs) != 42 or len(set(d['gameId'] for d in docs)) != 42:
        raise ValueError('Expected 42 distinct archived games')
    train, test = docs[:21], docs[21:]
    for group in (train, test):
        print(group[0]['completedAt'], group[-1]['completedAt'],
              sha256('\n'.join(d['gameId'] for d in group).encode()).hexdigest())
    prior = Counter((terms, result) for d in train for _, terms, result in replies(d['events']))
    if {k: tuple(prior[k, r] for r in OUTCOMES) for k in COUNTS} != COUNTS:
        raise ValueError('Frozen training counts differ')
    rows = [score(doc['events']) for doc in test]
    data = sum(rows, Counter())
    print('responses', data['responses'], 'new seat/terms', data['new'])
    for metric in ('log', 'brier', 'accept'):
        values = [round(data[name, metric] / data['responses'], 6)
                  for name in ('population', 'adaptive')]
        print(metric, 'population vs adaptive', values, 'games improved',
              sum(row['adaptive', metric] < row['population', metric] for row in rows))


if __name__ == '__main__':
    main()
