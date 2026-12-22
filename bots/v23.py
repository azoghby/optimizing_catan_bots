"""Experimental domestic trade policies. No access to other players' hands."""

from collections import Counter, OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache

from catanatron.models.enums import ActionType as T

from .endgame import RoadGuard, capture_distance, rates
from .land_strategy import CITY, DEVELOPMENT, ROAD, ROAD_SETTLEMENT, SETTLEMENT
from .practice import Expert, Normal
from .production_forecast import RoundForecast
from .trade_policy import TradeTable
from .v20_5 import PlanningBoard


def exchange(hand, pay, receive):
    return tuple(h - p + r for h, p, r in zip(hand, pay, receive, strict=True))


def shortage(hand, cost, prices, bank):
    """Minimum missing cards after all currently possible port exchanges."""
    need = blocked = imports = 0
    for h, n, price, stock in zip(hand, cost, prices, bank, strict=True):
        if n > h:
            need += n - h
            blocked += max(0, n - h - stock)
        else:
            imports += (h - n) // price
    return max(blocked, need - imports)


@dataclass(frozen=True)
class Outlook:
    # Best ready purchase and best plan one card away, on a common utility scale.
    ready: float
    near: float
    award: bool
    scores: int


# Search branches share immutable geometry. Keep only public topology keys
# and scalar answers, never a game, hand, or mutable Board.
_distances = OrderedDict()


def cached_distance(board, color, limit):
    key = (
        board.buildable_subgraph,
        color,
        limit,
        board.road_color,
        board.road_length,
        frozenset(board.road_lengths.items()),
        frozenset(board.roads.items()),
        frozenset(board.buildings.items()),
        frozenset(
            frozenset(group) for group in board.connected_components.get(color, ())
        ),
    )
    if key in _distances:
        _distances.move_to_end(key)
        return _distances[key]
    value = capture_distance(board, color, limit)
    if len(_distances) >= 256:
        _distances.popitem(last=False)
    _distances[key] = value
    return value


def routes(board, seat, deck, limit, cached=False):
    """One immutable route list per participant. Do not assume a road scores."""
    c = seat.color
    pieces = [kind for owner, kind in board.buildings.values() if owner == c]
    houses = pieces.count("SETTLEMENT")
    upgrades = pieces.count("CITY")
    if deck:
        yield DEVELOPMENT, 0.64, 0, False
    if houses and upgrades < 4:
        yield CITY, 1.15, 1, False
    if houses >= 2 and upgrades <= 2:
        yield tuple(2 * n for n in CITY), 2.15, 2, False
    edges = board.buildable_edges(c)
    spare = 15 - sum(x == c for x in board.roads.values()) // 2
    sites = board.buildable_node_ids(c)
    if sites and houses < 5:
        yield SETTLEMENT, 1.10, 1, False
    if sites and upgrades < 4:
        yield tuple(a + b for a, b in zip(SETTLEMENT, CITY)), 2.10, 2, False
    if not edges or spare <= 0:
        return
    yield ROAD, 0.25, 0, False
    if (
        not sites
        and houses < 5
        and any(n in board.board_buildable_ids for e in edges for n in e)
    ):
        yield ROAD_SETTLEMENT, 1.08, 1, False
    if seat.has_road or seat.points < limit - 5:
        return
    distance = (cached_distance if cached else capture_distance)(board, c, 3)
    if distance:
        cost = (distance, distance, 0, 0, 0)
        yield cost, 2.0, 2, True
        if houses and upgrades < 4:
            yield tuple(a + b for a, b in zip(cost, CITY)), 3.0, 3, True


