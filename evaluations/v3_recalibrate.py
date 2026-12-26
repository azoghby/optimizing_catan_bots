"""One frozen recalibration fit on panel1 controls and a separate public transfer check."""
import argparse
from pathlib import Path

import numpy as np

from . import v3_phase_eval as phase
from .v3_panel import validate

TEST = Path('.local/v3/trade256')
KEYS = (('cross', 6), ('end', 6), ('cross', 7), ('end', 7))
RIDGE = 16.
# Frozen panel1 fit. Do not refit on trade256.
COEF = (-0.2273687967491881, 0.2419514576167214)


def basis(p):
    p = np.asarray(p, dtype=float)
    if (p.shape[-1] != 4 or not np.isfinite(p).all() or (p <= 0).any()
            or not np.allclose(p.sum(axis=-1), 1., rtol=0., atol=1e-9)):
        raise ValueError('expected positive four-seat forecasts')
    peak = p.max(axis=-1)
    control = np.stack([np.ones_like(peak), np.clip((peak-.60)/.30, -1., 1.)], axis=-1)
    return np.log(p)[..., None] * control[..., None, :]


def adjust(p, coef):
    if not np.isfinite(coef).all() or 1 + coef[0] <= abs(coef[1]):
        raise ValueError('nonpositive scale')
    z = np.log(p) + basis(p) @ coef
    m = np.exp(z - z.max(axis=-1, keepdims=True))
    return m / m.sum(axis=-1, keepdims=True)


def arrays(data, only=None):
    targets, control, previous, indexes = [], [], [], []
    for seed, (winner, snapshots) in sorted(data.items()):
        for key in KEYS:
            if key not in snapshots or (only and key != only):
                continue
            preds = phase.forecasts(snapshots[key])
            targets.append(winner)
            control.append(preds['v3'])
            previous.append(preds['scaled'])
            indexes.append(seed)
    _, groups = np.unique(indexes, return_inverse=True)
    return np.eye(4)[targets], np.array(control), np.array(previous), groups


def fit(y, p, groups):
    """Ridge-regularized adjustment toward the original unit scale."""
    x = basis(p)
    w = 1. / np.bincount(groups)[groups]
    coef = np.zeros(2)
    for _ in range(15):
        q = adjust(p, coef)
        grad = np.einsum('i,ij,ijk->k', w, y-q, x) - RIDGE*coef
        centered = x - np.sum(x*q[..., None], axis=1, keepdims=True)
        hessian = np.einsum('i,ij,ijk,ijl->kl', w, q, centered, centered) + RIDGE*np.eye(2)
        step = np.linalg.solve(hessian, grad)
        coef += step
        if np.linalg.norm(step) < 1e-10:
            adjust(p, coef)
            return tuple(coef.tolist())
    raise ValueError('failed to converge')


def train():
    data = phase.collect()
    y, p, _, groups = arrays(data)
    if len(np.unique(groups)) != 128:
        raise ValueError('incomplete development coverage')
    return fit(y, p, groups)


def holdout():
    cfg, pairs = phase._preflight(TEST)
    if (cfg['policies'] != ['auctionv22', 'v3trade'] or cfg['start'] != 131006000
            or cfg['revision'] != '32f0c359095e137b46bb61cb2e9d7cda08fd641c' or len(pairs) != 256):
        raise ValueError('wrong control panel')
    seen = phase.development_layouts()
    seen.update(phase.layout(phase.initial(i)[1]) for i in range(131003000, 131003128))
    rows = {}
    for pair in pairs:
        game = pair['games']['auctionv22']
        validate(game)
        seed = game['seed']
        ident = phase.layout(phase.initial(seed)[1])
        if ident in seen or seed in rows:
            raise ValueError('previously used board')
        seen.add(ident)
        order, snapshots = phase.capture(game)
        rows[seed] = order.index(game['winner']), snapshots
    return rows


def by_board(values, groups):
    return np.bincount(groups, weights=values) / np.bincount(groups)


def report(data, key=None):
    y, p, scaled, groups = arrays(data, key)
    n = len(np.unique(groups))
    if key is None and n != len(data):
        raise ValueError('board without any observed position')
    print(key or 'pooled', n, len(y))
    loss = {}
    for label, pred in [('v3', p), ('scaled', scaled), ('corrected', adjust(p, COEF))]:
        loss[label] = by_board(-(np.log(pred)*y).sum(axis=1), groups)
        print(label, round(float(loss[label].mean()), 6))
        if key is not None:
            _, scores = phase.metrics(pred, y)
            print({k: round(float(v), 5) for k,v in scores.items() if np.isscalar(v)})
            print('seat bias', (pred-y).mean(axis=0).round(5))
            for mask in ((pred >= .3) & (pred < .6), pred >= .6):
                if mask.any():
                    print('bin', mask.sum(), round(float(pred[mask].mean()), 4),
                          round(float(y[mask].mean()), 4))
    for baseline in ['v3', 'scaled']:
        diff = loss[baseline] - loss['corrected']
        print(baseline, 'gain', round(float(diff.mean()), 6), phase.interval(diff))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test', action='store_true', help='evaluate frozen constants on trade256')
    args = parser.parse_args()
    if args.test:
        data = holdout()
        report(data)
        for key in KEYS:
            report(data, key)
    else:
        print('training coefficients', train())


if __name__ == '__main__':
    main()
