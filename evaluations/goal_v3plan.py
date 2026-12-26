"""Protect next-turn projects against an intervening seven at the end of our turn."""
from collections import Counter
from dataclasses import dataclass
from time import monotonic

from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import get_player_freqdeck

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, SETTLEMENT
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_rfund import production
from .hexbridge.agent import connected


def projects(state, hero):
    board = state.board
    counts = Counter(kind for c, kind in board.buildings.values() if c == hero)
    if counts["SETTLEMENT"] and counts["CITY"] < 4:
        yield CITY
    if counts["SETTLEMENT"] < 5:
        if board.buildable_node_ids(hero):
            yield SETTLEMENT
        elif (sum(c == hero for c in board.roads.values()) < 30
              and any(connected(board, hero, edge) and any(n in board.board_buildable_ids for n in edge)
                      for edge in board.buildable_edges(hero))):
            yield ROAD_SETTLEMENT
    if state.development_listdeck:
        yield DEVELOPMENT


def outcomes(law, hand, bank, limit, rolls=4, *, deadline=None):
    """Exact fixed-board outcomes up to the first forced discard, in dice order."""
    states = {(tuple(hand), tuple(bank)): 1}
    for _ in range(rolls):
        following = Counter()
        for index, ((cards, stock), mass) in enumerate(states.items()):
            if index % 8 == 0 and deadline is not None and monotonic() >= deadline:
                return None
            for claims, weight in law:
                # production() groups seven with all other zero-claim totals.
                if not claims and sum(cards) > limit:
                    weight -= 6
                if not weight:
                    continue
                gained = list(cards)
                left = list(stock)
                for i, own, total, lone in claims:
                    if total <= left[i] or lone:
                        gained[i] += min(own, left[i])
                        left[i] -= min(total, left[i])
                following[tuple(gained), tuple(left)] += mass * weight
        states = following
    return states


@dataclass(frozen=True)
class Forecast:
    safe: float
    ready: float
    building: float


def forecast(law, hand, bank, limit, prices, costs, *, deadline=None):
    states = outcomes(law, hand, bank, limit, deadline=deadline)
    if states is None:
        return None
    ready = building = 0
    for index, ((cards, stock), mass) in enumerate(states.items()):
        if index % 16 == 0 and deadline is not None and monotonic() >= deadline:
            return None
        for cost in costs:
            if not shortage(cards, cost, prices, stock):
                ready += mass
                if cost != DEVELOPMENT:
                    building += mass
                break
    return Forecast(sum(states.values()) / 36**4, ready / 36**4, building / 36**4)


def reserve(state, hero, actions, deadline):
    """One voluntary conversion. Keep the original move on any partial comparison."""
    if monotonic() >= deadline:
        return
    hand = tuple(get_player_freqdeck(state, hero))
    limit = state.discard_limit
    if (sum(hand) < limit or state.colors[state.current_turn_index] != hero
            or state.is_initial_build_phase):
        return
    for record in reversed(state.action_records):
        if record.action.action_type in (T.ROLL, T.END_TURN):
            break
        if record.action.action_type == T.MARITIME_TRADE:
            return
    options = [a for a in actions if a.action_type == T.MARITIME_TRADE
               and sum(hand) + 1 - a.value[:4].count(a.value[0]) <= limit]
    if not options:
        return
    prices, bank = rates(state.board, hero), tuple(state.resource_freqdeck)
    costs = tuple(projects(state, hero))
    if not costs or any(not shortage(hand, c, prices, bank) for c in costs if c != DEVELOPMENT):
        return
    law = production(state.board, hero)
    base = forecast(law, hand, bank, limit, prices, costs, deadline=deadline)
    if base is None:
        return
    best, gain = None, .035
    for move in sorted(options, key=lambda a: (a.value[0], a.value[-1])):
        if monotonic() >= deadline:
            return
        give = tuple(move.value[:4].count(r) for r in RESOURCES)
        take = tuple(int(r == move.value[-1]) for r in RESOURCES)
        cards, stock = exchange(hand, give, take), exchange(bank, take, give)
        trial = forecast(law, cards, stock, limit, prices, costs, deadline=deadline)
        if trial is None:
            return
        # Preserve direct point funding. A development draw alone cannot
        # compensate for a lower probability of a city or expansion.
        improvement = trial.ready - base.ready
        if (trial.safe > base.safe and trial.building >= base.building
                and improvement > gain):
            best, gain = move, improvement
    if monotonic() < deadline:
        return best


class Candidate(Frozen):
    LABEL = "Auction V3 next-turn reserve"

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if (move.action_type == T.END_TURN and game.vps_to_win == 10
                and len(game.state.colors) == 4):
            return reserve(game.state, self.color, playable_actions, monotonic() + .08) or move
        return move
