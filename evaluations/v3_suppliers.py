"""Offline supply and opportunity-cost audit of archived direct confirmations.

Run python -m evaluations.v3_suppliers in the pinned local ladder environment.
No simulated continuations, new policy decisions after the prompt or network calls.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.player import unseen_development
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate
from .goal_v2threat import posterior
from .goal_v3trade import projects, toll
from .hexbridge.agent import Seat
from .hexbridge.position import terms
from .r_dealloop import features
from .v2stress import BASE, ROOT, read_trace


def options(menu, cards, prices, bank):
    """Best bank toll for each currently attainable project."""
    return {p.kind: toll(cards, p.cost, prices, 0) for p in menu
            if not shortage(cards, p.cost, prices, bank)}


def gain(menu, before, after, prices, bank):
    current, proposed = (options(menu, cards, prices, bank) for cards in (before, after))
    return dict(unlock=bool(proposed.keys() - current.keys()),
                lost=bool(current.keys() - proposed.keys()),
                saved=any(proposed[k] < current[k] for k in current.keys() & proposed.keys()),
                ready=bool(current))


def supports(samples, wanted):
    """Require the entire bundle to be supported by the same supplier and world."""
    return Counter({cards: n for cards, n in Counter(map(tuple, samples)).items()
                    if all(h >= k for h, k in zip(cards, wanted))})


def ripple(s, seat, samples, pay, take, pool):
    """Fraction of compatible worlds gaining a project, conditional on supply."""
    compatible = supports(samples, take)
    if not compatible:
        return None
    menu = tuple(projects(s, seat, pool))
    prices = rates(s.board, seat)
    mass = sum(n for cards, n in compatible.items()
               if gain(menu, cards, exchange(cards, take, pay), prices, s.resource_freqdeck)['unlock'])
    return mass / sum(compatible.values())


def diagnose(game, move, actions, accepted, memory):
    s, hero = game.state, move.color
    supplier = move.value[-1]
    pay, take = move.value[:5], move.value[5:10]
    pool = unseen_development(s, hero)
    hand = tuple(sf.get_player_freqdeck(s, hero))
    menu = tuple(projects(s, hero, pool))
    prices = rates(s.board, hero)
    bank = s.resource_freqdeck
    after = exchange(hand, pay, take)
    own = gain(menu, hand, after, prices, bank)
    ready = options(menu, after, prices, bank)
    # Only compare executable confirmations exposed by the existing adapter.
    direct, counters = set(), []
    for action in actions:
        if action.action_type != T.CONFIRM_TRADE or action == move:
            continue
        other = action.value[-1]
        if other.name.lower() in accepted and action.value[:10] == move.value[:10]:
            direct.add(other)
        else:
            alternative = exchange(hand, action.value[:5], action.value[5:10])
            if min(alternative) >= 0:
                counters.append(options(menu, alternative, prices, bank))
    worlds = posterior(game, hero, memory)
    potential = set()
    for seat, samples in worlds.items():
        if seat == supplier or not samples:
            continue
        supported = supports(samples, take)
        if sum(supported.values()) * 2 >= len(samples):
            potential.add(seat)
    risk = ripple(s, supplier, worlds.get(supplier, ()), pay, take, pool)
    points = sf.get_visible_victory_points(s, supplier)
    safer = False
    for seat in direct:
        alt = ripple(s, seat, worlds.get(seat, ()), pay, take, pool)
        if (risk is not None and alt is not None and alt <= risk
                and sf.get_visible_victory_points(s, seat) < points):
            safer = True
    return dict(**own, same_price=bool(direct), counter=bool(counters),
                other_build=any(bool(other.keys() - ready.keys()) for other in counters),
                lower_visible=safer, latent=bool(potential - direct),
                missing=risk is None, rival_unlock=risk is not None and risk >= .5,
                premium=sum(take) > sum(pay), no_access=not own['unlock'] and not own['saved'])


def replay(row, board, frames):
    """Check the original feature vector and price before reading paired outcomes."""
    j = row['prompt']
    view, hero = frames[j]['state'], frames[j]['hero']
    events = [e for f in frames[:j+1] for e in f['delta']]
    offer = next(t for t in view['trades'] if t['counterTo'] is None)
    values = {}

    class Probe(Candidate):
        def decide(self, game, actions):
            move = super().decide(game, actions)
            if move.action_type != T.CONFIRM_TRADE or move.value[:10] != terms(offer):
                raise ValueError('No matching direct confirmation')
            partner = move.value[-1]
            size = next(p['handSize'] for p in view['players'] if p['color'] == partner.name.lower())
            x = features(game, self.color, partner, move.value[:5], move.value[5:10], size)
            if x != row['x'] or view['turnNumber'] != row['turn']:
                raise ValueError('Changed archived observation')
            values.update(diagnose(game, move, actions, offer['accepting'], self._hand_memory))
            return move

    seat = Seat(board, 'expert')
    seat.policy = Probe
    move = seat.decide(view, hero, events)
    if move.get('partner') not in offer['accepting'] or move['tradeId'] != offer['tradeId']:
        raise ValueError('Different trade selected')
    return values


def summarize(rows, worlds=2):
    """Boards are the units. Report cancellation minus confirmation."""
    if not rows:
        return dict(boards=0)
    pairs = np.asarray([r['results'] for r in rows])
    if pairs.shape != (len(rows), worlds, 2) or not np.isin(pairs, [0, 1]).all():
        raise ValueError('Incomplete paired futures')
    if len(set(r['index'] for r in rows)) != len(rows):
        raise ValueError('Repeated board')
    change = pairs[:, :, 1] - pairs[:, :, 0]
    avg = change.mean(axis=1)
    boot = np.random.default_rng(442).choice(avg, (5000, len(rows))).mean(axis=1)
    return dict(boards=len(rows), futures=int(pairs.shape[0]*pairs.shape[1]), confirm=int(pairs[:, :, 0].sum()), cancel=int(pairs[:, :, 1].sum()),
                gained=int((change == 1).sum()), lost=int((change == -1).sum()),
                pp=round(float(100*avg.mean()), 2),
                ci=np.round(np.quantile(100*boot, [.025, .975]), 2).tolist() if np.ptp(avg) else None)


def premium_without_access(row):
    return row['premium'] and row['no_access']


def renewed(folder, rows):
    """Only admit finished eight-world panels on these exact historical prompts."""
    from .v3_loop import digest
    if not (folder / 'report.json').is_file():
        raise ValueError('Require completed panel')
    manifest = json.loads((folder / 'manifest.json').read_text())
    if (manifest['panel'] != 'late' or manifest['worlds'] != 8 or manifest['smoke']
            or manifest['archive'] != digest(rows) or manifest['roots'] != len(rows)):
        raise ValueError('Incompatible panel')
    outcomes = json.loads((folder / 'labels.json').read_text())
    if [r['index'] for r in outcomes] != [r['index'] for r in rows]:
        raise ValueError('Unpaired panel')
    for r, old in zip(outcomes, rows):
        root = json.loads((folder / str(r['index']) / 'root.json').read_text())
        if root['prompt'] != old['prompt'] or root['board'] != r['board'] or root['x'] != r['x']:
            raise ValueError('Wrong decision or board')
    summarize(outcomes, 8)
    return outcomes


def main():
    from .v3_loop import archive, digest
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--late-labels', type=Path, help='Optional completed V3 late8 folder')
    args = parser.parse_args()
    panels = {name: archive(name) for name in ('general', 'late')}
    extra = renewed(args.late_labels, panels['late']) if args.late_labels else []
    boards = {}
    info = {}
    for index in range(200):
        needed = [r for rows in panels.values() for r in rows if r['index'] == index]
        if not needed:
            continue
        board, frames, _ = read_trace(ROOT / f'{BASE+index}.jsonl.gz')
        boards[index] = digest(board)
        for row in needed:
            key = index, row['prompt']
            if key not in info:
                info[key] = replay(row, board, frames)
            row.update(info[key])
    print('distinct prompts', len(info))
    for name, rows in panels.items():
        checksum = sha256(Path(f'evaluations/deal_data/{name}.jsonl').read_bytes()).hexdigest()
        print(name, checksum, summarize(rows))
        print('coverage', {k: sum(r[k] for r in rows) for k in next(iter(info.values()))})
        for key in ('same_price', 'latent', 'counter', 'no_access', 'unlock', 'lost', 'rival_unlock'):
            print(key, summarize([r for r in rows if r[key]]))
        for start, end in ((0, 120), (120, 160), (160, 200)):
            fold = [r for r in rows if start <= r['index'] < end]
            print('split', start, len(fold), 'no_access', summarize([r for r in fold if r['no_access']]))
        print('asymmetric', summarize([r for r in rows if r['no_access'] and r['rival_unlock']]))
        print('ready substitute', summarize([r for r in rows if r['no_access'] and r['ready']]))
        print('premium without access', summarize(list(filter(premium_without_access, rows))))
        for start, stop in ((0, 120), (120, 160), (160, 200)):
            subset = [r for r in rows if start <= r['index'] < stop and premium_without_access(r)]
            print('premium subset', start, summarize(subset))
    if extra:
        if any(boards[r['index']] != r['board'] for r in extra):
            raise ValueError('Mismatched board assignment')
        print('renewed late', summarize(extra, 8))
        subset = [r for r, old in zip(extra, panels['late']) if premium_without_access(old)]
        print('renewed late premium without access', summarize(subset, 8))


if __name__ == '__main__':
    main()