def reviewer(
    board, table, hero, hand, deck, memory=None, invest=False, forecast_replies=False
):
    """Return a decision-local price adjustment for all bids and counterbids.

    Positive values favor declining. A negative value is only a small credit
    against the existing margin. Never credit a speculative opponent mistake.
    """
    hand = tuple(hand)
    seats = {s.color: s for s in table.seats}
    bank = table.bank
    active = table.turn_color == hero

    @lru_cache(None)
    def samples():
        if memory is None:
            return {}
        sizes = {s.color: s.hand_size for s in table.seats}
        return memory.posterior(hand, sizes, True)[2]

    @lru_cache(None)
    def menu(c):
        return rates(board, c), tuple(
            routes(board, seats[c], deck, table.target_points, forecast_replies)
        )

    @lru_cache(None)
    def outlook(c, cards):
        prices, choices = menu(c)
        ready = near = 0.0
        scores = 0
        award = False
        for cost, value, points, road in choices:
            if sum(cost) > sum(cards) + 1:
                continue
            gap = shortage(cards, cost, prices, bank)
            if gap == 0:
                ready = max(ready, value)
                scores = max(scores, points)
                award |= road
            if gap <= 1:
                near = max(near, value)
        return Outlook(ready, near, award, scores)

    @lru_cache(None)
    def next_turn():
        order = tuple(seats)
        rolls = (order.index(hero) - order.index(table.turn_color)) % len(order)
        return RoundForecast(board, hero, rolls or len(order))

    @lru_cache(None)
    def prospects(cards):
        # Compare the best single plan, rather than adding probabilities for
        # purchases which compete for the same wheat, ore or bank stock.
        return max(
            (
                value * next_turn().chance(cards, cost)
                for cost, value, _, _ in menu(hero)[1]
                if value > 0.25 and sum(cost) <= 6
            ),
            default=0.0,
        )

    @lru_cache(None)
    def review(partner, pay, receive):
        # pay always leaves this seat. In a counter, the proposer must
        # still be able to supply the revised price.
        other = seats[partner]
        after = exchange(hand, pay, receive)
        if min(after) < 0:
            return 0.0
        old, new = outlook(hero, hand), outlook(hero, after)
        if active and table.own_points + new.scores >= table.target_points:
            return 0.0
        own = new.ready - old.ready
        progress = new.near - old.near
        net = sum(receive) - sum(pay)
        # A surplus card or a real improvement in the next purchase justifies
        # an otherwise quiet exchange. Avoid losing a funded purchase for one.
        cost = 0.58 * max(0, -own)
        if own <= 0 and progress <= 0 and net <= 0:
            cost += 0.13 + 0.12 * min(2, -net)
        if (
            invest
            and (active or forecast_replies)
            and old.ready <= 0.25
            and own <= 0
            and cost > 0
            and min(bank) > 0
        ):
            # Discount only our own opportunity cost. A forecast must never
            # cancel the price of financing an opponent's finish.
            improvement = prospects(after) - prospects(hand)
            if forecast_replies:
                # Cap the credit against our own cost before adding discard,
                # Monopoly and opponent risk.
                cost -= min(cost, 0.25, max(0.0, improvement))
            elif progress > 0 or improvement > 0:
                cost = max(
                    0.0, cost - max(0.0, progress) * 0.40 - max(0.0, improvement)
                )
        # Only discount the opportunity cost of the original price. The
        # opponent's purchase, award and finish penalties remain intact.
        if (table.market and tuple(receive) + tuple(pay) == table.market.original
                and own >= 0 and net >= 0 and other.threat < table.target_points - 4):
            cost *= 1 - table.market.competition
        if not active and sum(hand) <= table.discard_limit < sum(after):
            cost += 0.12
        if own > 0 and new.scores > old.scores:
            cost -= 0.08
        # Weight only compatible public particles. Without them keep the
        # existing uncertainty-aware price instead of inventing an exact hand.
        worlds = other.hand_worlds or samples().get(partner, ())
        if not worlds:
            return cost
        weight = loss = 0
        for cards, n in Counter(worlds).items():
            if any(h < r for h, r in zip(cards, receive)):
                continue
            before = outlook(partner, cards)
            given = outlook(partner, exchange(cards, receive, pay))
            gain = max(0, given.ready - before.ready)
            pressure = min(1.0, max(0.0, (other.threat - table.target_points + 5) / 3))
            # Moving first matters. An opponent responding to our offer still
            # has to wait. Let a superior own purchase offset ordinary gains.
            relative = max(0.0, gain - max(0.0, own) * (1.15 if active else 0.75))
            urgency = 0.55 if active else 1.0
            risk = (0.10 + 0.63 * pressure) * relative
            if given.award and not before.award:
                risk += pressure * (0.65 + 1.1 * (board.road_color == hero))
            if given.near > before.near and given.near >= 2 and not gain:
                risk += 0.24 * pressure
            loss += n * risk * urgency
            weight += n
        return cost + loss / max(1, weight)

    return review


@dataclass(frozen=True)
class ReviewedTable(TradeTable):
    review: Callable | None = None

    def trade_risk(self, partner, gets, pays):
        base = super().trade_risk(partner, gets, pays)
        return base + (
            self.review(partner, tuple(gets), tuple(pays)) if self.review else 0.0
        )


class TradeReview:
    # Existing combined-award and Monopoly protections are enabled only for
    # trade decisions, not for unrelated robber or construction decisions.
    endgame_checks = True
    invest = False
    forecast_replies = False

    def decide(self, game, playable_actions):
        self._deck_available = bool(game.state.development_listdeck)
        self._from_setup = bool(
            game.state.action_records
            and game.state.action_records[0].action.action_type == T.BUILD_SETTLEMENT
        )
        return super().decide(game, playable_actions)

    def select_move(self, color, hand, board, actions, offered, table):
        kinds = {a.action_type for a in actions}
        if (
            len(table.seats) == 4
            and table.target_points == 10
            and kinds & {T.REJECT_TRADE, T.CONFIRM_TRADE, T.END_TURN}
        ):
            memory = getattr(self, "_hand_memory", None) if self._from_setup else None
            review = reviewer(
                PlanningBoard.snapshot(board),
                table,
                color,
                hand,
                self._deck_available,
                memory,
                self.invest,
                self.forecast_replies,
            )
            table = ReviewedTable(**vars(table), review=review)
        else:
            table = replace(table, endgame=False, playable_hidden=None)
        return super().select_move(color, hand, board, actions, offered, table)


class TradeNormal(TradeReview, RoadGuard, Normal):
    LABEL = "V23 trade trial"


class TradeExpert(TradeReview, Expert):
    LABEL = "V23 Expert trade trial"


class InvestmentNormal(TradeNormal):
    LABEL = "V23.1 trade trial"
    invest = True


class InvestmentExpert(TradeExpert):
    LABEL = "V23.1 Expert trade trial"
    invest = True
