"""Offline diagnostics on fixed executed terms. No claim of alternative outcomes."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from time import perf_counter

from catanatron.models.enums import Action, ActionType as T

from .goal_auctionv22 import Candidate
from .goal_v2threat import added_risk
from .goal_v3trade import Candidate as Trial, margin
from .hexbridge import local
from .hexbridge.position import Geometry, bundle, color
from .r_position import _restore


def executions(doc):
    """Terms are the probe. Hand inference sees the filtered prefix only.

    Execution can lag the bot's decision. This does not reconstruct outstanding
    offers or assume that action timing would be the same under a new policy.
    """
    who = next(p['color'] for p in doc['players'] if p['name'] == 'AuctionV22')
    hero = color(who)
    roll = None
    for index, event in enumerate(doc['events']):
        if event['type'] == 'diceRolled':
            roll = event
        if event['type'] != 'tradeExecuted' or who not in (event['player'], event['partner']):
            continue
        prefix = doc['events'][:index]
        state = _restore(doc, prefix, roll)
        view = local.convert_state_field_names(local.filter_state_for_player(local.to_json(state), who))
        history = [local.convert_event_field_names(local.filter_event_for_player(v, who)) for v in prefix]
        game = Geometry(view['board']).project(view, who, history)
        agent = Candidate(hero)
        agent.observe_openhex(game, history)
        pay, take = bundle(event['offering']), bundle(event['requesting'])
        if event['player'] == who:
            partner = color(event['partner'])
        else:
            partner = color(event['player'])
            pay, take = take, pay
        if roll['player'] == who:
            move = Action(hero, T.CONFIRM_TRADE, pay + take + (partner,))
        else:
            move = Action(hero, T.ACCEPT_TRADE, take + pay)
        yield event['tradeId'], game, move, getattr(agent, '_hand_memory', None)


def panels():
    """Evaluate cached forced confirm/cancel pairs, with all later moves by V2.2."""
    import numpy as np
    from .hexbridge.agent import Seat
    from .hexbridge.position import terms
    from .r_dealloop import features
    from .v2stress import BASE, ROOT, read_trace

    for name in ('general', 'late'):
        results = []
        changed = 0
        rows = Path(f'evaluations/deal_data/{name}.jsonl').read_text().splitlines()
        for row in map(json.loads, rows):
            if 'skip' in row:
                continue
            board, frames, _ = read_trace(ROOT / f"{BASE+row['index']}.jsonl.gz")
            j = row['prompt']
            events = [e for frame in frames[:j+1] for e in frame['delta']]
            view, hero = frames[j]['state'], frames[j]['hero']
            seat = Seat(board, 'expert')
            seat.policy = Candidate
            move = seat.decide(view, hero, events)
            offer = next(t for t in view['trades'] if t['counterTo'] is None)
            partner = move.get('partner')
            if move['type'] != 'confirmTrade' or partner not in offer['accepting']:
                raise ValueError('Baseline confirmation did not reproduce')
            size = next(p['handSize'] for p in view['players'] if p['color'] == partner)
            price = terms(offer)
            x = features(seat.geometry.project(view, hero, events), color(hero), color(partner),
                         price[:5], price[5:], size)
            if x != row['x']:
                raise ValueError('Archived feature mismatch')
            seat.policy = Trial
            action = seat.decide(view, hero, events)
            switched = action != move
            if switched and action != dict(type='cancelTrade', tradeId=offer['tradeId']):
                raise ValueError('No label for new action')
            changed += int(switched)
            results.append([(a, b if switched else a, b) for a, b in row['results']])
        values = np.array(results)
        diff = values[:, :, 1] - values[:, :, 0]
        rng = np.random.default_rng(1)
        samples = rng.choice(diff.mean(axis=1), size=(10000, len(results))).mean(axis=1)
        print(name, 'prompts', len(results), 'changed', changed,
              'wins baseline/trial/cancel', values.sum(axis=(0, 1)),
              'paired gains/losses', (diff > 0).sum(), (diff < 0).sum(),
              '95% board bootstrap pp', np.round(100*np.quantile(samples, [.025, .975]), 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=Path('.local/ladder/live22/replays'))
    parser.add_argument('--panels', action='store_true')
    args = parser.parse_args()
    if args.panels:
        return panels()
    totals, elapsed = Counter(), []
    with Path('docs/auction_v22_ranked.csv').open() as stream:
        for i, row in enumerate(csv.DictReader(stream), 1):
            data = json.loads((args.cache / (row['game'] + '.json')).read_text())
            for tid, game, move, memory in executions(data):
                begin = perf_counter()
                score = margin(game, move, memory)
                elapsed.append(1000 * (perf_counter() - begin))
                totals['executions'] += 1
                if score is not None:
                    totals['rival_progress'] += 1
                    if score > 0:
                        totals['above_threshold'] += 1
                        totals['flagged_in_wins'] += int(row['won'])
                if (i, tid) in {(3, 217), (6, 664), (8, 156)}:
                    print(i, tid, 'margin', score, 'immediate risk', added_risk(game, move, memory))
    print(dict(totals))
    elapsed.sort()
    print('incremental margin ms p50 p95 p99 max',
          [round(elapsed[int((len(elapsed)-1)*q)], 3) for q in (.5, .95, .99, 1.)])


if __name__ == '__main__':
    main()
