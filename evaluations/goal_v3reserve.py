"""Off-turn experiment protecting the option to win with two city upgrades."""
from dataclasses import dataclass
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_rfund import production
from .goal_v2threat import army_possible
from .goal_v2win import lines
from .goal_v3plan import outcomes

TWO_CITIES = tuple(2 * n for n in CITY)


@dataclass(frozen=True)
class Chance:
    two_cities: float
    any_finish: float


def two_cities(cards,prices,bank):
    # Reserve both costs. The first payment restocks ore and wheat for
    # imports before the second city. Each initial deficit must fit the bank.
    replenished = tuple(b+c for b,c in zip(bank,CITY))
    return not shortage(cards,TWO_CITIES,prices,replenished)


def value(distribution, prices, menu, rolls, deadline):
    """An outcome that pays for multiple finishes counts once."""
    cities = wins = 0
    for i, ((cards, bank), weight) in enumerate(distribution.items()):
        if i % 16 == 0 and monotonic() >= deadline:
            return None
        if two_cities(cards,prices,bank):
            cities += weight
            wins += weight
        elif any(not shortage(cards, cost, prices, bank) for cost in menu):
            wins += weight
    return Chance(cities / 36**rolls, wins / 36**rolls)


def compare(state, hero, move, deadline):
    """Estimate protected finish mass through the observer's next roll."""
    if move.action_type not in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
        return
    rolls = (state.colors.index(hero) - state.current_turn_index) % 4
    if (not rolls or sf.get_actual_victory_points(state, hero) != 8
            or monotonic() >= deadline):
        return
    own = [kind for c, kind in state.board.buildings.values() if c == hero]
    if own.count('SETTLEMENT') < 2 or own.count('CITY') > 2:
        return
    # Do not displace a policy with unpriced supply cards or a free Army win.
    if (sf.get_dev_cards_in_hand(state, hero, 'MONOPOLY')
            or sf.get_dev_cards_in_hand(state, hero, 'YEAR_OF_PLENTY')
            or (sf.get_dev_cards_in_hand(state, hero, 'KNIGHT') and army_possible(state, hero))):
        return
    hand = tuple(sf.get_player_freqdeck(state, hero))
    after = exchange(hand, move.value[5:10], move.value[:5])
    if min(after) < 0:
        return
    law = production(state.board, hero)
    bank = tuple(state.resource_freqdeck)
    prices = rates(state.board, hero)
    first = outcomes(law, hand, bank, state.discard_limit, rolls, deadline=deadline)
    if not first or not any(two_cities(h,prices,b) for h, b in first):
        return
    second = outcomes(law, after, bank, state.discard_limit, rolls, deadline=deadline)
    if second is None:
        return
    # Generate alternative legal finishes once. If a Road Building card is
    # ready next turn, the first two roads can come from that same card.
    free = bool(sf.get_dev_cards_in_hand(state, hero, 'ROAD_BUILDING'))
    menu = set()
    max_cards = max(sum(h) for dist in (first, second) for h, _ in dist)
    for line in lines(state, hero, 2, max_cards + 4 * free, 2):
        if monotonic() >= deadline:
            return
        roads = sum(a.action_type == T.BUILD_ROAD for a in line.actions) if free else 0
        cost = (line.cost[0] - roads, line.cost[1] - roads, *line.cost[2:])
        if cost != TWO_CITIES:
            menu.add(cost)
    before = value(first, prices, menu, rolls, deadline)
    later = value(second, prices, menu, rolls, deadline)
    if before is not None and later is not None and monotonic() < deadline:
        return before, later


def protect(before, after):
    # The two-city comparison identifies the mechanism. Only the net loss
    # of finish probability has a threshold. No rival penalty is added.
    return before.two_cities > after.two_cities and before.any_finish - after.any_finish > .05


class Candidate(Frozen):
    LABEL = 'Auction V3 two-city reserve'

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if game.vps_to_win == 10 and len(game.state.colors) == 4:
            result = compare(game.state, self.color, move, monotonic() + .04)
            if result and protect(*result):
                return next((a for a in playable_actions if a.action_type == T.REJECT_TRADE), move)
        return move
