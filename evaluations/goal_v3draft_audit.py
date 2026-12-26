"""python -m evaluations.goal_v3draft_audit. Opening projections only."""
from time import perf_counter

import numpy as np

from .goal_v3draft import CITY, DEV, EXPANSION, T, board_data, funding, hands, options
from .goal_v3reply_audit import groups
from .r_elite import early_play, features, project_setup


def profile(f):
    return max(f['wood'], f['wheat']) >= 7, f['sheep'] <= 2


def reach(board, hero, first, nodes, seat, dice):
    payouts, rates, _ = board_data(board, hero)
    hand = hands(payouts, first, nodes, seat, dice)[0]
    prices = np.minimum(rates[first], rates[nodes])
    city, expand, dev = [funding(hand, prices, c) for c in (CITY, EXPANSION, DEV)]
    direct = city[0] | expand[0]
    ready = city[1] | expand[1]
    return np.stack([ready.mean(axis=0), ready[-1], direct[-1], city[1][-1],
                     expand[1][-1], dev[1][-1], ready[-1] & ~direct[-1]], axis=-1)


def audit(docs, focus=False):
    rows, associations, elapsed = [], [], []
    for d in docs:
        held = np.array([[e['die1'] + e['die2'] for e in d['events']
                          if e['type'] == 'diceRolled'][:16]])
        if held.shape != (1, 16):
            raise ValueError('missing rolls')
        names = {p['color']: p['name'] for p in d['players']}
        block = []
        for game, action in project_setup(d):
            state, hero = game.state, action.color
            who = hero.name.lower()
            board = state.board
            if (action.action_type != T.BUILD_SETTLEMENT or len(board.buildings) < 4
                    or (focus and names[who] != 'AuctionV22')):
                continue
            first, = [n for n, (c, _) in board.buildings.items() if c == hero]
            f = features(board, [first, action.value])
            early = early_play(d, who, 16)
            associations.append((*profile(f), early['deals'], early['bank'],
                                 early['received']['sheep'], f['pips']))
            start = perf_counter()
            scores = options(state, hero, game.playable_actions, ablate=True)
            elapsed.append(1000 * (perf_counter() - start))
            nodes = [max(scores, key=lambda row: row[i])[0].value for i in (1, 2, 3, 4)]
            if focus and nodes[0] != action.value:
                raise AssertionError((d['gameId'], action, nodes))
            # Only now score on the held historical rolls.
            metric = reach(board, hero, first, nodes, state.colors.index(hero), held)
            pips = [features(board, [first, n])['pips'] for n in nodes]
            block.append(np.c_[metric, pips, np.array(nodes) != nodes[0], np.array(nodes) != nodes[1]])
        if len(block) != (1 if focus else 4):
            raise ValueError('incomplete setup')
        rows.append(block)
    a = np.array(associations)
    for high in (0, 1):
        for low in (0, 1):
            group = a[(a[:, 0] == high) & (a[:, 1] == low)]
            if len(group):
                print('high, low, n, deals, bank, sheep, pips', high, low, len(group),
                      group[:, 2:].mean(axis=0))
    print('p50/95 with ablation', np.percentile(elapsed, [50, 95]))
    x = np.array(rows)
    print('means', x.mean(axis=(0, 1)))
    delta = x[:, :, 1] - x[:, :, 0]
    print('changed picks, games', delta[..., -2].sum(), delta[..., -2].any(axis=1).sum())
    print('open changes', x[:, :, 2, -2].sum())
    print('ablation changes vs candidate', x[:, :, 3, -1].sum())
    print('paired mean', delta.mean(axis=(0, 1)))
    games = delta.mean(axis=1)
    rng = np.random.default_rng(541)
    means = np.vstack([games[rng.integers(len(games), size=len(games))].mean(axis=0)
                       for _ in range(5000)])
    print('interval', np.percentile(means, [2.5, 97.5], axis=0))


if __name__ == '__main__':
    archives = groups()
    for key in ('later', 'diagnostic'):
        print(key)
        audit(archives[key], key == 'diagnostic')
