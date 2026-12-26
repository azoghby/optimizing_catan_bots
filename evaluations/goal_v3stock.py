"""Experimental own-turn proof for building sequences that restock the bank."""
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.endgame import rates
from bots.turn_search import BUILD_COSTS
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_rproof import finish
from .goal_v2win import lines, secure

# At most two roads followed by two buildings in the bounded witness set.
MAXIMUM = (4, 4, 2, 4, 6)


def payments(hero, hand, bank, prices, pieces):
    """Reserve every recipe first, then import just in time for each build.

    Price all trades at current rates. The only supported settlement sequences
    with a later payment are checked for port changes by the caller.
    """
    hand, stock = list(hand), list(bank)
    costs = [BUILD_COSTS[a.action_type] for a in pieces]
    remaining = list(map(sum, zip(*costs)))
    steps = []
    for cost, move in zip(costs, pieces, strict=True):
        for i, needed in enumerate(cost):
            while hand[i] < needed:
                donor = next((r for r in range(5) if hand[r] >= remaining[r] + prices[r]), None)
                if donor is None or not stock[i]:
                    return
                n = prices[donor]
                trade = (RESOURCES[donor],) * n + (None,) * (4 - n) + (RESOURCES[i],)
                steps.append(Action(hero, T.MARITIME_TRADE, trade))
                hand[donor] -= n
                stock[donor] += n
                hand[i] += 1
                stock[i] -= 1
        steps.append(move)
        for i, n in enumerate(cost):
            remaining[i] -= n
            hand[i] -= n
            stock[i] += n
    return tuple(steps)


def witness(state, hero, actions, gap, *, deadline=None):
    """Find the first legal step of a currently provable stock-dependent win."""
    if (not 1 <= gap <= 4 or state.is_initial_build_phase or state.is_road_building
            or state.current_color() != hero or state.colors[state.current_turn_index] != hero
            or not sf.player_has_rolled(state, hero)):
        return
    if deadline is not None and monotonic() >= deadline:
        return
    stock = tuple(state.resource_freqdeck)
    if all(n >= cap for n, cap in zip(stock, MAXIMUM)):
        return
    cancel = next((a for a in actions if a.action_type == T.CANCEL_TRADE), None)
    if cancel is None and not any(a.action_type == T.END_TURN for a in actions):
        return
    held = tuple(sf.get_player_freqdeck(state, hero))
    cases = [(None, held)]
    if cancel is not None:
        cases.extend((a, exchange(held, a.value[:5], a.value[5:10]))
                     for a in actions if a.action_type == T.CONFIRM_TRADE)
    cases = [(a, h) for a, h in cases if min(h) >= 0 and sum(h) >= 4
             and any(n + b < cap for n, b, cap in zip(h, stock, MAXIMUM))]
    if not cases:
        return
    prices = rates(state.board, hero)
    for confirmation, cards in cases:
        # At most two points remain. If only a double upgrade can run
        # into a stock shortage, roads cannot help execute those upgrades.
        double_only = gap <= 2 and all(h+b >= need for h,b,need in
                                      zip(cards,stock,(4,4,2,3,3)))
        for line in lines(state, hero, gap, sum(cards), 0 if double_only else 2):
            if deadline is not None and monotonic() >= deadline:
                return
            if len(line.actions) < 2 or any(a.action_type not in BUILD_COSTS for a in line.actions):
                continue
            if not any(h + b < n for h, b, n in zip(cards, stock, line.cost)):
                continue
            if shortage(cards, line.cost, prices, MAXIMUM):
                continue
            if any(a.action_type == T.BUILD_SETTLEMENT and any(
                    a.value in ports for ports in state.board.map.port_nodes.values())
                   for a in line.actions[:-1]):
                continue
            plan = payments(hero, cards, stock, prices, line.actions)
            if not plan:
                continue
            if confirmation is not None:
                return confirmation
            if cancel is not None:
                return cancel
            if plan[0] in actions:
                return plan[0]


class Candidate(Frozen):
    LABEL = 'Auction V3 staged bank payments'

    def decide(self, game, playable_actions):
        state, hero = game.state, self.color
        if game.vps_to_win == 10 and len(state.colors) == 4:
            gap = 10 - sf.get_actual_victory_points(state, hero)
            deadline = monotonic() + .035
            step = witness(state, hero, playable_actions, gap, deadline=deadline)
            if step is not None:
                # Preserve either frozen proof before taking a newly certified line.
                old = finish(state, hero, playable_actions, gap) or secure(self, game, playable_actions)
                if (old is None or old.action_type == T.OFFER_TRADE) and monotonic() < deadline:
                    self.last_search = None
                    return step
        return super().decide(game, playable_actions)
