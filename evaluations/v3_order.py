"""Opt-in scheduling stressor for local.run and a public reply-order audit."""
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
from types import CodeType, FunctionType

from .hexbridge import local
from .v3_restore import _preflight

_NATIVE = local.run
MODES = ('native', 'reverse', 'shuffle')


def priority(seats, active, turn, seed, salt, order):
    """Exogenous priority stays fixed throughout a turn, even after extra counters."""
    others = tuple(name for name in seats if name != active)
    if order == 'native':
        return others
    if order == 'reverse':
        return others[::-1]
    if order != 'shuffle':
        raise ValueError('unknown reply order')
    def rank(name):
        return sha256(f'v3-order/{seed}/{salt}/{turn}/{active}/{name}'.encode()).digest()
    return tuple(sorted(others, key=rank))


def scheduler(seed, salt, order):
    if order not in MODES or type(seed) is not int or type(salt) is not int:
        raise ValueError('expected native, reverse or shuffle and integer schedule keys')

    def scheduled(d, name):
        if not local.eligible(d, name):
            return False
        if (order == 'native' or d.get('pendingAction') or not d['trades']
                or name == d['currentPlayer'] or d.get('isSetupPhase')):
            return True
        ranking = priority(d['turnOrder'], d['currentPlayer'], d['turnNumber'], seed, salt, order)
        return name == next(c for c in ranking if local.eligible(d, c))
    return scheduled


def run(seed, mode, seat, *, order='shuffle', salt=0, matched=True, **kwargs):
    """Drop-in local.run for matched experiments. No mutable global monkeypatches."""
    if not matched:
        raise ValueError('requires matched randomness')
    # The scheduler is normally a generator expression inside local.run.
    code = _NATIVE.__code__
    if not any('eligible' in x.co_names for x in (code, *code.co_consts) if isinstance(x, CodeType)):
        raise RuntimeError('upstream scheduler changed')
    env = dict(_NATIVE.__globals__, eligible=scheduler(seed, salt, order))
    runner = FunctionType(_NATIVE.__code__, env, _NATIVE.__name__, _NATIVE.__defaults__, _NATIVE.__closure__)
    runner.__kwdefaults__ = _NATIVE.__kwdefaults__
    result = runner(seed, mode, seat, matched=True, **kwargs)
    return dict(result, reply_order=order, reply_salt=salt)


@dataclass
class Offer:
    owner: str
    turn: int | None
    replies: dict = field(default_factory=dict)
    winner: str | None = None
    extra: int = 0


def events(trace):
    """Convert the arena's public moves to the relevant replay event fields."""
    serial = 0
    for turn, actor, move in trace:
        t = move['type']
        if t == 'proposeTrade':
            serial += 1
            yield turn, dict(type='tradeProposed', player=actor, tradeId=serial,
                             counterTo=move.get('counterTo'))
        elif t in ('acceptTrade', 'rejectTrade', 'confirmTrade'):
            kind = dict(acceptTrade='tradeAccepted', rejectTrade='tradeRejected',
                        confirmTrade='tradeExecuted')[t]
            yield turn, dict(type=kind, player=actor, tradeId=move['tradeId'],
                             partner=move.get('partner'))


def offers(stream):
    """First reply per responder on each original. Counters are also replies."""
    roots, counters = {}, {}
    for turn, e in stream:
        kind = e['type']
        if kind not in ('tradeProposed', 'tradeAccepted', 'tradeRejected', 'tradeExecuted'):
            continue
        tid, actor = e['tradeId'], e['player']
        if kind == 'tradeProposed':
            parent = e.get('counterTo')
            if parent is None:
                roots[tid] = Offer(actor, turn)
                continue
            counters[tid] = parent, actor
            quote = roots[parent]
            reply = 'counter'
        elif kind == 'tradeExecuted':
            if tid in counters:
                parent, proposer = counters[tid]
                roots[parent].winner = proposer
            else:
                roots[tid].winner = e['partner']
            continue
        elif tid in counters:
            continue  # original proposer's response to a counter
        else:
            quote = roots[tid]
            reply = 'accept' if kind == 'tradeAccepted' else 'reject'
        if actor == quote.owner:
            raise ValueError('self-reply')
        if actor in quote.replies:
            quote.extra += 1
        else:
            quote.replies[actor] = reply
    return list(roots.values())


