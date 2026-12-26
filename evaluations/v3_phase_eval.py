"""Frozen, spectator-only forecasts when the first player reaches six or seven."""
from collections import Counter
from copy import copy
import gzip
import json
from pathlib import Path
from random import Random

import numpy as np

from bots.v20_public import WEIGHTS
from bots.v22_value import design, weights
from .goal_rvaluelearn import SCALE
from .hexbridge.position import color
from .r_valuelearn import Ledger
from .v3_restore import _action, _preflight, digest, filtered, local
from .v3_value import correction, COEF

PANEL = Path('.local/v3/panel1/v3trade')
PHASES = (6, 7)


def features(ledger, view):
    """One public spectator. The legacy designer's private columns are excised."""
    temp = copy(ledger)
    temp.hero = temp.order[0]
    temp.hand = Counter(wood=temp.sizes[temp.hero])
    temp.dev = Counter(knight=temp.dev_sizes[temp.hero])
    temp.road, temp.army = view['longestRoadPlayer'], view['largestArmyPlayer']
    for p in view['players']:
        name = p['color']
        if (p.get('hand') or p.get('devCards') or p.get('devCardsBoughtThisTurn')
                or p['handSize'] != temp.sizes[name] or p['devCardCount'] != temp.dev_sizes[name]
                or p['knightsPlayed'] != temp.knights[name]):
            raise ValueError('not a matching spectator view')
        temp.board.road_lengths[color(name)] = p['longestRoadLength']
    state = temp.snapshot()
    state.current_turn_index = temp.order.index(view['currentPlayer'])
    x = np.array(design(state, state.colors[0]), dtype=float)
    x[:, 48:58] = x[:, 72:82] = 0.
    traffic = [[temp.traffic[c]['deals'], temp.traffic[c]['margin']] for c in temp.order]
    return np.column_stack((x, traffic))


def forecasts(x):
    if x.shape != (4, 84) or np.any(x[:, 48:58]) or np.any(x[:, 72:82]):
        raise ValueError('expected public columns only')
    base = x[:, :82] @ weights()
    adjusted = base + correction(x, base) @ COEF if 4 <= max(x[:, 0]) <= 8 else base
    scores = dict(points=x[:, 0], v20=x[:, :34] @ WEIGHTS, v22=base,
                  scaled=SCALE*base, v3=adjusted)
    return {k: (z := np.exp(s - max(s))) / sum(z) for k, s in scores.items()}


def initial(seed):
    state = local.GameState.new_game(local.GameConfig(), local.generate_standard_board(seed),
                                     list(local.PlayerColor))
    return state, local.convert_state_field_names(local.to_json(state))['board']


def capture(game):
    seed = game['seed']
    state, board = initial(seed)
    if digest(board) != game['board_id']:
        raise ValueError('geometry mismatch')
    order = tuple(c.value for c in state.turn_order)
    ledger = Ledger(board, order, None)
    engine = local.OpenHexEngine(Random(seed))
    streams = {k: Random(f'{prefix}-{seed}') for k, prefix in
               [('rollDice', 'dice'), ('buyDevCard', 'deck'), ('stealFromPlayer', 'theft')]}
    other = Random(f'other-{seed}')
    rows = {}
    for turn, actor, move in game['trace']:
        if state.turn_number != turn:
            raise ValueError('turn mismatch')
        engine.rng = streams.get(move['type'], other)
        result = engine.execute_action(state, _action(move, actor))
        if not result.success:
            raise ValueError('invalid prefix')
        state = result.state
        if state.winner:
            break
        for e in result.events:
            clean = local.filter_event_for_player(local.to_json(e), None)
            ledger.apply(local.convert_event_field_names(clean))
        if state.is_setup_phase:
            continue
        scores = [ledger.points[c] + 2 * ((state.longest_road_player == color_id)
                  + (state.largest_army_player == color_id)) for c, color_id in zip(order, state.turn_order)]
        for key in ('cross', 'end') if move['type'] == 'endTurn' else ('cross',):
            missing = [k for k in PHASES if (key, k) not in rows and max(scores) >= k]
            if missing:
                x = features(ledger, filtered(state, None))
                if scores != list(x[:, 0]):
                    raise ValueError('score mismatch')
                for k in missing:
                    rows[key, k] = x
        if len(rows) == 2 * len(PHASES):
            break
    return order, rows


