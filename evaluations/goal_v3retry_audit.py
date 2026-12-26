"""Coverage on recorded proposals and targeted comparisons on filtered prompts."""
import csv
from collections import Counter
import json
from pathlib import Path

from .goal_v3retry import Candidate, Champion, dominated, failures
from .hexbridge.agent import Seat
from .hexbridge.position import terms
from .v2stress import BASE, ROOT, read_trace


def leads(events, actor, rivals, totals):
    """Evaluate eligibility first. Attach subsequent negotiation outcomes afterward."""
    flagged, counters = set(), {}
    for index, event in enumerate(events):
        kind = event['type']
        if kind not in ('tradeProposed', 'tradeAccepted', 'tradeExecuted'):
            continue
        tid = event['tradeId']
        if kind == 'tradeProposed' and event.get('counterTo') is None and event['player'] == actor:
            totals['originals'] += 1
            old = list(failures(events[:index], actor, rivals))
            if old:
                totals['prior refusal'] += 1
                new = terms(event)
                prior = next((price for price in old if dominated(new, price)), None)
                if prior:
                    totals['dominated'] += 1
                    totals['before and after', sum(prior[:5]), sum(prior[5:]),
                           sum(new[:5]), sum(new[5:])] += 1
                    flagged.add(tid)
        elif kind == 'tradeProposed' and event.get('counterTo') in flagged:
            counters[tid] = event['counterTo']
        elif kind == 'tradeAccepted' and tid in flagged:
            totals['direct acceptance events'] += 1
        elif kind == 'tradeExecuted':
            if tid in flagged:
                totals['direct closes'] += 1
            if tid in counters:
                totals['counter closes'] += 1
    totals['with counter'] += len(set(counters.values()))
    totals['boards with flag'] += bool(flagged)


def check_prompts(board, frames, totals):
    """Only replay archived Sites prompts where the original price is dominated."""
    seat = Seat(board, 'expert')
    events = []
    for frame in frames:
        events.extend(frame['delta'])
        state, actor = frame['state'], frame['hero']
        move = frame['results']['sites']['move']
        if move['type'] != 'proposeTrade' or move.get('counterTo') is not None:
            continue
        rivals = set(state['turnOrder']) - {actor}
        if not any(dominated(terms(move), old) for old in failures(events, actor, rivals)):
            continue
        totals['targeted prompts'] += 1
        seat.policy = Champion
        base = seat.decide(state, actor, events)
        seat.policy = Candidate
        trial = seat.decide(state, actor, events)
        totals['changed'] += base != trial
        if base != trial:
            totals['replacement ' + trial['type']] += 1


def main():
    ranked, archived = Counter(), Counter()
    with Path('docs/auction_v22_ranked.csv').open() as file:
        for i, row in enumerate(csv.DictReader(file), 1):
            replay = Path('.local/ladder/live22/replays') / (row['game'] + '.json')
            doc = json.loads(replay.read_text())
            actor = next(p['color'] for p in doc['players'] if p['name'] == 'AuctionV22')
            previous = ranked['direct closes']
            leads(doc['events'], actor, set(doc['turnOrder']) - {actor}, ranked)
            if ranked['direct closes'] > previous:
                print('game', i, 'flagged closes', ranked['direct closes'] - previous)
    print('ranked', dict(ranked))
    for i in range(30):
        board, frames, _ = read_trace(ROOT / f'{BASE+i}.jsonl.gz')
        actor = frames[0]['hero']
        events = [e for frame in frames for e in frame['delta']]
        leads(events, actor, set(frames[0]['state']['turnOrder']) - {actor}, archived)
        check_prompts(board, frames, archived)
    print('stress', dict(archived))


if __name__ == '__main__':
    main()
