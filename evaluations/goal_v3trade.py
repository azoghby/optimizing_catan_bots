"""Experimental V2.2 challenger pricing a rival's best newly funded project."""
from collections import Counter
from dataclasses import dataclass

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD, ROAD_SETTLEMENT, SETTLEMENT
from bots.player import unseen_development
from bots.v20_5 import PlanningBoard
from bots.v23 import cached_distance, exchange, shortage
from .goal_auctionv22 import Candidate as Funded
from .goal_rproof import finish
from .goal_v2threat import posterior, wins_now
from .goal_v2win import secure
from .hexbridge.agent import connected


@dataclass(frozen=True)
class Project:
    kind: str
    cost: tuple
    weight: float


def projects(s, color, pool):
    """Include reachable projects only. A road without a destination has no score."""
    board = s.board
    pieces = Counter(kind for owner, kind in board.buildings.values() if owner == color)
    if pieces['SETTLEMENT'] and pieces['CITY'] < 4:
        yield Project('city', CITY, 1.)
    sites = set(board.buildable_node_ids(color))
    if pieces['SETTLEMENT'] < 5 and sites:
        yield Project('settle', SETTLEMENT, 1.)
    if sum(c == color for c in board.roads.values()) < 30:
        if board.road_color != color and cached_distance(PlanningBoard.snapshot(board), color, 1):
            yield Project('road award', ROAD, 2.)
        if pieces['SETTLEMENT'] < 5:
            new = board.board_buildable_ids.difference(sites)
            if any(not new.isdisjoint(edge) and connected(board, color, edge)
                   for edge in board.buildable_edges(color)):
                if not sites:
                    yield Project('open site', ROAD, .65)
                yield Project('extend and settle', ROAD_SETTLEMENT, 1.)
    if s.development_listdeck and sum(pool):
        played = {c: sf.get_played_dev_cards(s, c, 'KNIGHT') for c in s.colors}
        short = max(3, max(played.values()) + 1) - played[color]
        contest = not s.player_state[sf.player_key(s, color) + '_HAS_ARMY'] and short <= 2
        # The next Knight may narrow the gap but can never be played immediately.
        weight = .4 + pool[1] / sum(pool)
        if contest:
            weight += 2 * pool[0] / (sum(pool) * short)
        yield Project('army draw' if contest else 'draw', DEVELOPMENT, weight)


def toll(hand, cost, prices, gap):
    """Extra cards consumed by the cheapest attainable set of imports."""
    count = sum(max(0, n - h) for n, h in zip(cost, hand)) - gap
    fees = sorted(price - 1 for h, n, price in zip(hand, cost, prices)
                  for _ in range((h - n) // price))
    return sum(fees[:count])


def progress(options, hand, after, prices, bank):
    """Best improvement within one missing card, including avoided imports.

    An import consumes one surplus bundle. A direct payment saves the
    excess cards in that bundle. Discount that saving relative to unlocking
    a project outright. Competing projects cannot spend the same cards twice.
    """
    best = (0., '')
    for option in options:
        cost = option.cost
        end = shortage(after, cost, prices, bank)
        if end > 1:
            continue
        start = shortage(hand, cost, prices, bank)
        if start < end:
            continue
        gain = min(1, start - end)
        if not gain:
            saved = toll(hand, cost, prices, start) - toll(after, cost, prices, end)
            gain = min(3, max(0, saved)) / 6
        if gain:
            best = max(best, (option.weight * gain / (1 + end), option.kind))
    return best


def margin(game, move, memory):
    """Positive means V2.2 would sell an option too cheaply. None means abstain."""
    s, hero = game.state, move.color
    active = move.action_type == T.CONFIRM_TRADE
    rival = move.value[-1] if active else s.colors[s.current_turn_index]
    points = sf.get_visible_victory_points(s, rival)
    if points < 6:
        return None
    pay, take = move.value[:5], move.value[5:10]
    if not active:
        pay, take = take, pay
    worlds = Counter(map(tuple, posterior(game, hero, memory).get(rival, ())))
    feasible = [(cards, weight) for cards, weight in worlds.items()
                if all(h >= n for h, n in zip(cards, take))]
    if not feasible:
        return None
    pool = unseen_development(s, hero)
    theirs = tuple(projects(s, rival, pool))
    prices, bank = rates(s.board, rival), s.resource_freqdeck
    gain = sum(weight * progress(theirs, cards, exchange(cards, take, pay), prices, bank)[0]
               for cards, weight in feasible) / sum(weight for _, weight in feasible)
    if not gain:
        return None
    hand = tuple(sf.get_player_freqdeck(s, hero))
    mine, _ = progress(projects(s, hero, pool), hand, exchange(hand, pay, take),
                       rates(s.board, hero), bank)
    # Extra cards and the right to spend first are valuable. Neither by
    # itself outweighs a rival's direct path to points.
    risk = gain * (.6 + .2 * (points - 6) + .2 * (not active))
    return risk - mine - .08 - .06 * max(0, sum(take) - sum(pay))


class Candidate(Funded):
    LABEL = 'Auction V3 purchase risk'

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        s = game.state
        if (game.vps_to_win != 10 or len(s.colors) != 4
                or move.action_type not in (T.CONFIRM_TRADE, T.ACCEPT_TRADE, T.COUNTER_TRADE)):
            return move
        if (margin(game, move, getattr(self, '_hand_memory', None)) or 0.) <= 0:
            return move
        active = move.action_type == T.CONFIRM_TRADE
        if active:
            gap = game.vps_to_win - sf.get_actual_victory_points(s, self.color)
            if (sf.player_can_play_dev(s, self.color, 'MONOPOLY') or wins_now(game, move)
                    or (1 <= gap <= 4 and (finish(s, self.color, playable_actions, gap) == move
                                          or secure(self, game, playable_actions) == move))):
                return move
        fallback = T.CANCEL_TRADE if active else T.REJECT_TRADE
        return next((a for a in playable_actions if a.action_type == fallback), move)
