"""Experimental midgame policy. Reconsider the next investment after every action."""
from dataclasses import replace
from functools import cached_property

from catanatron.models.enums import ActionType as T, RESOURCES
from .army_draw import point_draw_chance
from .land_strategy import CITY, DEVELOPMENT, ROAD, SETTLEMENT, LandPlan
from .v20_negotiation import Fast211


def missing(hand, cost):
    return sum(max(0, n - h) for n, h in zip(cost, hand))


class AdaptivePlan(LandPlan):
    @cached_property
    def development_bonus(self):
        table = self.table
        own = next(s for s in table.seats if s.color == self.color)
        rivals = [s for s in table.seats if s.color != self.color]
        pool = table.unseen_development
        deck = sum(pool) - sum(s.dev_count for s in rivals)
        if deck <= 0:
            return 0.
        army_target = max([3] + [s.knights + 1 for s in rivals if s.has_army])
        gap = army_target - own.knights
        # A pile of unused Knights cannot be spent in a single turn.
        army_live = (not own.has_army and 1 <= gap - table.own_knights_in_hand <= 2
                     and gap <= pool[0] + table.own_knights_in_hand
                     and (gap <= 2 or not self.race))
        points = point_draw_chance(table, self.color, pool)
        route = self.expansion_cost() if not self.sites and self.settlements < 5 else None
        room = self.settlements < 5 and bool(self.sites or route)
        # Cap the change below the value of a funded point build.
        value = (.82 + 1.6 * (points - .2) + .38 * army_live
                 + .30 * (not room) + .18 * self.race)
        return 6 * max(0., min(1.65, value) - 1.)

    def displaces_build(self, spend):
        after = tuple(h - n for h, n in zip(self.hand, spend))
        for cost in (CITY, SETTLEMENT):
            if cost == CITY and (not self.settlements or self.cities >= 4):
                continue
            if cost == SETTLEMENT and (not self.sites or self.settlements >= 5):
                continue
            if missing(self.hand, cost) > 1:
                continue
            if missing(after, cost) <= missing(self.hand, cost):
                continue
            # Avoid indefinite saving for a missing resource we cannot produce.
            if all(h >= n or self.production[r] >= 2/36
                   for h, n, r in zip(self.hand, cost, RESOURCES)):
                return True
        return False

    def adjust_purchases(self, cards):
        for action in cards:
            if action.action_type == T.BUY_DEVELOPMENT_CARD:
                if not self.displaces_build(DEVELOPMENT):
                    cards[action] += self.development_bonus

    def score(self, action, free_road=False):
        value = super().score(action, free_road)
        if action.action_type != T.BUILD_ROAD or free_road:
            return value
        edge = action.value
        distance = self.road_distance(edge)
        if distance is not None:
            return value
        if self.displaces_build(ROAD):
            return value - 4.
        if self.road_value(edge, paid=True) <= 0:
            return min(value, -1.)
        return value


class Adaptive(Fast211):
    def select_move(self, color, hand, board, actions, offered, table):
        if (not table.initial and table.own_points < table.target_points - 2
                and table.unseen_development and any(a.action_type == T.END_TURN for a in actions)):
            if any(a.action_type in (T.BUY_DEVELOPMENT_CARD, T.BUILD_ROAD) for a in actions):
                table = replace(table, plan_type=AdaptivePlan)
        return super().select_move(color, hand, board, actions, offered, table)
