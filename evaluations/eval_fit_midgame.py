"""Fit a fast action evaluator to full-game counterfactuals, grouping by source board."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from bots.midgame_policy import FEATURES

# Fixed before collecting rollout labels. Leave ambiguous advantages to v_16.
MARGIN = .035
RIDGE = .10


def validation_board(board):
    return int.from_bytes(sha256(str(board).encode()).digest()[:4], 'big') % 5 == 0


def fit(rows):
    board_counts = Counter(r['board'] for r in rows)
    size = len(FEATURES)
    lhs = np.zeros((size, size))
    rhs = np.zeros(size)
    for r in rows:
        x = np.asarray([o['features'] for o in r['options']], dtype=float)
        y = np.asarray([o['wins'] / r['samples'] for o in r['options']])
        # Remove the board/seat's inherent winning chances from both sides.
        x -= x.mean(axis=0)
        y -= y.mean()
        weight = 1 / (len(x) * board_counts[r['board']])
        lhs += weight * x.T @ x
        rhs += weight * x.T @ y
    # Shrink sparse or correlated features. The floor limits coefficients of
    # rarely observed events (e.g., gaining a particular port).
    penalty = RIDGE * np.maximum(np.diag(lhs), .008 * len(board_counts))
    return np.linalg.solve(lhs + np.diag(penalty), rhs)


def evaluate(rows, weights):
    gains = {}
    changed = 0
    transitions = Counter()
    for r in rows:
        opts = r['options']
        scores = np.array([np.dot(o['features'], weights) for o in opts])
        i = int(scores.argmax())
        if scores[i] <= scores[0] + MARGIN:
            i = 0
        changed += i != 0
        if i:
            transitions[opts[0]['kind'], opts[i]['kind']] += 1
        delta = (opts[i]['wins'] - opts[0]['wins']) / r['samples']
        gains.setdefault(r['board'], []).append(delta)
    board_values = np.array([np.mean(group) for group in gains.values()])
    rng = np.random.default_rng(37751)
    interval = np.percentile(rng.choice(board_values, (4000, len(gains))).mean(axis=1), [2.5, 97.5])
    print(f'{len(rows)} decisions, {len(gains)} boards, {changed} overrides, '
          f'board-weighted win difference {board_values.mean():+.2%} '
          f'(95% {interval[0]:+.2%} to {interval[1]:+.2%})')
    print('Changed action families:', transitions.most_common(10))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('labels', type=Path)
    p.add_argument('--write', type=Path, help='Python constants for the experimental player')
    args = p.parse_args()
    rows = sorted((json.loads(line) for line in args.labels.read_text().splitlines() if line.strip()),
                  key=lambda row: (str(row['board']), row['move']))
    if len({(row['board'], row['move']) for row in rows}) != len(rows):
        p.error('duplicate board/move labels')
    train = [row for row in rows if not validation_board(row['seed'])]
    validation = [row for row in rows if validation_board(row['seed'])]
    if not train or not validation:
        p.error('need both training and held-out source boards')
    weights = fit(train)
    print('Training')
    evaluate(train, weights)
    print('Held-out positions')
    evaluate(validation, weights)
    if args.write:
        lines = ['"""Fitted offline with eval_fit_midgame.py on training boards only."""',
                 f'MARGIN = {MARGIN}', 'WEIGHTS = (']
        lines += [f'    {w:.12g},  # {name}' for name, w in zip(FEATURES, weights)]
        args.write.write_text('\n'.join(lines + [')', '']))


if __name__ == '__main__':
    main()
