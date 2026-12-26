"""Compare all four price-ranking cells on 200 cached V2 premium prompts."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from time import perf_counter

import numpy as np

from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import bid, history
from .goal_v2threat import posterior
from .goal_v3adapt import Candidate as Adaptive, Population
from .goal_v3uniform import Candidate as Uniform
from .goal_v3uniformadapt import Candidate as UniformAdaptive
from .hexbridge.position import Geometry, color
from .v2stress import BASE, ROOT, read_trace

ARMS = dict(auctionv22=Champion, v3uniform=Uniform, v3uniformadapt=UniformAdaptive,
            v3adaptpop=Population, v3adapt=Adaptive)


def compare(index, game, hero, events):
    agent = Champion(hero)
    agent.observe_openhex(game, events)
    worlds = posterior(game, hero, agent._hand_memory)
    if not worlds:
        raise ValueError('Missing bidder evidence')
    menu = []

    def capture(state, seat, choices):
        menu.extend(choices)

    bid(game, hero, worlds, True, rank=capture, limit=agent.limit)
    remaining = max(0, 12 - len(history(game.state, hero)))
    shortlist = sorted(menu, reverse=True)[:remaining]
    partial = any(0 < sum(all(h >= n for h, n in zip(cards, terms[5:])) for cards in samples) < len(samples)
                  for _, terms in shortlist for samples in worlds.values())
    # Identical menus and evidence, with the first timed policy rotated per board.
    outputs, elapsed = {}, {}
    names = list(ARMS)
    first = index % len(names)
    for name in names[first:] + names[:first]:
        policy = ARMS[name](hero)
        policy._hand_memory = agent._hand_memory
        policy._messages = events
        start = perf_counter()
        outputs[name] = policy.rank(game.state, hero, menu)
        elapsed[name] = (perf_counter()-start) * 1000
    return dict(index=index, partial=partial, outputs=outputs, elapsed=elapsed)


def archived():
    for i in range(200):
        board, frames, _ = read_trace(ROOT / f'{BASE+i}.jsonl.gz')
        events = []
        for j, frame in enumerate(frames):
            events.extend(frame['delta'])
            view, who = frame['state'], frame['hero']
            site = frame['results']['sites']['move']
            if (view['turnNumber'] < 20 or view['currentPlayer'] != who or view['trades']
                    or site['type'] != 'proposeTrade' or sum(site['offering'].values()) != 1
                    or sum(site['requesting'].values()) != 2):
                continue
            game = Geometry(board).project(view, who, events)
            yield dict(prompt=j, **compare(i, game, color(who), events))
            break
        else:
            raise ValueError(f'No matching archive prompt on board {i}')


def price(terms):
    return (sum(terms[:5]), sum(terms[5:])) if terms else None


def main():
    rows = list(archived())
    if [r['index'] for r in rows] != list(range(200)):
        raise ValueError('Require every board exactly once')
    digest = sha256(json.dumps([(r['index'], r['prompt'], r['outputs']) for r in rows],
                               sort_keys=True).encode()).hexdigest()
    print('decision digest', digest, 'partial support menus', sum(r['partial'] for r in rows))
    for name in ARMS:
        outcomes = Counter(price(r['outputs'][name]) for r in rows)
        times = [r['elapsed'][name] for r in rows]
        print(name, outcomes, 'p50/p95/p99/max ms', np.round(np.percentile(times, [50,95,99,100]), 3))
    for left, right in combinations(ARMS, 2):
        changed = [r for r in rows if r['outputs'][left] != r['outputs'][right]]
        prices = sum(price(r['outputs'][left]) != price(r['outputs'][right]) for r in changed)
        print(left, right, 'changed', len(changed), 'different ratio', prices,
              'without partial support', sum(not r['partial'] for r in changed))


if __name__ == '__main__':
    main()
