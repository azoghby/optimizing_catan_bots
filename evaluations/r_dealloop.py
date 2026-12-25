"""Offline paired confirmation experiments using archived seat-filtered prompts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from catanatron import state_functions as sf
from bots.endgame import rates
from bots.land_strategy import ROAD, SETTLEMENT, CITY, DEVELOPMENT, ROAD_SETTLEMENT
from bots.v23 import shortage, exchange
from .goal_auctionv22 import Candidate
from .hexbridge.agent import Seat
from .hexbridge.position import color, terms
from .r_actionlearn import Decision, pair
from .v2stress import BASE, ROOT, read_trace


def features(game, hero, partner, pay, take, size):
    s = game.state
    hand = tuple(sf.get_player_freqdeck(s, hero))
    after = exchange(hand, pay, take)
    prices = rates(s.board, hero)
    def change(cost):
        return shortage(hand, cost, prices, s.resource_freqdeck) - shortage(
            after, cost, prices, s.resource_freqdeck)
    points = sf.get_visible_victory_points(s, partner)
    return dict(bias=1, net=sum(take)-sum(pay), race=points-sf.get_actual_victory_points(s, hero),
                threat=int(points >= 7), partner_cards=size,
                road_material=sum(pay[:2]), city_material=sum(pay[3:]),
                near_road=int(s.board.road_lengths[partner] >= 4 and any(pay[:2])),
                road=change(ROAD), expand=change(ROAD_SETTLEMENT),
                settlement=change(SETTLEMENT), city=change(CITY), dev=change(DEVELOPMENT))


def find(index, late=False):
    board, frames, _ = read_trace(ROOT / f'{BASE+index}.jsonl.gz')
    seat = Seat(board, 'expert')
    seat.policy = Candidate
    events = []
    for j, frame in enumerate(frames):
        events.extend(frame['delta'])
        view, hero = frame['state'], frame['hero']
        if view['turnNumber'] < 20 or view['currentPlayer'] != hero or not view['trades']:
            continue
        offer = next((t for t in view['trades'] if t['counterTo'] is None), None)
        if not offer or not offer['accepting']:
            continue
        move = seat.decide(view, hero, events)
        if move['type'] != 'confirmTrade' or move.get('partner') not in offer['accepting']:
            continue
        partner = move['partner']
        size = next(p['handSize'] for p in view['players'] if p['color'] == partner)
        price = terms(offer)
        x = features(seat.geometry.project(view, hero, events), color(hero), color(partner),
                     price[:5], price[5:], size)
        cancel = dict(type='cancelTrade', tradeId=offer['tradeId'])
        if late and not x['threat']:
            continue
        return Decision(index, j, board, view, hero, events, (move, cancel), 0., x)


def collect(job):
    index, worlds, late = job
    root = find(index, late)
    if root is None:
        return dict(index=index, skip='no qualifying confirmation')
    pairs = [pair(root, w, policy=Candidate, seed_base=98000000 if late else 97000000) for w in range(worlds)]
    return dict(index=index, prompt=root.prompt, turn=root.view['turnNumber'],
                x=root.inputs, results=[[a['won'] for a in p['result']] for p in pairs])


def generate(output, worlds, workers, late=False):
    if not 2 <= worlds <= 100 or worlds % 2:
        raise ValueError('Use 2–100 worlds balanced across Normal and Mixed')
    with output.open('x') as f, ProcessPoolExecutor(workers) as pool:
        for row in pool.map(collect, [(i, worlds, late) for i in range(200)]):
            print(json.dumps(row), file=f, flush=True)


def cycle(rows):
    """Freeze before scoring each new block. Each decision contributes one average label."""
    import numpy as np
    from hashlib import sha256

    if [r['index'] for r in rows] != list(range(200)):
        raise ValueError('Require all 200 distinct archive indices in order')
    data = [r for r in rows if 'skip' not in r]
    if not data or any('skip' in r and ('results' in r or r['skip'] != 'no qualifying confirmation')
                       for r in rows):
        raise ValueError('Missing or ambiguous decisions')
    keys = sorted(data[0]['x'])
    worlds = len(data[0]['results'])
    if not 2 <= worlds <= 100 or worlds % 2:
        raise ValueError('Unbalanced world count')
    for r in data:
        if (sorted(r['x']) != keys or len(r['results']) != worlds
                or any(len(p) != 2 or not set(p) <= {0, 1} for p in r['results'])):
            raise ValueError('Incompatible feature schema or outcomes')
    x = np.array([[r['x'][k] for k in keys] for r in data], dtype=float)
    if not np.isfinite(x).all():
        raise ValueError('Non-finite input')
    y = np.array([r['results'] for r in data])
    delta = y[:, :, 1] - y[:, :, 0]
    ids = np.array([r['index'] for r in data])
    def fit(stop):
        mask = ids < stop
        scale = np.maximum(1, np.sqrt(np.mean(x[mask]**2, axis=0)))
        z = x[mask] / scale
        return np.linalg.solve(z.T @ z + 32*np.eye(len(keys)), z.T @ delta[mask].mean(axis=1)) / scale

    rounds = []
    for start in range(40, 201, 40):
        if not (ids < start).any():
            raise ValueError('Empty training block')
        w = fit(start)
        snapshot = dict(start=start, train=int(sum(ids < start)),
                        digest=sha256(json.dumps(rows[:start], sort_keys=True).encode()).hexdigest(),
                        weights=dict(zip(keys, w.tolist())))
        if start == 200:
            break
        block = (ids >= start) & (ids < start+40)
        if not block.any():
            raise ValueError('Empty evaluation block')
        switch = x[block] @ w > .025
        change = delta[block] * switch[:, None]
        rounds.append(dict(**snapshot, tested=int(block.sum()), cancellations=ids[block][switch].tolist(),
                           baseline=int(y[block, :, 0].sum()), gain=int((change > 0).sum()),
                           loss=int((change < 0).sum()), board_delta=change.mean(axis=1).tolist()))
    changes = np.array([v for r in rounds for v in r['board_delta']])
    boot = np.random.default_rng(22).choice(changes, (5000, len(changes))).mean(axis=1)
    return dict(worlds=worlds, decisions=len(data), skipped=len(rows)-len(data), rounds=rounds,
                delta_pp=100*float(changes.mean()), interval_pp=(100*np.quantile(boot,[.025,.975])).tolist(),
                untested_next=snapshot)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--generate', action='store_true')
    parser.add_argument('--late', action='store_true', help='Generate a separate panel against 7+ visible points')
    parser.add_argument('--worlds', type=int, default=2)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    if args.generate:
        generate(args.path, args.worlds, args.workers, args.late)
    print(json.dumps(cycle([json.loads(line) for line in args.path.read_text().splitlines()]), indent=2))
