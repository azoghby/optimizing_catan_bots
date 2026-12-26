"""Filtered draw vs save prompts. No policy overrides and no future outcomes."""
from collections import Counter
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import ActionPrompt, ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT
from bots.player import unseen_development
from .goal_rfund import production
from .goal_rproof import finish
from .goal_v3expand import funded, targets
from .goal_v3plan import outcomes, projects
from .hexbridge.position import bundle
from .hexbridge.replay import BUILD_COSTS

KEYS = ('incumbent_draw', 'points', 'rival_visible', 'cards', 'income_pips',
        'army_gap', 'unseen_vp_share', 'deck_size', 'city_quality', 'site_quality',
        'save_city', 'draw_city', 'save_site', 'draw_site',
        'save_best', 'draw_best', 'save_discard', 'draw_discard')
DRAW = T.BUY_DEVELOPMENT_CARD
END = T.END_TURN


def _recipe(hand):
    return all(h >= d for h, d in zip(hand, DEVELOPMENT))


def _fresh(s, hero, hand, memory, *, first_only=False):
    """Optionally stop after any prior small-hand purchase or affordable pass."""
    rolls = sum(r.action.color == hero and r.action.action_type == T.ROLL for r in s.action_records)
    if memory is None:
        return (rolls == 1 and sum(r.action.color == hero and r.action.action_type == T.BUILD_SETTLEMENT
                                  for r in s.action_records) == 2
                and not any(r.action.color == hero and
                            (r.action.action_type == END or (first_only and r.action.action_type == DRAW))
                            for r in s.action_records))
    events = getattr(memory, '_messages', memory)
    if not isinstance(events, (list, tuple)):
        return False
    cards, name = Counter(), hero.name.lower()
    homes = ends = dice = 0
    prior = False
    for e in events:
        kind, actor = e['type'], e.get('player')
        if kind in ('playerLeft', 'gameWon'):
            return False
        if actor == name:
            # Test before subtracting a purchase. This conservative proxy skips
            # later chances even if an earlier prompt failed a tactical gate.
            if (first_only and kind in ('devCardBought', 'turnEnded')
                    and sum(cards.values()) < min(7, s.discard_limit) and _recipe(bundle(cards))):
                return False
            if kind == 'setupSettlementPlaced':
                homes += 1
            elif kind == 'diceRolled':
                dice += 1
            elif kind == 'turnEnded':
                prior = _recipe(bundle(cards))
                ends += 1
            elif kind in BUILD_COSTS:
                cards.subtract(BUILD_COSTS[kind])
            elif kind in ('setupResourcesGranted', 'yearOfPlentyPlayed'):
                cards.update(e['resources'])
            elif kind == 'resourcesDiscarded':
                cards.subtract(e['resources'])
            elif kind in ('bankTradeExecuted', 'tradeExecuted'):
                cards.subtract(e['offering'])
                cards.update(e['requesting'])
        if kind == 'tradeExecuted' and e['partner'] == name:
            cards.subtract(e['requesting'])
            cards.update(e['offering'])
        elif kind == 'resourcesProduced':
            cards.update(e['production'].get(name, {}))
        elif kind == 'monopolyPlayed':
            take = e.get('collected', {})
            cards[e['resource']] += sum(take.values()) if actor == name else -take.get(name, 0)
        elif kind == 'resourceStolen' and name in (actor, e['target']):
            if not e.get('resource'):
                return False
            cards[e['resource']] += 1 if actor == name else -1
        if any(n < 0 for n in cards.values()):
            return False
    return homes == 2 and ends + 1 == dice == rolls and bundle(cards) == hand and not prior


def _quality(s, hero):
    """Only remaining pieces and actual settlements can be upgraded."""
    pieces = Counter(k for c, k in s.board.buildings.values() if c == hero)
    values = {}
    for t in targets(s, hero):
        if t.cost == CITY:
            if pieces['CITY'] >= 4 or s.board.buildings[t.node] != (hero, 'SETTLEMENT'):
                continue
        elif pieces['SETTLEMENT'] >= 5:
            continue
        values[t.cost] = max(values.get(t.cost, 0.), t.pips * t.safety)
    return values


def _forecast(law, hand, bank, limit, prices, values, deadline=None):
    states = outcomes(law, hand, bank, limit, deadline=deadline)
    if states is None:
        return
    city = site = best = 0.
    for i, ((cards, stock), mass) in enumerate(states.items()):
        if deadline is not None and i%16==0 and monotonic()>=deadline:
            return
        upgrade = expand = 0.
        for cost, quality in values.items():
            if funded(cards, stock, prices, cost):
                if cost == CITY:
                    upgrade = quality
                else:
                    expand = max(expand, quality)
        city += mass * bool(upgrade)
        site += mass * bool(expand)
        best += mass * max(upgrade, expand)
    total = 36**4
    return city / total, site / total, best / total, 1 - sum(states.values()) / total


