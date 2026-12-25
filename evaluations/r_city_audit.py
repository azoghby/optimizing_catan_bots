"""Measure forecast warnings at recorded trade execution, without inventing responses."""
import argparse
import json
from pathlib import Path

from .goal_competition import EXPERT
from .goal_dependencies import audit
from .goal_rfund import costly
from .hexbridge.position import Geometry, bundle, color
from .r_position import _restore


def warnings(doc, bot=EXPERT):
    if doc['status'] != 'completed':
        raise ValueError('Completed games only')
    from .hexbridge import local
    hero = next(p['color'] for p in doc['players'] if p['botId'] == bot)
    # Attach future outcomes only after the decision-time evaluation.
    outcomes = None
    roll = None
    turn = 0
    for i, e in enumerate(doc['events']):
        if e['type'] == 'playerLeft':
            break
        if e['type'] == 'diceRolled':
            roll = e
            turn += 1
        if e['type'] != 'tradeExecuted' or hero not in (e['player'], e['partner']):
            continue
        if roll is None:
            raise ValueError('Trade before roll')
        prefix = doc['events'][:i]
        state = _restore(doc, prefix, roll)
        view = local.convert_state_field_names(local.filter_state_for_player(local.to_json(state), hero))
        if any(p['color'] != hero and (p['hand'] or p['devCards']) for p in view['players']):
            raise ValueError('Opponent cards visible')
        history = [local.convert_event_field_names(local.filter_event_for_player(v, hero)) for v in prefix]
        game = Geometry(view['board']).project(view, hero, history)
        cards = bundle(next(p['hand'] for p in view['players'] if p['color'] == hero))
        pay, take = bundle(e['offering']), bundle(e['requesting'])
        if e['partner'] == hero:
            pay, take = take, pay
        if any(n > h for n, h in zip(pay, cards, strict=True)):
            raise ValueError('Inconsistent payment')
        flag = costly(game.state, color(hero), cards, pay, take)
        if outcomes is None:
            name = next(p['name'] for p in doc['players'] if p['botId'] == bot)
            outcomes = {d['trade']: d for d in audit(doc, name)}
        record = outcomes[e['tradeId']]
        yield dict(game=doc['gameId'], turn=turn, trade=e['tradeId'], warning=flag,
                   hero=record['hero'][0], partner=record['partner'][0])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replays', type=Path, nargs='+')
    parser.add_argument('--bot', default=EXPERT)
    args = parser.parse_args()
    seen = set()
    for path in args.replays:
        doc = json.loads(path.read_text())
        if doc['gameId'] in seen:
            parser.error('Duplicate game')
        seen.add(doc['gameId'])
        for record in warnings(doc, args.bot):
            print(json.dumps(record))
