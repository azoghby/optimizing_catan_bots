"""Disjoint retrospective market audit. Never submit actions or play games."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .goal_inference import _replay
from .goal_v3adapt import replies
from .goal_v3market import PREMIUM, exception
from .goal_v3retry import dominated, failures
from .hexbridge.position import color, terms


def records(diagnostic=False):
    folders = (['ladder/live22/replays'] if diagnostic else
               ['openhex/competition', 'ladder/live2/opponents', 'ladder/live2/leader'])
    excluded = set() if diagnostic else {
        p.stem for src in ('v3/elite', 'ladder/live2/replays', 'ladder/live22/replays')
        for p in (Path('.local') / src).glob('*.json')}
    for folder in folders:
        for path in sorted((Path('.local') / folder).glob('*.json')):
            if len(path.stem) != 16 or path.stem in excluded:
                continue
            doc = json.loads(path.read_text())
            if (doc['status'] != 'completed' or len(doc['players']) != 4
                    or any(e['type'] == 'playerLeft' for e in doc['events'])):
                continue
            if doc['gameId'] != path.stem:
                raise ValueError('Mismatched public game ID')
            excluded.add(doc['gameId'])
            yield doc


def samples(prefix, order, actor):
    """Replicate the public hand inference. Only those involved see theft identities."""
    from .goal_inference import _sample, WORLD_COUNT
    from .hexbridge import local
    filtered = [local.convert_event_field_names(local.filter_event_for_player(e, actor))
                for e in prefix]
    offsets = {c: 5 * i for i, c in enumerate(order)}
    weights = _replay(filtered, offsets, actor)
    if not weights:
        return {}
    worlds = tuple(weights if len(weights) == 1 else _sample(weights, WORLD_COUNT))
    return {color(c): [w[i:i+5] for w in worlds] for c, i in offsets.items() if c != actor}


def inspect(doc, diagnostic=False):
    """Freeze each exception at proposal time, only then attach later outcomes."""
    order = doc['turnOrder']
    events = doc['events']
    source = (next(p['color'] for p in doc['players'] if p['name'] == 'AuctionV22')
              if diagnostic else None)
    flags, linked = {}, {}
    for i, event in enumerate(events):
        if event['type'] != 'tradeProposed':
            continue
        tid = event['tradeId']
        if event.get('counterTo') is not None:
            linked[tid] = event['counterTo']
            continue
        actor = event['player']
        if source and actor != source:
            continue
        price = terms(event)
        if (sum(price[:5]), sum(price[5:])) != PREMIUM:
            continue
        prefix = events[:i]
        if not any(dominated(price, old) for old in failures(prefix, actor, set(order) - {actor})):
            continue
        prior = Counter(replies(prefix))
        worlds = samples(prefix, order, actor)
        status = ('fallback' if not worlds else 'retain' if exception(price, worlds, prior) else 'drop')
        flags[tid] = dict(status=status, accepted=False, direct=False, counter=False,
                          counter_close=False, net=0)
    for event in events:
        kind, tid = event['type'], event.get('tradeId')
        if tid in flags:
            if kind == 'tradeAccepted':
                flags[tid]['accepted'] = True
            if kind == 'tradeExecuted':
                flags[tid]['direct'] = True
                flags[tid]['net'] += 1
        if linked.get(tid) in flags:
            row = flags[linked[tid]]
            if kind == 'tradeProposed':
                row['counter'] = True
            if kind == 'tradeExecuted':
                row['counter_close'] = True
                # A counter is priced from the other seat's perspective.
                row['net'] += sum(event['offering'].values()) - sum(event['requesting'].values())
    return flags


def benchmark():
    """Measure the rank hook alone on held-back stress prompts."""
    from time import perf_counter
    import numpy as np
    from .goal_auctionv22 import Candidate as Champion
    from .goal_opposition import bid
    from .goal_v2threat import posterior
    from .goal_v3adapt import Candidate as Adaptive
    from .goal_v3market import Candidate
    from .goal_v3retry import Candidate as Retry
    from .hexbridge.position import Geometry
    from .v2stress import BASE, ROOT, read_trace

    policies = (Champion, Retry, Adaptive, Candidate)
    elapsed = {cls: [] for cls in policies}
    outcomes = {cls: Counter() for cls in policies}
    for index in range(30, 60):
        board, frames, _ = read_trace(ROOT / f'{BASE+index}.jsonl.gz')
        geometry = Geometry(board)
        events = []
        taken = 0
        for f in frames:
            events.extend(f['delta'])
            view, actor = f['state'], f['hero']
            move = f['results']['sites']['move']
            if (view['trades'] or move['type'] != 'proposeTrade' or move.get('counterTo') is not None
                    or not any(dominated(terms(move), old)
                               for old in failures(events, actor, set(view['turnOrder']) - {actor}))):
                continue
            hero = color(actor)
            game = geometry.project(view, actor, events)
            agent = Candidate(hero)
            agent.observe_openhex(game, events)
            worlds = posterior(game, hero, agent._hand_memory)
            if not worlds:
                continue
            menu = []

            def capture(state, seat, choices):
                menu.extend(choices)
                return None

            bid(game, hero, worlds, True, rank=capture, limit=agent.limit)
            if not menu:
                continue
            decisions = {}
            # Rotate first call to distribute cache warming.
            offset = (index + taken) % len(policies)
            for cls in policies[offset:] + policies[:offset]:
                policy = cls(hero)
                policy._hand_memory = agent._hand_memory
                policy._messages = events
                start = perf_counter()
                decisions[cls] = policy.rank(game.state, hero, menu)
                elapsed[cls].append((perf_counter() - start) * 1000)
            for cls, choice in decisions.items():
                outcomes[cls]['changed'] += choice != decisions[Champion]
                outcomes[cls]['no new proposal'] += choice is None
                outcomes[cls]['same as retry'] += choice == decisions[Retry]
            taken += 1
            if taken == 4:
                break
    for cls in policies:
        print(cls.__module__, len(elapsed[cls]), 'rank ms p50 p95 p99 max',
              np.round(np.percentile(elapsed[cls], [50, 95, 99, 100]), 3), dict(outcomes[cls]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic', action='store_true')
    parser.add_argument('--benchmark', action='store_true')
    args = parser.parse_args()
    if args.benchmark:
        return benchmark()
    ids = []
    groups = {key: Counter() for key in ('drop', 'retain', 'fallback')}
    for doc in records(args.diagnostic):
        ids.append(doc['gameId'])
        flags = inspect(doc, args.diagnostic)
        for key, totals in groups.items():
            matches = [r for r in flags.values() if r['status'] == key]
            totals['games'] += bool(matches)
            totals['offers'] += len(matches)
            for row in matches:
                totals.update({k: int(v) for k, v in row.items() if k != 'status'})
    print(len(ids), sha256('\n'.join(sorted(ids)).encode()).hexdigest())
    print(groups)


if __name__ == '__main__':
    main()
