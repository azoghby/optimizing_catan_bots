"""Experiment: price a whole settlement before splitting up its materials."""

from dataclasses import replace
from itertools import combinations

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck

from bots.bot import choose
from bots.endgame import rates
from bots.land_strategy import CITY, ROAD_SETTLEMENT, SETTLEMENT
from bots.practice import Expert
from bots.turn_search import fund
from bots.v20_negotiation import possible


def bundle_offer(game, move, table, memory):
    state, hero = game.state, move.color
    board = state.board
    if (not memory or not memory.matches(game) or table.confirmed_offer or table.followup_offer
            or table.free_roads or table.own_points >= table.target_points - 2):
        return
    if list(board.buildings.values()).count((hero, "SETTLEMENT")) >= 5:
        return
    if move.action_type == T.BUILD_ROAD and board.road_color != hero:
        # Leave any potential award line intact. Reconsider after the road.
        if sum(c == hero for c in board.roads.values()) // 2 + 1 >= max(5, board.road_length + 1):
            return
    if board.buildable_node_ids(hero):
        cost = SETTLEMENT
    elif move.action_type == T.BUILD_ROAD and set(move.value) & board.board_buildable_ids:
        cost = ROAD_SETTLEMENT
    else:
        return
    hand = tuple(get_player_freqdeck(state, hero))
    ask = tuple(max(0, n - h) for h, n in zip(hand, cost))
    if sum(ask) != 2 or sum(hand) < sum(cost) or not possible(state, hero, hand, ask):
        return
    ratios = rates(board, hero)

    def funded(cards):
        return any(fund(project, cards, table.bank, ratios, (0,) * 5)
                   for project in (cost, CITY))

    if funded(hand):
        return
    if move.action_type == T.OFFER_TRADE:
        after = tuple(h - p + r for h, p, r in zip(hand, move.value[:5], move.value[5:]))
        if funded(after):
            return  # A cheaper exchange and a port may already be enough.
    previous = False
    for record in reversed(state.action_records):
        a = record.action
        if a.action_type in (T.END_TURN, T.ROLL):
            break
        if a.color == hero and a.action_type == T.OFFER_TRADE:
            # Expert only confirms a second offer for a ready point build.
            # Wait until the road is on the board, and never repeat a bundle.
            if cost == ROAD_SETTLEMENT or sum(a.value[5:]) >= 2:
                return
            previous = True

    # Joint supply matters. Two seats holding one ingredient each cannot
    # fulfill a single offer even when public bank counts look sufficient.
    sizes = {s.color: s.hand_size for s in table.seats}
    worlds = memory.posterior(hand, sizes, True)[2]
    table = replace(table, followup_offer=previous, seats=tuple(
        replace(s, hand_worlds=worlds.get(s.color, ())) for s in table.seats
    ))
    spare = [i for i, (h, n) in enumerate(zip(hand, cost)) for _ in range(min(2, h - n))]
    payments = sorted(set(combinations(spare, 2)), key=lambda pair: (
        -sum(hand[i] - cost[i] for i in pair), pair))
    cancel = Action(hero, T.CANCEL_TRADE, None)
    for pair in payments:
        terms = tuple(pair.count(i) for i in range(5)) + ask
        if terms in table.recently_declined:
            continue
        for partner, samples in worlds.items():
            count = sum(all(h >= n for h, n in zip(sample, ask)) for sample in samples)
            if not count or count * 2 < len(samples):
                continue
            confirm = Action(hero, T.CONFIRM_TRADE, terms + (partner,))
            if choose(hero, hand, board, [cancel, confirm], True, table) == confirm:
                return Action(hero, T.OFFER_TRADE, terms)


class Candidate(Expert):
    def select_move(self, color, hand, board, actions, offered, table):
        if any(a.action_type == T.END_TURN for a in actions):
            self._settlement_table = table
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        self._settlement_table = None
        move = super().decide(game, playable_actions)
        table, self._settlement_table = self._settlement_table, None
        if table is None or move.action_type not in (
            T.BUILD_ROAD, T.OFFER_TRADE, T.MARITIME_TRADE, T.BUY_DEVELOPMENT_CARD, T.END_TURN,
        ):
            return move
        offer = bundle_offer(game, move, table, getattr(self, "_hand_memory", None))
        return offer if offer and is_valid_action(playable_actions, game.state, offer) else move
