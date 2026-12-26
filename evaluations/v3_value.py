"""Offline four-seat estimates from public state and the observer's own hand."""
from dataclasses import dataclass
from time import monotonic

import numpy as np
from catanatron.models.enums import ActionType

from bots.v22_value import design, weights

COEF = (-0.13625473991245066, 0.026564008438055748, -0.13498065697237763,
        -0.09132605899017368, -0.08227143893724781, 0.29323225421755833,
        0.11095679419040894)


def correction(x, base):
    """Nested calibration families. The first coefficient adjusts global scale."""
    v = np.moveaxis(x, -1, 0)
    phase = np.clip((v[0].max(axis=-1, keepdims=True) - 6) / 2, -1, 1)
    return np.stack((base, phase * base, v[9], v[11], v[12] / 4,
                     np.log1p(v[82]), v[83] / np.sqrt(1 + v[82])), axis=-1)


def matrix(state, observer):
    """Append only executed domestic deals. Missing history gives a zero correction."""
    rows = design(state, observer)
    activity = dict.fromkeys(state.colors, (0, 0))
    for rec in getattr(state, "action_records", None) or ():
        move = rec.action
        if move.action_type != ActionType.CONFIRM_TRADE:
            continue
        terms = move.value
        margin = sum(terms[5:10]) - sum(terms[:5])
        for seat, gain in ((move.color, margin), (terms[-1], -margin)):
            n, profit = activity[seat]
            activity[seat] = n + 1, profit + gain
    return np.column_stack((rows, [activity[c] for c in state.colors]))


def probabilities(game, observer, *, winner=None, deadline=None):
    """Four-seat estimate or None on expiry. Only pass an announced winner.

    Training covered turn-end positions with visible leader scores 4 through 8.
    Outside this range use the unadjusted V22 prior.
    """
    seats = game.state.colors
    if game.vps_to_win != 10 or len(set(seats)) != 4 or len(seats) != 4 or observer not in seats:
        raise ValueError("Expected an observer in a four-seat game to ten")
    if winner is not None:
        if winner not in seats:
            raise ValueError("Unknown winner")
        return {c: float(c == winner) for c in seats}
    if deadline is not None and monotonic() >= deadline:
        return None
    x = matrix(game.state, observer)
    scores = x[:, :82] @ weights()
    if 4 <= x[:, 0].max() <= 8:
        scores += correction(x, scores) @ COEF
    mass = np.exp(scores - scores.max())
    if deadline is not None and monotonic() >= deadline:
        return None
    return dict(zip(seats, (mass / mass.sum()).tolist(), strict=True))


@dataclass(frozen=True)
class Change:
    probability: dict
    delta: dict
    standard_error: dict
    worlds: int


def paired_changes(worlds, observer, *, deadline=None):
    """Compare all actions to the first in each matched world.

    Input rows hold seat-probability dictionaries in fixed candidate order.
    Reject censored batches as a whole. The SE measures paired sampling
    variation across independent worlds and excludes model uncertainty.
    """
    values = []
    for row in worlds:
        if deadline is not None and monotonic() >= deadline:
            return None
        if not row or any(p is None for p in row):
            return None
        if not values:
            seats = tuple(row[0])
            if len(seats) != 4 or observer not in seats:
                raise ValueError("Expected four seats including the observer")
        if values and len(row) != len(values[0]):
            return None
        if any(p.keys() != set(seats) for p in row):
            raise ValueError("Inconsistent seat assignment")
        values.append([[p[c] for c in seats] for p in row])
    if len(values) < 2:
        return None
    x = np.asarray(values, dtype=float)
    if (not np.isfinite(x).all() or (x < 0).any()
            or not np.allclose(x.sum(axis=2), 1, rtol=0, atol=1e-9)):
        raise ValueError("Expected finite normalized probability vectors")
    diff = x - x[:, :1, :]
    means = x.mean(axis=0)
    delta = diff.mean(axis=0)
    se = diff.std(axis=0, ddof=1) / np.sqrt(len(x))
    if deadline is not None and monotonic() >= deadline:
        return None
    return [Change(dict(zip(seats, m.tolist())), dict(zip(seats, d.tolist())),
                   dict(zip(seats, s.tolist())), len(x))
            for m, d, s in zip(means, delta, se, strict=True)]
