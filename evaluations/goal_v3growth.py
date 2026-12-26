"""Experimental V2.2 successor. Buy development at turn end on cramped boards."""
from dataclasses import dataclass
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT
from bots.player import unseen_development
from bots.turn_search import fund
from bots.v23 import shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_rfund import production
from .goal_v3plan import outcomes, projects
from .hexbridge.agent import connected


def compatible(sites, direct, graph, roads, cap):
    """Maximum compatible sites up to cap, paying separately for each new road."""
    if not sites or cap <= 0:
        return 0
    n = min(sites)
    rest = sites - {n}
    payment = int(n not in direct)
    best = 0
    if roads >= payment:
        best = 1 + compatible(rest.difference(graph[n]), direct, graph, roads - payment, cap - 1)
    if best == cap or best >= len(rest):
        return best
    return max(best, compatible(rest, direct, graph, roads, cap))


def ceiling(state, hero):
    """Conditional VP maximum with existing awards and one-road expansion sites.

    This is a short-route geometry bound, not a cap on eventual game score.
    Only the acting seat's actual points are used. Any existing hidden points
    stay in the total. Count city upgrades once, up to the four-piece limit.
    """
    board = state.board
    own = [kind for c, kind in board.buildings.values() if c == hero]
    cities = own.count("CITY")
    direct = set(board.buildable_node_ids(hero))
    roads = 15 - sum(c == hero for c in board.roads.values()) // 2
    sites = set(direct)
    if roads > 0:
        for edge in board.buildable_edges(hero):
            if connected(board, hero, edge):
                sites.update(board.board_buildable_ids.intersection(edge))
    more = compatible(sites, direct, board.buildable_subgraph, roads, 6 - len(own))
    upgrades = min(4 - cities, len(own) - cities + more)
    return min(10, sf.get_actual_victory_points(state, hero) + more + upgrades)


def ready(law, hand, bank, limit, prices, plans, deadline):
    """Chance of a discard-free growth purchase on our next turn."""
    states = outcomes(law, hand, bank, limit, deadline=deadline)
    if states is None:
        return None
    n = 0
    for i, ((cards, stock), weight) in enumerate(states.items()):
        if i % 16 == 0 and monotonic() >= deadline:
            return None
        if any(not shortage(cards, cost, prices, stock) for cost in plans):
            n += weight
    return n / 36**4


@dataclass(frozen=True)
class Choice:
    move: Action
    ceiling: int
    delay: float
    vp_chance: float


def growth(state, hero, actions, deadline):
    """Prefer a funded draw only at a would-be turn end. Never invent an action."""
    if (state.is_initial_build_phase or state.colors[state.current_turn_index] != hero
            or sf.get_actual_victory_points(state, hero) > 6 or not state.development_listdeck):
        return
    hand = tuple(sf.get_player_freqdeck(state, hero))
    if sum(hand) < 3 or monotonic() >= deadline:
        return
    bank = tuple(state.resource_freqdeck)
    prices = rates(state.board, hero)
    payment = fund(DEVELOPMENT, hand, bank, prices, (0,) * 5)
    if not payment:
        return
    left, stock, trade = payment
    if trade is not None:
        # Limit the plan to a single conversion so a second sale cannot
        # strand a partially funded hand after a new decision.
        if sum(max(0, n - h) for h, n in zip(hand, DEVELOPMENT)) > 1:
            return
        move = next((a for a in actions if a.action_type == T.MARITIME_TRADE and a.value == trade), None)
    else:
        move = next((a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD), None)
    if not move:
        return
    for rec in reversed(state.action_records):
        if rec.action.action_type in (T.ROLL, T.END_TURN):
            break
        if rec.action.color == hero and rec.action.action_type == T.BUY_DEVELOPMENT_CARD:
            return
    plans = tuple(c for c in projects(state, hero) if c != DEVELOPMENT)
    if any(not shortage(hand, c, prices, bank) for c in plans):
        return
    cap = ceiling(state, hero)
    if cap >= 10:
        return
    pool = unseen_development(state, hero)
    if not pool[1] or min(pool) < 0:
        return
    chance = pool[1] / sum(pool)
    law = production(state.board, hero)
    args = state.discard_limit, prices, plans, deadline
    wait = ready(law, hand, bank, *args)
    if wait is None:
        return
    draw = ready(law, left, stock, *args)
    if draw is None or monotonic() >= deadline:
        return
    # A direct hidden point is the only credit. Additional Knight, Monopoly,
    # Plenty and road opportunities remain unpriced in this experiment.
    if wait - draw < chance:
        return Choice(move, cap, wait - draw, chance)


class Candidate(Frozen):
    LABEL = "Auction V3 territory growth"

    def decide(self, game, playable_actions):
        base = super().decide(game, playable_actions)
        if (base.action_type == T.END_TURN and game.vps_to_win == 10
                and len(game.state.colors) == 4):
            option = growth(game.state, self.color, playable_actions, monotonic() + .04)
            if option:
                return option.move
        return base