def measure(quotes, seats, *, seed=None):
    counts = Counter(offers=len(quotes), games=1)
    for q in quotes:
        expected = priority(seats, q.owner, q.turn, 0, 0, 'native')
        actual = tuple(q.replies)
        if len(expected) != 3 or not set(actual) <= set(expected):
            raise ValueError('invalid seats')
        counts['replies'] += len(actual)
        counts['extra'] += q.extra
        counts['incomplete'] += len(actual) < 3
        counts['none'] += not actual
        counts['complete_reordered'] += len(actual) == 3 and actual != expected
        counts['not_prefix'] += actual != expected[:len(actual)]
        counts['positive'] += any(k != 'reject' for k in q.replies.values())
        counts['multiple'] += sum(k != 'reject' for k in q.replies.values()) >= 2
        counts['executed'] += bool(q.winner)
        counts['executed_incomplete'] += bool(q.winner) and len(actual) < 3
        if actual:
            counts['first_seat_' + str(seats.index(actual[0])+1)] += 1
            counts['different_first'] += actual[0] != expected[0]
        for i, name in enumerate(actual):
            counts[f'position_{i+1}'] += 1
            counts[f'positive_{i+1}'] += q.replies[name] != 'reject'
            counts[f'executed_{i+1}'] += name == q.winner
        if seed is not None:
            if actual != expected:
                raise ValueError('unexpected local reply sequence')
            shuffled = priority(seats, q.owner, q.turn, seed, 0, 'shuffle')
            counts['shuffled'] += shuffled != actual
            counts['shuffled_first'] += shuffled[0] != actual[0]
            counts['executed_reordered'] += bool(q.winner) and shuffled != actual
            for name in actual:
                before = set(actual[:actual.index(name)])
                other = set(shuffled[:shuffled.index(name)])
                counts['different_context'] += before != other
                counts['different_positive_context'] += any(q.replies[c] != 'reject' for c in before ^ other)
    return counts


def audit():
    _, pairs = _preflight(Path('.local/v3/panel1/v3trade'))
    counts = Counter()
    for pair in pairs:
        row = pair['games']['auctionv22']
        counts.update(measure(offers(events(row['trace'])), tuple(c.value for c in local.PlayerColor),
                              seed=row['seed']))
    print('panel1', dict(counts))
    seen = set()
    for folder in ('.local/ladder/live22/replays', '.local/ladder/live2/replays', '.local/openhex/competition'):
        counts = Counter()
        for f in sorted(Path(folder).glob('????????????????.json')):
            doc = json.loads(f.read_text())
            if (doc['status'] != 'completed' or len(doc['turnOrder']) != 4
                    or doc['config']['victoryPoints'] != 10
                    or any(e['type'] == 'playerLeft' for e in doc['events'])):
                continue
            if doc['gameId'] in seen:
                raise ValueError('duplicate archive')
            seen.add(doc['gameId'])
            counts.update(measure(offers((None, e) for e in doc['events']), doc['turnOrder']))
        print(folder, dict(counts))


def response_probe():
    """Ask recorded responders to answer first. No hypothetical moves are executed."""
    from random import Random
    from .v3_restore import Archive, _action, _actor, _choose, _private_check, digest, filtered
    source = Archive('.local/v3/panel1/v3trade')
    counts = Counter()
    for seed, step in source.steps.items():
        pair = source._pairs[seed]['games']
        game = pair['auctionv22']
        hero, trace = game['hero'], game['trace']
        move = trace[step][2]
        if trace[step][1]!=hero:
            raise ValueError('expected hero divergence')
        if move['type']!='acceptTrade' and not (
                move['type']=='proposeTrade' and move.get('counterTo') is not None):
            continue
        start = next(i+1 for i in range(step-1, -1, -1)
                     if trace[i][2]['type'] == 'proposeTrade' and trace[i][2].get('counterTo') is None)
        if step - start not in (0, 1, 2):
            raise ValueError('unexpected earlier responses')
        engine = local.OpenHexEngine(Random(seed))
        streams = {k: Random(f'{prefix}-{seed}') for k, prefix in
                   [('rollDice', 'dice'), ('buyDevCard', 'deck'), ('stealFromPlayer', 'theft')]}
        other = Random(f'other-{seed}')
        state = local.GameState.new_game(local.GameConfig(), local.generate_standard_board(seed),
                                         list(local.PlayerColor))
        board = local.convert_state_field_names(local.to_json(state))['board']
        if digest(board) != game['board_id']:
            raise ValueError('geometry mismatch')
        history = []
        for i, (turn, actor, action) in enumerate(trace[:step+1]):
            raw = local.to_json(state)
            if _actor(raw) != actor or state.winner or state.turn_number != turn:
                raise ValueError('invalid recorded scheduler')
            if i == start or i == step:
                view = filtered(state, hero)
                _private_check(view, history, hero)
                if hero == view['currentPlayer'] or not local.eligible(view, hero):
                    raise ValueError('not an eligible reply')
                choices = {name: _choose(name, source.lineage['cached'], board, view, hero, history)
                           for name in pair}
                if any(engine._validate(state, _action(ch, hero)) for ch in choices.values()):
                    raise ValueError('illegal reply')
                if i == start:
                    earlier = choices
                if i == step:
                    counts['position_' + str(1+step-start)] += 1
                    for name in choices:
                        if choices[name] != pair[name]['trace'][step][2]:
                            raise ValueError('archived reply did not reproduce')
                        counts['changed_' + name] += choices[name] != earlier[name]
                    counts['same_choice_first'] += len({json.dumps(v, sort_keys=True)
                                                        for v in earlier.values()}) == 1
                    break
            engine.rng = streams.get(action['type'], other)
            result = engine.execute_action(state, _action(action, actor))
            if not result.success:
                raise ValueError('invalid prefix')
            state = result.state
            history.extend(local.convert_event_field_names(
                local.filter_event_for_player(local.to_json(e), hero)) for e in result.events)
    return dict(counts)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', action='store_true', help='also check earlier responder decisions')
    args = parser.parse_args()
    audit()
    if args.probe:
        print('first-reply probe', response_probe())
