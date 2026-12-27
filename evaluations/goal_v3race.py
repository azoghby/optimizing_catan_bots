"""Compete for a shared first expansion with the second free road."""
from collections import defaultdict
from math import exp, fsum
from time import monotonic

import numpy as np
from catanatron.models.enums import ActionType as T
from bots.opening_plan import OpeningDraft
from bots.trade_policy import PublicSeat
from .goal_auctionv22 import Candidate as Frozen


def model(state, hero):
    return OpeningDraft(state.board, hero, tuple(PublicSeat(c, 0, 0) for c in state.colors))


def pips(draft):
    return {n: round(36 * sum(rates.values()))
            for n, rates in draft.board.map.node_production.items()}


def corridors(board, color):
    """Free road ends and all buildable destinations within two further roads."""
    reached = {n for edge, owner in board.roads.items() if owner == color for n in edge}
    fronts = [reached & board.board_buildable_ids]
    for _ in range(2):
        onward = {v for u in reached for v in board.buildable_subgraph[u]
                  if v not in board.buildings and board.get_edge_color((u, v)) is None}
        fronts.append((onward - reached) & board.board_buildable_ids)
        reached = reached | onward
    return fronts


def survival(draft, pending=0):
    """Chance a corridor remains open after other pending return picks."""
    available = draft.available
    alive = dict.fromkeys(available, 1.)
    for actor in draft.snake[len(draft.board.buildings)+pending:]:
        score = draft.ranking(actor, draft.first, 0)
        best = max(score[i] for i in available)
        weights = {n: exp((score[n] - best) / .04) for n in available}
        total = fsum(weights.values())
        for n in available:
            alive[n] *= fsum(w for m, w in weights.items() if m not in draft.excludes[n]) / total
    return alive


def expected(routes, chances, values, blocked=()):
    """If we can afford k roads, take the best site requiring at most k."""
    best = result = 0.
    for nodes, chance in zip(routes, chances, strict=True):
        new = max((values[n] for n in nodes if n not in blocked), default=0.)
        result += max(0., new - best) * chance
        best = max(best, new)
    return result


def own_access(draft, node, values):
    first = draft.first[draft.color]
    rates = [draft.economy.expansion_chance(first, 12, k)[node] for k in (0, 1)]
    return expected(draft.expansion_routes(node), rates, values)


def pressure(draft, values):
    """Residual loss relative to each rival's best alternative. No double credit."""
    alive = survival(draft, 1)
    payoff = {n: values[n] * p for n, p in alive.items()}
    losses = dict.fromkeys(draft.available, 0.)
    homes = defaultdict(list)
    for n, (actor, _) in draft.board.buildings.items():
        homes[actor].append(n)
    for actor, pair in homes.items():
        if actor == draft.color or len(pair) != 2:
            continue
        first, second = pair
        routes = corridors(draft.board, actor)
        chances = [draft.economy.expansion_chance(first, 12, k)[second] for k in range(3)]
        free = expected(routes, chances, payoff)
        for n in losses:
            left = expected(routes, chances, payoff, draft.excludes[n])
            losses[n] = max(losses[n], free - left)
    return losses


