"""Isolated one-round city plan before the first development purchase."""
from collections import Counter
from time import monotonic

from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import ActionPrompt as P, ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT
from bots.turn_search import fund
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import history
from .goal_v2growth import growth_trade
from .goal_v3expand import funded, targets
from .goal_v3plan import projects
from .hexbridge.position import bundle
from .hexbridge.replay import BUILD_COSTS

DRAW = T.BUY_DEVELOPMENT_CARD
MAIN = (DRAW, T.END_TURN, T.OFFER_TRADE, T.MARITIME_TRADE)
REPLIES = (T.ACCEPT_TRADE, T.COUNTER_TRADE)
BUDGET = .020


def reserve(hand, limit):
    """Recognizable from a filtered end-turn hand, even after the seat reloads."""
    return (sum(hand) < min(7, limit) and all(h >= d for h, d in zip(hand, DEVELOPMENT))
            and 1 <= sum(max(c - h, 0) for c, h in zip(CITY, hand)) <= 2)


def window(events, name, hand, limit, active):
    """0 = available, 1 = first qualifying end through next turn, None = closed."""
    held = Counter()
    homes = rolls = ends = 0
    start = None
    for e in events:
        k, who = e['type'], e.get('player')
        if k in ('playerLeft', 'gameWon'):
            return
        if who == name:
            if k in ('cityBuilt', 'settlementBuilt', 'devCardBought'):
                return
            if k == 'setupSettlementPlaced':
                homes += 1
            elif k == 'diceRolled':
                if rolls != ends:
                    return
                rolls += 1
            elif k == 'turnEnded':
                if rolls != ends + 1 or start is not None:
                    return
                ends += 1
                if reserve(bundle(held), limit):
                    start = ends
            elif k == 'setupResourcesGranted':
                held.update(e['resources'])
            elif k == 'roadBuilt':
                held.subtract(BUILD_COSTS[k])
            elif k == 'resourcesDiscarded':
                held.subtract(e['resources'])
            elif k in ('tradeExecuted', 'bankTradeExecuted'):
                held.subtract(e['offering'])
                held.update(e['requesting'])
        if k == 'resourcesProduced':
            held.update(e['production'].get(name, {}))
        elif k == 'resourceStolen' and name in (who, e['target']):
            if not e.get('resource'):
                return
            held[e['resource']] += 1 if who == name else -1
        elif k == 'monopolyPlayed':
            held[e['resource']] -= e.get('collected', {}).get(name, 0)
        elif k == 'tradeExecuted' and e['partner'] == name:
            held.subtract(e['requesting'])
            held.update(e['offering'])
        if any(n < 0 for n in held.values()):
            return
    if (homes != 2 or rolls != ends + int(active) or bundle(held) != hand
            or not 1 <= (start or rolls) <= 6):
        return
    return int(start is not None)


def alternative(bot, game, actions, move, deadline):
    s, h, k = game.state, bot.color, move.action_type
    if (k not in MAIN + REPLIES or game.vps_to_win != 10 or len(s.colors) != 4
            or s.is_initial_build_phase or s.is_road_building or s.is_discarding
            or s.current_color() != h or sf.get_actual_victory_points(s, h) != 2
            or sf.get_dev_cards_in_hand(s, h) or sf.get_played_dev_cards(s, h)
            or monotonic() >= deadline):
        return
    active = s.colors[s.current_turn_index] == h
    if active:
        if (k not in MAIN or s.current_prompt != P.PLAY_TURN or s.is_resolving_trade
                or not sf.player_has_rolled(s, h) or not any(a.action_type == T.END_TURN for a in actions)):
            return
    elif k not in REPLIES or s.current_prompt != P.DECIDE_TRADE or not bot.CONTINUE:
        return
    if not is_valid_action(actions, s, move):
        return
    memory = getattr(bot, '_observed', None)
    if (not memory or not memory.matches(game) or memory.index != len(s.action_records)
            or not memory.worlds or any(sf.get_visible_victory_points(s, c)
            + sf.player_num_dev_cards(s, c) >= 7 for c in s.colors if c != h)):
        return
    hand, bank = tuple(sf.get_player_freqdeck(s, h)), tuple(s.resource_freqdeck)
    if sum(hand) > 12 or min(hand + bank) < 0:
        return
    try:
        phase = window(bot._messages, h.name.lower(), hand, s.discard_limit, active)
    except (AttributeError, KeyError, TypeError, ValueError):
        return
    if phase is None or (phase and not bot.CONTINUE):
        return
    prices = rates(s.board, h)
    if not phase:
        if not active or k != DRAW or not reserve(hand, s.discard_limit) or not s.development_listdeck:
            return
        left = tuple(n - d for n, d in zip(hand, DEVELOPMENT))
        stock = tuple(n + d for n, d in zip(bank, DEVELOPMENT))
        if shortage(left, CITY, prices, stock) - shortage(hand, CITY, prices, bank) < 2:
            return
    if any(c != DEVELOPMENT and (c != CITY or not phase) and funded(hand, bank, prices, c)
           for c in projects(s, h)):
        return  # Never displace a funded settlement or a linked build.
    options = list(targets(s, h))
    best = max((t.pips for t in options if t.cost == CITY), default=0)
    if (best < 10 or monotonic() >= deadline
            or any(t.cost != CITY and t.safety < 1 and shortage(hand, t.cost, prices, bank) <= 1
                   for t in options)):
        return
    if not phase:
        return next(a for a in actions if a.action_type == T.END_TURN)
    if not active:
        after = exchange(hand, move.value[5:10], move.value[:5])
        if (min(after) < 0 or sum(hand) > s.discard_limit or
                shortage(after, CITY, prices, bank) <= shortage(hand, CITY, prices, bank)):
            return
        if any(c not in (CITY, DEVELOPMENT) and funded(after, bank, prices, c)
               for c in projects(s, h)):
            return
        return next((a for a in actions if a.action_type == T.REJECT_TRADE), None)
    paid = fund(CITY, hand, bank, prices, (0,) * 5)
    if paid:
        if paid[2] is not None:
            return next((a for a in actions if a.action_type == T.MARITIME_TRADE and a.value == paid[2]), None)
        sites = {t.node for t in options if t.cost == CITY and t.pips == best}
        return next((a for a in actions if a.action_type == T.BUILD_CITY and a.value in sites), None)
    if (bot.limit == 0 or history(s, h) or monotonic() >= deadline):
        return
    # First bid only, for exact missing inputs with a single plausible supplier.
    # Confirmation and all subsequent negotiations remain with Auction.
    bid = growth_trade(game, h, memory, hand, [(CITY, best / 36)])
    if bid and is_valid_action(actions, s, bid):
        return bid


