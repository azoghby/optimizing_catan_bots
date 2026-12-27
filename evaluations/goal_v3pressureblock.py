"""An opt-in production tie-break within the existing robber evaluator."""
from collections import Counter
from time import monotonic

from catanatron.models.enums import ActionType as T, RESOURCES

from bots.intelligence import production_rates, robber_scores
from bots.land_strategy import LandPlan
from .goal_auctionv22 import Candidate as Champion

BUDGET = .020


def leader(table, hero, production):
    """Gross pips before relocation, counting every city twice."""
    rivals = [s for s in table.seats if s.color != hero]
    if (len(rivals) != 3 or table.target_points != 10 or not table.plan_blocks
            or not 2 <= table.own_points <= 5 or table.initial or table.turn_color != hero
            or any(s.points >= 6 or (s.points >= 4 and s.dev_count)
                   or s.points + s.dev_count >= 7 or s.knights >= 2 or s.road_length >= 4
                   for s in rivals)):
        return
    income = {c: round(36 * sum(v)) for c, v in production.items()}
    top = max(rivals, key=lambda s: income[s.color])
    lead = income[top.color] - max(v for c, v in income.items() if c != top.color)
    if lead >= 4 and top.hand_size:
        return top.color, lead


def exposure(board, coord):
    tiles = board.map.land_tiles
    tile = tiles[coord]
    units = Counter()
    if tile.resource:
        for node in tile.nodes.values():
            if node in board.buildings:
                owner, kind = board.buildings[node]
                units[owner] += (6 - abs(7 - tile.number)) * (1 + (kind == 'CITY'))
    return units


def choose_close(original, options, scores, lead):
    """Protect resource dependence separately from the value of a theft."""
    def block(a):
        return scores[a._replace(value=(a.value[0], None))]

    old = scores[original]
    if old <= 0 or block(original) <= 0:
        return original
    # A high-value theft cannot buy permission to abandon a much better hex.
    choices = [a for a in options if block(a) >= .90 * block(original)
               and scores[a] - block(a) >= old - block(original) - .5]
    if choices:
        best = max(choices, key=scores.get)
        if old >= scores[best] >= old * (1 - min(.12, lead / 72)):
            return best
    return original


def redirect(hero, hand, board, actions, table, pressure, original, deadline):
    if (original.action_type != T.MOVE_ROBBER or original not in actions
            or original.value[1] is None or len(table.seats) != 4 or sum(hand) > 6
            or not table.bank or monotonic() >= deadline):
        return original
    seats = {s.color: s for s in table.seats}
    if hero not in seats or seats[hero].dev_count or not all(s.forecast for s in table.seats):
        return original
    income = production_rates(board, seats)
    target = leader(table, hero, income)
    if not target:
        return original
    rival, lead = target
    old, victim = original.value
    if (rival == victim or seats[rival].points < seats[victim].points
            or rival in exposure(board, old)):
        return original
    options = []
    for a in actions:
        if a.action_type != T.MOVE_ROBBER or a.value[1] != rival:
            continue
        coord = a.value[0]
        denied = exposure(board, coord)
        if hero in denied or denied[rival] < 3:
            continue
        tile = board.map.land_tiles[coord]
        # Do not credit a bank-short roll as if intact. On a short bank
        # a blockade can even restore production from a shared number.
        demand = sum(1 + (board.buildings[n][1] == 'CITY')
                     for t in board.map.land_tiles.values()
                     if t.number == tile.number and t.resource == tile.resource
                     for n in t.nodes.values() if n in board.buildings)
        if table.bank[RESOURCES.index(tile.resource)] >= demand:
            options.append(a)
    if not options or monotonic() >= deadline:
        return original
    # Same planning goal and pressure as bots.bot.choose. No-victim probes
    # extract just the block term and are never returned as legal choices.
    goal = (table.plan_type or LandPlan)(hero, hand, board, table,
                                        dict(zip(RESOURCES, income[hero]))).goal
    moves = [original, *options]
    probes = [a._replace(value=(a.value[0], None)) for a in moves]
    scores = robber_scores(board, hero, table, goal, hand, moves + probes, pressure)
    if monotonic() >= deadline:
        return original
    return choose_close(original, options, scores, lead)


class Candidate(Champion):
    LABEL = 'Auction V3 production-lead tie-break'

    def select_move(self, color, hand, board, actions, offered, table):
        original = super().select_move(color, hand, board, actions, offered, table)
        if original.action_type != T.MOVE_ROBBER:
            return original
        return redirect(color, hand, board, actions, table, getattr(self, 'pressure', None),
                        original, monotonic() + BUDGET)


def audit():
    """Replay through own turn twelve, without executing alternatives."""
    from pathlib import Path
    from random import Random
    from .goal_v3territory_audit import observed
    from .v3_memory import CachedSeat
    from .v3_restore import _action, _preflight, filtered, local

    cfg, pairs = _preflight(Path('.local/v3/panel1/v3trade'))
    if cfg['start'] != 131003000 or cfg['count'] != 128 or cfg['policies'][0] != 'auctionv22':
        raise ValueError('wrong control')
    totals, boards, elapsed = Counter(), set(), []
    engine = local.OpenHexEngine(Random(12))

    class Inspector(Candidate):
        def select_move(self, color, hand, board, actions, offered, table):
            base = Champion.select_move(self, color, hand, board, actions, offered, table)
            if base.action_type == T.MOVE_ROBBER:
                start = monotonic()
                new = redirect(color, hand, board, actions, table, getattr(self, 'pressure', None),
                               base, start + BUDGET)
                elapsed.append(1000 * (monotonic() - start))
                if new not in actions:
                    raise ValueError('illegal alternative')
                if leader(table, color, production_rates(board, [s.color for s in table.seats])):
                    totals['leader'] += 1
                if new != base:
                    changes.append((base, new))
            return base

    for pair in pairs:
        g = pair['games']['auctionv22']
        hero = g['hero']
        prefix = []
        for step, board, state, events in observed(g, 48):
            turn, actor, m = g['trace'][step]
            if actor == hero and m['type'] in ('moveRobber', 'playKnight'):
                view = filtered(state, hero)
                changes = []
                seat = CachedSeat(board, 'expert')
                seat.policy = Inspector
                if seat.decide(view, hero, prefix) != m:
                    raise ValueError(('changed original', g['seed'], step))
                totals['placements'] += 1
                if changes:
                    (base, new), = changes
                    probe = CachedSeat(board, 'expert')
                    probe.policy = Candidate
                    actual = probe.decide(view, hero, prefix)
                    if (actual == m or probe.target != new.value[1].name.lower()
                            or engine._validate(state, _action(actual, hero))):
                        raise ValueError('alternative did not reproduce')
                    totals['changed'] += 1
                    totals['knights'] += m['type'] == 'playKnight'
                    totals['early'] += turn <= 24
                    boards.add(g['seed'])
            prefix.extend(events)
    print('boards', len(boards), dict(totals), 'calls', len(elapsed), 'median/p95/max ms',
          [round(sorted(elapsed)[int(q * (len(elapsed)-1))], 3) for q in (.5, .95, 1.)])


if __name__ == '__main__':
    audit()