def fork(game, hero, actions, incumbent_move, memory=None, *, deadline=None, first_only=False):
    """Expose one legal alternative and fixed draw/save features, or abstain."""
    if deadline is not None and monotonic()>=deadline:
        return
    s = game.state
    if (game.vps_to_win != 10 or len(s.colors) != 4 or s.is_initial_build_phase
            or s.is_discarding or s.is_road_building or s.is_resolving_trade
            or s.current_prompt != ActionPrompt.PLAY_TURN or s.current_color() != hero
            or s.colors[s.current_turn_index] != hero or not sf.player_has_rolled(s, hero)
            or not s.development_listdeck or incumbent_move not in actions
            or incumbent_move.action_type not in (DRAW, END)):
        return
    if any(a.color != hero or a.action_type.name.startswith('PLAY_')
           or a.action_type in (T.CONFIRM_TRADE, T.CANCEL_TRADE) for a in actions):
        return
    draw = incumbent_move.action_type == DRAW
    other = END if draw else DRAW
    alternative = next((a for a in actions if a.action_type == other), None)
    points = sf.get_actual_victory_points(s, hero)
    hand, bank = tuple(sf.get_player_freqdeck(s, hero)), tuple(s.resource_freqdeck)
    if (alternative is None or not 2 <= points <= 6 or sum(hand) >= min(7, s.discard_limit)
            or not _recipe(hand) or min(bank) < 0):
        return
    try:
        if not _fresh(s, hero, hand, memory, first_only=first_only):
            return
    except (AttributeError, KeyError, TypeError, ValueError):
        return  # A missing actor-visible transfer cannot support a hold.
    rivals = [c for c in s.colors if c != hero]
    visible = max(sf.get_visible_victory_points(s, c) for c in rivals)
    pool = unseen_development(s, hero)
    if (min(pool) < 0 or sum(pool) < len(s.development_listdeck)
            or any(sf.get_visible_victory_points(s, c) + min(pool[1], sf.player_num_dev_cards(s, c)) >= 9
                   for c in rivals)):
        return
    # With <=6 cards, no playable dev and >=4 points left, even a paid
    # settlement and road title cannot win. Also invoke the incumbent proof.
    if points == 6 and finish(s, hero, actions, 4):
        return
    prices = rates(s.board, hero)
    if any(c != DEVELOPMENT and funded(hand, bank, prices, c) for c in projects(s, hero)):
        return
    values = _quality(s, hero)
    if not values:
        return
    law = production(s.board, hero)
    save = _forecast(law, hand, bank, s.discard_limit, prices, values, deadline=deadline)
    if save is None or save[3] > .20 or save[2] <= 0:
        return
    left = tuple(h - d for h, d in zip(hand, DEVELOPMENT))
    stock = tuple(b + d for b, d in zip(bank, DEVELOPMENT))
    buy = _forecast(law, left, stock, s.discard_limit, prices, values, deadline=deadline)
    if buy is None or save[2] <= buy[2]:
        return
    income = sum(weight * sum(n for _, n, _, _ in claims) for claims, weight in law)
    need = max(3, 1 + max(sf.get_played_dev_cards(s, c, 'KNIGHT') for c in rivals))
    gap = max(0, need - sf.get_played_dev_cards(s, hero, 'KNIGHT')
              - sf.get_dev_cards_in_hand(s, hero, 'KNIGHT'))
    return alternative, [int(draw), points, visible, sum(hand), income, gap,
                         pool[1] / sum(pool), len(s.development_listdeck), values.get(CITY, 0.),
                         max((v for c, v in values.items() if c != CITY), default=0.),
                         *[x for pair in zip(save, buy) for x in pair]]


def audit():
    """Dry replay only the two completed development archives, controls only."""
    from pathlib import Path
    from random import Random
    from time import perf_counter

    from catanatron.models.actions import generate_playable_actions

    from .goal_v3territory_audit import observed
    from .hexbridge.position import Geometry, color
    from .v3_restore import _action, _preflight, filtered, local

    validator = local.OpenHexEngine(Random(1))
    kinds = {'buyDevCard': DRAW, 'endTurn': END}
    for folder, first, count in [('panel1/v3trade', 131003000, 128), ('trade256', 131006000, 256)]:
        cfg, pairs = _preflight(Path('.local/v3') / folder)
        if (cfg['policies'] != ['auctionv22', 'v3trade'] or cfg['start'] != first
                or cfg['count'] != count or len(pairs) != count):
            raise ValueError('unexpected comparison')
        stats, elapsed = Counter(), []
        for pair in pairs:
            g = pair['games']['auctionv22']
            name = g['hero']
            hero, geometry, history, found = color(name), None, [], False
            for index, board, state, events in observed(g, g['turns']):
                _, actor, move = g['trace'][index]
                kind = move['type']
                if (actor == name and kind in kinds and not state.trades
                        and not state.pending_action and state.current_player.value == name):
                    view = filtered(state, name)
                    me = next(p for p in view['players'] if p['color'] == name)
                    if _recipe(bundle(me['hand'])):
                        geometry = geometry or Geometry(board)
                        game = geometry.project(view, name, history)
                        game.state.current_prompt = ActionPrompt.PLAY_TURN
                        game.playable_actions = actions = generate_playable_actions(game.state)
                        inc = next(a for a in actions if a.action_type == kinds[kind])
                        stats['considered'] += 1
                        start = perf_counter()
                        choice = fork(game, hero, actions, inc, history)
                        ms = (perf_counter() - start) * 1000
                        if choice:
                            alt, x = choice
                            other = next(k for k, t in kinds.items() if t == alt.action_type)
                            if validator._validate(state, _action({'type': other}, name)):
                                raise ValueError('bad alternative')
                            elapsed.append(ms)
                            stats[kind] += 1
                            stats['points_' + str(x[1])] += 1
                            stats['first_' + kind] += int(not found)
                            stats['sites'] += x[12] > x[13]
                            stats['cities'] += x[10] > x[11]
                            found = True
                history.extend(events)
            stats['boards'] += found
        print(folder, dict(stats), 'eligible ms p50/p95/max',
              [round(sorted(elapsed)[int(p*(len(elapsed)-1))], 2) for p in (.5, .95, 1)])


if __name__ == '__main__':
    audit()