class Candidate(Champion):
    LABEL = 'V3 one-round city plan'
    CONTINUE = True
    plan_expired = None

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        deadline = monotonic() + BUDGET
        option = alternative(self, game, playable_actions, move, deadline)
        if monotonic() >= deadline:
            if self.plan_expired is not None:
                self.plan_expired()
            return move
        return option if option is not None else move


def audit():
    """First changes on historical controls. No candidate moves are executed."""
    from pathlib import Path
    from random import Random
    from .goal_v3territory_audit import observed
    from .v3_memory import CachedSeat
    from .v3_restore import _action, _preflight, filtered, local

    engine = local.OpenHexEngine(Random(77))
    for folder, seed, n in [('panel1/v3trade', 131003000, 128), ('trade256', 131006000, 256)]:
        cfg, pairs = _preflight(Path('.local/v3') / folder)
        if (cfg['start'], len(pairs), cfg['policies'][0]) != (seed, n, 'auctionv22'):
            raise ValueError('unexpected source')
        counts, times = Counter(), []
        for pair in pairs:
            g = pair['games']['auctionv22']
            hero = g['hero']
            prefix, carried = [], False
            for j, board, state, events in observed(g, 28):
                turn, actor, m = g['trace'][j]
                kind = m['type']
                if actor == hero and kind in ('buildSettlement', 'buildCity'):
                    break
                if (actor == hero and not state.pending_action
                        and (carried or kind in ('buyDevCard', 'endTurn'))):
                    view = filtered(state, hero)
                    held = bundle(next(p['hand'] for p in view['players'] if p['color'] == hero))
                    entry = turn <= 24 and kind in ('buyDevCard', 'endTurn') and reserve(held, 7)
                    if entry or carried:
                        results = []

                        class Inspect(Candidate):
                            def decide(self, game, actions):
                                original = Champion.decide(self, game, actions)
                                start = monotonic()
                                option = alternative(self, game, actions, original, start + BUDGET)
                                times.append(1000 * (monotonic() - start))
                                results.append((option, self._observed is not None))
                                return original

                        seat = CachedSeat(board, 'expert')
                        seat.policy = Inspect
                        original = seat.decide(view, hero, prefix)
                        if original != m:
                            raise ValueError(('drift', g['seed'], j))
                        if entry and not carried:
                            counts['candidate_' + kind] += 1
                        if any(not reliable for _, reliable in results):
                            counts['missing_memory'] += 1
                        if any(option is not None for option, _ in results):
                            test = CachedSeat(board, 'expert')
                            test.policy = Candidate
                            changed = test.decide(view, hero, prefix)
                            if changed != m:
                                if engine._validate(state, _action(changed, hero)):
                                    raise ValueError('invalid alternative')
                                counts['follow_' + changed['type'] if carried else 'entry'] += 1
                                break
                        if kind == 'endTurn':
                            if carried:
                                break
                            carried = True
                if actor == hero and kind == 'buyDevCard':
                    break
                prefix.extend(events)
        print(folder, dict(counts), 'extra median/p95/max ms',
              [round(sorted(times)[int(q*(len(times)-1))], 3) for q in (.5, .95, 1.)])


if __name__ == '__main__':
    audit()
