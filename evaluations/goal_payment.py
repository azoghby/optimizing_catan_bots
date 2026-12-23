"""Before passing, offer surplus for the exact missing ingredients of one purchase."""

from dataclasses import replace
from itertools import combinations

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck

from bots.bot import choose
from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.practice import Expert
from bots.v20_5 import PlanningBoard
from bots.v20_negotiation import possible
from bots.v23 import cached_distance, shortage


def projects(board, hero, cards, deck):
    own = [b for c, b in board.buildings.values() if c == hero]
    if "SETTLEMENT" in own and own.count("CITY") < 4:
        yield CITY, 1
    if own.count("SETTLEMENT") < 5 and board.buildable_node_ids(hero):
        yield SETTLEMENT, 1
    if deck:
        yield DEVELOPMENT, 0
    if board.road_color != hero and cards >= 2:
        distance = cached_distance(board, hero, min(2, cards // 2))
        if distance:
            yield (distance, distance, 0, 0, 0), 2


def prices(state, hero, hand, table, prior):
    """No premiums, no speculative imports, no second seller required."""
    board = PlanningBoard.snapshot(state.board)
    ratios = rates(board, hero)
    for cost, points in projects(board, hero, sum(hand), state.development_listdeck):
        if sum(hand) < sum(cost) or not shortage(hand, cost, ratios, table.bank):
            continue
        if prior and cost not in (CITY, SETTLEMENT) and points + table.own_points < table.target_points:
            continue  # Expert confirms followups only for these builds or a win.
        ask = tuple(max(0, n - h) for n, h in zip(cost, hand))
        count = sum(ask)
        if count > 2 or not possible(state, hero, hand, ask):
            continue
        spare = [i for i, (h, n) in enumerate(zip(hand, cost)) for _ in range(min(count, h - n))]
        for pair in sorted(set(combinations(spare, count))):
            give = tuple(pair.count(i) for i in range(5))
            terms = give + ask
            if terms not in prior and terms not in table.recently_declined:
                yield points, terms


def payment_offer(game, hero, table, memory):
    state = game.state
    if (not memory or table.free_roads or table.followup_offer or table.initial
            or table.turn_color != hero or len(table.seats) != 4 or table.target_points != 10):
        return
    hand = tuple(get_player_freqdeck(state, hero))
    if sum(hand) < 2 or not memory.matches(game):
        return
    prior = []
    for record in reversed(state.action_records):
        a = record.action
        if a.action_type in (T.END_TURN, T.ROLL):
            break
        if a.color == hero and a.action_type == T.OFFER_TRADE:
            prior.append(tuple(a.value))
            if len(prior) >= 2:
                return
    options = list(prices(state, hero, hand, table, prior))
    if not options:
        return
    sizes = {s.color: s.hand_size for s in table.seats}
    worlds = memory.posterior(hand, sizes, True)[2]
    table = replace(table, confirmed_offer=(), followup_offer=bool(prior), seats=tuple(
        replace(s, hand_worlds=worlds.get(s.color, ())) for s in table.seats
    ))
    ranked = []
    for points, terms in options:
        give, ask = terms[:5], terms[5:]
        winning = points + table.own_points >= table.target_points
        for seat in table.seats:
            if not winning and seat.threat >= table.target_points - 2:
                continue
            samples = seat.hand_worlds
            compatible = [w for w in samples if all(n <= h for n, h in zip(ask, w))]
            if not compatible or 2 * len(compatible) < len(samples):
                continue
            # A seller with extra copies and no supply of the offered resource
            # has a reason to take the exchange. Never pool two sellers' hands.
            demand = sum(sum(n / (1 + h) for n, h in zip(give, w)) +
                         sum(.25 * min(2, h - n) for n, h in zip(ask, w) if n)
                         for w in compatible) / (len(samples) * sum(ask))
            score = demand - table.trade_risk(seat.color, give, ask) - .1 * seat.threat
            ranked.append(((winning, points, score), terms, seat.color))
    cancel = Action(hero, T.CANCEL_TRADE, None)
    for _, terms, partner in sorted(ranked, key=lambda x: x[0], reverse=True)[:4]:
        yes = Action(hero, T.CONFIRM_TRADE, terms + (partner,))
        if choose(hero, hand, state.board, [cancel, yes], True, table) == yes:
            return Action(hero, T.OFFER_TRADE, terms)


class Candidate(Expert):
    def select_move(self, color, hand, board, actions, offered, table):
        if any(a.action_type == T.END_TURN for a in actions):
            self._payment_table = table
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        self._payment_table = None
        move = super().decide(game, playable_actions)
        table, self._payment_table = self._payment_table, None
        if move.action_type != T.END_TURN or table is None:
            return move
        offer = payment_offer(game, self.color, table, getattr(self, "_hand_memory", None))
        return offer if offer and is_valid_action(playable_actions, game.state, offer) else move