def arrivals(economy, first, second, seat, roads=1):
    """First table roll on which a road plus settlement is funded on our turn."""
    turns = np.arange(seat, 16, 4)
    hand = (economy.futures[:, turns, first] + economy.futures[:, turns, second]
            + economy.starting[second])
    prices = np.minimum(economy.port_rates[first], economy.port_rates[second])
    balance = hand - (1 + roads, 1 + roads, 1, 1, 0)
    ready = (np.maximum(balance, 0) // prices).sum(axis=2) >= np.maximum(-balance, 0).sum(axis=2)
    return np.where(ready, turns + 1, 17).min(axis=1)


def race(draft, sites, values, ours, rivals):
    """Conditional value by route. Rivals can also win the same race."""
    result = {}
    for n in sites:
        payout = np.full(len(ours), values[n])
        threat = np.zeros(len(ours))
        for when, targets, later, extra in rivals:
            best = max((values[t] for t in targets), default=0.)
            backup = max((values[t] for t in targets - draft.excludes[n]), default=0.)
            if best <= backup:
                continue
            payout[when < ours] = 0.
            # A longer detour paid by the same horizon can replace a lost route.
            detour = max((values[t] for t in extra - draft.excludes[n]), default=0.)
            left = np.where(later <= 16, max(backup, detour), backup)
            lost = np.where((ours < when) & (when <= 16), best - left, 0.)
            threat = np.maximum(threat, lost)
        result[n] = float(np.mean(np.where((ours <= 16) & (payout > 0), payout + .5 * threat, 0.)))
    return result


def directions(draft, actions, home):
    board = draft.board
    old = corridors(board, draft.color)[1]
    options = {}
    for a in actions:
        middle, = set(a.value) - {home}
        onward = {n for n in board.buildable_subgraph[middle]
                  if n in draft.available and board.get_edge_color((middle, n)) is None}
        options[a] = old | onward
    return options


def road_scores(draft, actions):
    homes = defaultdict(list)
    for node, (c, _) in draft.board.buildings.items():
        homes[c].append(node)
    rivals = []
    for c, pair in homes.items():
        if len(pair) == 2:
            when = arrivals(draft.economy, *pair, draft.snake.index(c))
            if c == draft.color:
                ours = when
            else:
                _, targets, extra = corridors(draft.board, c)
                later = arrivals(draft.economy, *pair, draft.snake.index(c), roads=2)
                rivals.append((when, targets, later, extra))
    options = directions(draft, actions, homes[draft.color][1])
    gross = pips(draft)
    values = {n: chance * gross[n] for n, chance in survival(draft).items()}
    sites = set().union(*options.values())
    def scores(opponents):
        value = race(draft, sites, values, ours, opponents)
        return {a: max((value[n] for n in targets), default=0.) for a, targets in options.items()}
    return scores([]), scores(rivals)


def choose(original, free, contested):
    """Require the contest itself to improve a direction's relative value."""
    best = max(contested.values())
    picks = [a for a, value in contested.items() if best - value < 1e-9]
    if len(picks) != 1:
        return original
    chosen, = picks
    gain = best - contested[original]
    extra = gain - (free[chosen] - free[original])
    if gain >= .5 and extra >= .5 and free[chosen] >= free[original] - 1:
        return chosen
    return original


class Candidate(Frozen):
    LABEL = 'V3 contested expansion'

    def decide(self, game, playable_actions):
        original = super().decide(game, playable_actions)
        s = game.state
        if (s.is_initial_build_phase and game.vps_to_win == 10 and len(s.colors) == 4
                and 6 <= len(s.board.buildings) <= 8 and original.action_type == T.BUILD_ROAD
                and sum(c == self.color for c, _ in s.board.buildings.values()) == 2):
            start = monotonic()
            choice = choose(original, *road_scores(model(s, self.color), playable_actions))
            if monotonic() - start < .075 and choice in playable_actions:
                return choice
        return original


def opening(g, rotate=False):
    """Convert just the sixteen archived setup actions, optionally rotated 120°."""
    from .v3_build_report import layout
    def orient(v):
        return dict(x=v['y'], y=v['z'], z=v['x']) if rotate else v

    b = layout(g['seed'], g['board_id'])
    board = dict(tiles=[dict(t, location=orient(t['hex'])) for t in b['tiles']],
                 ports=[dict(p, vertices=list(map(orient, p['edge']))) for p in b['ports']])
    events = []
    for t, c, m in g['trace'][:16]:
        if t != 0:
            raise ValueError('invalid setup')
        if m['type'] == 'placeInitialSettlement':
            events.append(dict(player=c, type='setupSettlementPlaced', vertex=orient(m['vertex'])))
        elif m['type'] == 'placeInitialRoad':
            events.append(dict(player=c, type='setupRoadPlaced', vertices=list(map(orient, m['edge']))))
        else:
            raise ValueError('unexpected action')
    return dict(turnOrder=['red','blue','white','orange'], board=board, events=events)


def audit(extended=False):
    from pathlib import Path
    from statistics import mean
    from .r_elite import project_setup, geometry_for, color, xyz
    from .v3_restore import _preflight

    source = 'trade256' if extended else 'panel1/v3trade'
    cfg, pairs = _preflight(Path('.local/v3') / source)
    start, count = (131006000, 256) if extended else (131003000, 128)
    if (cfg['start'], cfg['count'], cfg['policies'][0]) != (start, count, 'auctionv22'):
        raise ValueError('wrong source')
    stats = defaultdict(list)
    for pair in pairs:
        g = pair['games']['auctionv22']
        hero = color(g['hero'])
        original = opening(g)
        geo = geometry_for(original['board'])
        for game, actual in (() if extended else project_setup(original)):
            if actual.color != hero or actual.action_type != T.BUILD_SETTLEMENT:
                continue
            state, actions, n = game.state, game.playable_actions, actual.value
            if Frozen(hero).decide(game, actions) != actual:
                raise ValueError(('incumbent changed', g['seed']))
            draft = model(state, hero)
            values = pips(draft)
            if hero not in draft.first:
                ret = {m: mean(values[j] for j, _ in draft.return_options(m)) for m in draft.available}
                expected_pair = {m: values[m] + r for m, r in ret.items()}
                stats['projected_second_gap'].append(max(ret.values()) - ret[n])
                stats['pair_gap'].append(max(expected_pair.values()) - expected_pair[n])
                stats['projected_second'].append(ret[n])
                stats['anchor'].append(values[n])
                continue
            access = {m: own_access(draft, m, values) for m in draft.available}
            stats['second'].append(values[n])
            stats['second_gap'].append(max(values[m] for m in draft.available) - values[n])
            stats['access_gap'].append(max(access.values()) - access[n])
            if len(state.board.buildings) not in (5, 6):
                continue
            loss = pressure(draft, values)
            stats['denial_gap'].append(max(loss.values()) - loss[n])
        if g['seat'] == 3:
            continue
        rotated = opening(g, True)
        geo2 = geometry_for(rotated['board'])
        def turn(edge):
            vertices = [xyz(geo.vertices[i]) for i in edge]
            return frozenset(geo2.nodes[y, z, x] for x, y, z in vertices)
        def probe(doc):
            for game, actual in project_setup(doc):
                if (actual.color != hero or actual.action_type != T.BUILD_ROAD
                        or len(game.state.board.buildings) < 6):
                    continue
                moves = game.playable_actions
                start = monotonic()
                choice = Candidate(hero).decide(game, moves)
                stats['ms'].append(1000 * (monotonic() - start))
                free, contested = road_scores(model(game.state, hero), moves)
                base = Frozen(hero).decide(game, moves)
                if choice not in moves or choice != choose(base, free, contested):
                    raise ValueError('incorrect substitution')
                if doc is original and base != actual:
                    raise ValueError('changed historical action')
                return base, choice, free, contested
            raise ValueError('missing road')
        a, choice, free, contested = probe(original)
        stats['priced'].append(any(abs(free[k] - contested[k]) > 1e-8 for k in free))
        if a != choice:
            stats['free_delta'].append(free[choice] - free[a])
            stats['contested_delta'].append(contested[choice] - contested[a])
            print('change', g['seed'], g['seat'], a.value, choice.value)
        a2, actual2, free2, contested2 = probe(rotated)
        stats['base_match'].append(turn(a.value) == frozenset(a2.value))
        stats['trigger_match'].append((a != choice) == (a2 != actual2))
        for scores, other in ((free, free2), (contested, contested2)):
            mapped = {frozenset(k.value): v for k, v in other.items()}
            if any(abs(mapped[turn(k.value)] - v) > 1e-8 for k, v in scores.items()):
                raise ValueError('orientation changed pressure')
        stats['rotation_match'].append(turn(choice.value) == frozenset(actual2.value))
    for k, vals in stats.items():
        print(k, len(vals), 'positive', sum(x > 1e-8 for x in vals),
              'mean/max', round(mean(vals), 3), round(max(vals), 3))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--extended', action='store_true', help='trade256 road-only replication')
    audit(parser.parse_args().extended)
