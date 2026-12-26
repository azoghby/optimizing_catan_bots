"""Public snake-draft survival audit. Run python -m evaluations.v3_survival.

Forecast every legal return intersection after the actual first placement.
Only completed public placements are read. No subsequent game is simulated.
"""
from collections import Counter
import json
from statistics import fmean

import numpy as np
from catanatron.models.board import Board

from bots.opening_plan import OpeningDraft
from bots.trade_policy import PublicSeat
from .goal_v3reply_audit import groups
from .hexbridge.position import color, xyz
from .r_elite import geometry_for


def _modal(counts):
    best = max(counts.values())
    leaders = [n for n in counts if counts[n] == best]
    return min(leaders), max(leaders)


def _reverse_ties(draft, node, remaining, styles, scores):
    """Diagnostic for OpeningDraft only. Reverse exact score ties, leave scores intact."""
    placed = {**draft.first, draft.color: node}
    for actor in draft.snake[len(placed):]:
        if actor == draft.color:
            break
        rank = draft.ranking(actor, placed, styles[draft.snake.index(actor)])
        pick = max(remaining, key=lambda n: (rank[n], n))
        placed[actor] = pick
        remaining = remaining - draft.excludes[pick]
    return max(remaining, key=lambda n: (scores[n], n))


def forecast(draft, node):
    """Freeze one prefix. Scenario selection frequency and survival are different."""
    seat = draft.snake.index(draft.color)
    if seat != len(draft.board.buildings) or node not in draft.available:
        raise ValueError('Expected a legal first pick at the current seat')
    candidates = draft.available - draft.excludes[node]
    options = list(draft.return_options(node))
    scenarios = list(draft.scenarios)
    if not scenarios or len(options) != len(scenarios):
        raise ValueError('Expected a return pick for each scenario')
    economy = draft.economy
    # Common, pre-intervention ranking, even when evaluating another draft subclass.
    scores = economy.local_return[node] + .32 * (
        economy.pair[node] + .85 * economy.early_build_readiness(node, seat, 4))
    ranked = sorted(candidates, key=lambda n: (-scores[n], n))
    survivors, votes, reverse = Counter(), Counter(), Counter()
    values = []
    for styles, (pick, _) in zip(scenarios, options, strict=True):
        after = draft.replies(seat + 1, candidates, {**draft.first, draft.color: node}, styles)
        if not after <= candidates or pick not in after:
            raise ValueError('Invalid projected return or changed scenario order')
        values.append(max(scores[n] for n in after))
        survivors.update(after)
        votes[pick] += 1
        if type(draft) is OpeningDraft:
            reverse[_reverse_ties(draft, node, candidates, styles, scores)] += 1
    modal, high = _modal(votes)
    return dict(ranked=ranked, p={n: survivors[n]/len(scenarios) for n in ranked},
                scores=scores, projected=fmean(values),
                modal=modal, high=high, choices=len(votes), share=votes[modal]/len(options),
                reverse=_modal(reverse)[1] if reverse else None)


def score(pred, available, actual):
    """Availability is scored immediately before the observed second settlement."""
    p, ranked, top = pred['p'], pred['ranked'], pred['modal']
    if actual not in available or not available <= p.keys():
        raise ValueError('Impossible observed return')
    best = float(max(pred['scores'][n] for n in available))
    error = pred['projected'] - best
    def loss(n):
        return (p[n] - int(n in available))**2
    row = dict(sites=len(p), brier=fmean(map(loss, ranked)),
               realized_best=best, value_bias=error, value_mae=abs(error),
               top5_brier=fmean(map(loss, ranked[:5])), best_brier=loss(ranked[0]),
               best_p=p[ranked[0]], best_survives=int(ranked[0] in available),
               top_brier=loss(top), top_p=p[top], top_survives=int(top in available),
               exact=int(top == actual), choices=pred['choices'], share=pred['share'],
               unanimous=int(pred['choices'] == 1), tied=int(top != pred['high']),
               high_survives=int(pred['high'] in available),
               uncertain=sum(0 < q < 1 for q in p.values()),
               top5=[(p[n], int(n in available)) for n in ranked[:5]])
    if pred['reverse'] is not None:
        row.update(reverse_changed=int(pred['reverse'] != top),
                   reverse_survives=int(pred['reverse'] in available))
    return row