def layout(board):
    return digest(sorted((tuple(t['hex'][k] for k in 'xyz'), t['terrain'], t.get('number') or 0)
                         for t in board['tiles']))


def development_layouts():
    with gzip.open('.local/ladder/rvaluelearn.jsonl.gz') as src:
        groups = {json.loads(line)[0] for line in src}
    found = set()
    for group in groups:
        if group.isdigit() and len(group) <= 9:
            board = initial(int(group))[1]
        else:
            doc = json.loads(Path(f'.local/openhex/competition/{group}.json').read_text())
            board = local.convert_state_field_names({'board': doc['board']})['board']
        found.add(layout(board))
    return found


def collect():
    cfg, pairs = _preflight(PANEL)
    if cfg['policies'][0] != 'auctionv22' or len(pairs) != 128 or cfg['start'] != 131003000:
        raise ValueError('expected panel1 control')
    seen = development_layouts()
    rows = {}
    for pair in pairs:
        game = pair['games']['auctionv22']
        seed = game['seed']
        ident = layout(initial(seed)[1])
        if ident in seen or seed in rows:
            raise ValueError('duplicate or previously used layout')
        seen.add(ident)
        order, snapshots = capture(game)
        rows[seed] = order.index(game['winner']), snapshots
    return rows


def interval(x):
    indexes = np.random.default_rng(2718).integers(len(x), size=(10000, len(x)))
    return np.quantile(x[indexes].mean(axis=1), [.025, .975]).round(5).tolist()


def metrics(p, y):
    loss = -(np.log(p) * y).sum(axis=1)
    bins = np.minimum((p*10).astype(int), 9)
    gaps = np.bincount(bins.ravel(), weights=(p-y).ravel(), minlength=10)
    top = p == p.max(axis=1, keepdims=True)
    hits = (top*y).sum(axis=1) / top.sum(axis=1)
    over = p.max(axis=1) - hits
    return loss, dict(loss=loss.mean(), brier=((p-y)**2).sum(axis=1).mean(),
                      ece=abs(gaps).sum()/p.size, top=hits.mean(),
                      confidence=p.max(axis=1).mean(), bias_ci=interval(over))


def report(rows, key):
    selected = [(winner, snapshots[key]) for winner, snapshots in rows.values() if key in snapshots]
    print(key, 'count', len(selected), 'overshot', sum(max(x[:, 0]) > key[1] for _, x in selected))
    targets = np.eye(4)[[winner for winner, _ in selected]]
    probs = [forecasts(x) for _, x in selected]
    losses = {}
    for model in probs[0]:
        p = np.array([row[model] for row in probs])
        losses[model], result = metrics(p, targets)
        print(model, {k:round(float(v), 5) if np.isscalar(v) else v for k,v in result.items()})
        if model == 'v3':
            for mask in (p < .1, (.1 <= p) & (p < .3), (.3 <= p) & (p < .6), p >= .6):
                if mask.any():
                    print('bin', mask.sum(), round(float(p[mask].mean()), 4),
                          round(float(targets[mask].mean()), 4))
            print('by seat', (p-targets).mean(axis=0).round(4))
    for model, loss in losses.items():
        if model != 'v3':
            print(model, 'minus v3', interval(loss-losses['v3']))


if __name__ == '__main__':
    data = collect()
    for phase in PHASES:
        for timing in ('cross', 'end'):
            report(data, (timing, phase))
