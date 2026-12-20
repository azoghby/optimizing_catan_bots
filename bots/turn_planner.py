"""Experimental Fast policy for trade, road and late development decisions."""
from dataclasses import replace

from catanatron.models.enums import ActionType as T, RESOURCES
from .adaptive import Adaptive, missing
from .intelligence import production_rates
from .land_strategy import CITY, DEVELOPMENT, LandPlan
from .turn_search import fund, payments


def capture_payment(plan, terms, actions):
    """Compare the reserves left by the same verified award with and without a deal."""
    cost = plan.award_cost
    if not cost or not plan.table.bank:
        return None
    hand = plan.hand
    give, get = terms[:5], terms[5:10]
    # The offered resource would have to be bought back to build the roads.
    if not any(g and n > h - g for h, n, g in zip(hand, cost, give)):
        return None
    after = tuple(h - g + r for h, g, r in zip(hand, give, get))
    rates = tuple(2 if r in plan.ports else 3 if None in plan.ports else 4 for r in RESOURCES)
    income = tuple(plan.production[r] for r in RESOURCES)

    def options(cards, recipe):
        return payments(recipe, cards, plan.table.bank, rates, income, finishing=True)

    # Do not divert an offer that completes a build without further exchanges.
    if any(sum(recipe) >= 4 and recipe != cost and all(h >= n for h, n in zip(after, recipe))
           for recipe, _ in plan.goals):
        return None

    def reserve(payment):
        left = payment[0]
        # A complete export bundle can stand in for any stocked resource.
        return (sum(n // rate for n, rate in zip(left, rates)),
                sum(n / rate for n, rate in zip(left, rates)),
                -sum(n * p for n, p in zip(left, income)))

    direct = max(options(hand, cost), key=reserve, default=None)
    deal = max(options(after, cost), key=reserve, default=None)
    if not direct or not direct[2] or not deal or reserve(direct) <= reserve(deal):
        return None
    return next((a for a in actions if a.action_type == T.MARITIME_TRADE
                 and a.value == direct[2]), None)


class TurnPlanner(Adaptive):
    check_partner_hands = True

    def select_move(self, color, hand, board, actions, offered, table):
        self._turn_context = None
        if any(a.action_type == T.CONFIRM_TRADE for a in actions):
            table = replace(table, check_partner_hands=True)
        elif not table.initial and any(a.action_type == T.MARITIME_TRADE for a in actions):
            self._turn_context = (hand, table)
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        self._turn_context = None
        move = super().decide(game, playable_actions)
        context, self._turn_context = self._turn_context, None
        if not context or move.action_type not in (T.OFFER_TRADE, T.END_TURN):
            return move
        hand, table = context
        gap = table.target_points - table.own_points
        if move.action_type == T.OFFER_TRADE and gap <= 2:
            return move
        if move.action_type == T.END_TURN and gap > 3:
            return move
        board = game.state.board
        income = production_rates(board, [s.color for s in table.seats])[self.color]
        plan = LandPlan(self.color, hand, board, table, dict(zip(RESOURCES, income)))
        if move.action_type == T.END_TURN:
            return stalled_purchase(plan, playable_actions) or move
        return capture_payment(plan, move.value, playable_actions) or move


def stalled_purchase(plan, actions):
    """At the piece limit, test one port exchange before passing with no build."""
    table = plan.table
    if (plan.settlements < 5 or not table.bank or not table.unseen_development
            or table.own_points < table.target_points - 3):
        return None
    rivals = sum(s.dev_count for s in table.seats if s.color != plan.color)
    if sum(table.unseen_development) <= rivals:
        return None
    rates = tuple(2 if r in plan.ports else 3 if None in plan.ports else 4 for r in RESOURCES)
    income = tuple(plan.production[r] for r in RESOURCES)
    # Keep a funded or nearly funded city, including imports via ports.
    if plan.cities < 4:
        for i in range(5):
            extra = tuple(h + (j == i) for j, h in enumerate(plan.hand))
            if fund(CITY, extra, table.bank, rates, income):
                return None
    if plan.award_cost and fund(plan.award_cost, plan.hand, table.bank, rates, income):
        return None
    purchase = fund(DEVELOPMENT, plan.hand, table.bank, rates, income)
    if not purchase or not purchase[2] or missing(plan.hand, DEVELOPMENT) != 1:
        return None
    return next((a for a in actions if a.action_type == T.MARITIME_TRADE
                 and a.value == purchase[2]), None)