def _board(doc, draft_cls):
    geometry = geometry_for(doc['board'])
    board = Board(geometry.map)
    order = tuple(map(color, doc['turnOrder']))
    if len(set(order)) != 4 or len(order) != 4:
        raise ValueError('Expected four distinct seats')
    seats = tuple(PublicSeat(c, 0, 0) for c in order)
    picks = iter(order + order[::-1])
    expected = next(picks)
    last, granted = None, False
    predictions, rows = {}, {}
    # The model never receives the replay, seat names, future actions or rewards.
    for event in doc['events']:
        kind = event['type']
        if expected is None:
            if kind in ('setupSettlementPlaced', 'setupRoadPlaced'):
                raise ValueError('Extra setup placement')
            break
        if kind == 'setupResourcesGranted' and last is not None and len(board.buildings) > 4:
            if granted or color(event['player']) != expected:
                raise ValueError('Wrong starting grant recipient')
            granted = True
            continue
        if (kind != ('setupSettlementPlaced' if last is None else 'setupRoadPlaced')
                or color(event['player']) != expected):
            raise ValueError('Unexpected setup chronology')
        if last is None:
            node = geometry.nodes[xyz(event['vertex'])]
            if node not in board.board_buildable_ids:
                raise ValueError('Blocked settlement')
            if expected not in predictions:
                draft = draft_cls(board.copy(), expected, seats)
                predictions[expected] = forecast(draft, node)
            else:
                seat = order.index(expected)
                if len(board.buildings) != 7 - seat:
                    raise ValueError('Wrong return index')
                rows[seat] = dict(game=doc['gameId'], seat=seat,
                                  **score(predictions[expected], board.board_buildable_ids, node))
            board.build_settlement(expected, node, True)
            last = node
        else:
            edge = geometry.edge({'edge': event['vertices']})
            if last not in edge:
                raise ValueError('Road detached from current settlement')
            board.build_road(expected, edge)
            last, granted = None, False
            expected = next(picks, None)
    if expected is not None or len(rows) != 4:
        raise ValueError('Incomplete public draft')
    return [rows[i] for i in range(4)]


def records(docs, draft_cls=OpeningDraft):
    """One measured row per game and seat, preserving the input game order."""
    rows, seen = [], set()
    for doc in docs:
        if doc['gameId'] in seen:
            raise ValueError('Duplicate game')
        seen.add(doc['gameId'])
        rows.extend(_board(doc, draft_cls))
    if not rows:
        raise ValueError('Empty replay archive')
    return rows


def summary(rows):
    result = {k: fmean(r[k] for r in rows) for k in rows[0]
              if k not in ('game', 'seat', 'top5')}
    result['observations'] = len(rows)
    result['top5_calibration'] = {}
    for label, condition in [('zero', lambda x: x == 0), ('split', lambda x: 0 < x < 1),
                             ('one', lambda x: x == 1)]:
        pairs = [(p, y) for r in rows for p, y in r['top5'] if condition(p)]
        if pairs:
            result['top5_calibration'][label] = dict(n=len(pairs), predicted=fmean(p for p, _ in pairs),
                                                       observed=fmean(y for _, y in pairs))
    return result


def _summaries(rows):
    return dict(games=len(rows)//4, contested=summary([r for r in rows if r['seat'] < 3]),
                seats=[summary(rows[i::4]) for i in range(4)])


def evaluate(docs, draft_cls=OpeningDraft):
    """The swing seat is a negative control, excluded from pooled results."""
    return _summaries(records(docs, draft_cls))


def compare(docs, draft_cls, reference=OpeningDraft):
    """Paired differences for the three contested seats. Bootstrap whole games."""
    docs = list(docs)
    a, b = (records(docs, model) for model in (reference, draft_cls))
    if any((x['game'], x['seat']) != (y['game'], y['seat']) for x, y in zip(a, b, strict=True)):
        raise ValueError('Unmatched observations')
    delta = {}
    for k in ('brier', 'top5_brier', 'best_brier', 'top_brier', 'top_survives', 'exact',
              'value_bias', 'value_mae'):
        values = np.array([y[k] - x[k] for x, y in zip(a, b)]).reshape(-1, 4)[:, :3].mean(axis=1)
        samples = np.random.default_rng(3041).choice(values, (5000, len(values))).mean(axis=1)
        interval = np.quantile(samples, [.025, .975]).tolist() if len(values) > 1 else None
        delta[k] = dict(mean=float(values.mean()), ci95=interval)
    return dict(reference=_summaries(a), candidate=_summaries(b), delta=delta)


if __name__ == '__main__':
    from .goal_v3snake import LearnedDraft
    print(json.dumps(compare(groups()['later'], LearnedDraft), indent=2))
