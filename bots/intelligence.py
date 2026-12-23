"""Assess visible production, races and robber choices from an acting seat's view."""
from dataclasses import dataclass
from functools import cached_property
from math import exp

from catanatron.models.enums import RESOURCES, ActionType
from .race_search import scoring_routes
from .knight_inference import knight_chance


def production_rates(board, colors):
    rates = {color: [0.] * 5 for color in colors}
    for node, (color, building) in board.buildings.items():
        for resource, p in board.map.node_production[node].items():
            rates[color][RESOURCES.index(resource)] += p * (2 if building == "CITY" else 1)
    return rates


def expected_hidden_points(seat, bought_recently, played_cards, target_points, pool=()):
    # Fitted on both quick-playing and card-holding opponents. Each pair
    # gives the share of held cards that are points before/after two plays.
    shares = {
        (False, False): (.52, .87), (False, True): (.29, .41),
        (True, False): (.27, .72), (True, True): (.26, .50),
    }
    share = shares[seat.dev_count > 1, bought_recently][played_cards >= 2]
    limit = max(0, target_points - 1 - seat.points)
    if pool and seat.dev_count:
        other = sum(pool) - pool[1]
        limit = min(limit, pool[1])
        if seat.knight_odds < 1 and other:
            # Only the Knight fraction of non-point cards is discounted.
            # One skipped turn is evidence about the hand as a whole.
            weight = (1 - (1 - seat.knight_odds) * pool[0] / other) ** (1 / seat.dev_count)
            share /= share + (1 - share) * weight
        return min(limit, max(seat.dev_count - other, share * seat.dev_count))
    return min(limit, share * seat.dev_count)


def reconcile_points(estimates, rivals, pool, target):
    """Keep rival estimates jointly feasible, including the undealt deck."""
    points = pool[1]
    total = sum(estimates.values())
    undealt = sum(pool) - sum(seat.dev_count for seat in rivals)
    minimum = max(0, points - undealt)
    if total > points:
        return {c: value * points / total for c, value in estimates.items()}
    if total < minimum:
        room = {s.color: max(0., min(s.dev_count, target - 1 - s.points) - estimates[s.color])
                for s in rivals}
        capacity = sum(room.values())
        if capacity:
            fraction = min(1., (minimum - total) / capacity)
            return {c: value + room[c] * fraction for c, value in estimates.items()}
    return estimates


def race_bonus(seat, rates, army_target, road_target, can_settle, hidden=None):
    # Fractional point equivalents. An unplayed card can be a hidden point or
    # the next knight, but cannot simultaneously do both.
    cards = .21 * seat.dev_count if hidden is None else hidden
    if not seat.has_army and seat.knights + 1 >= army_target and seat.dev_count:
        # A card counted as a hidden point cannot also be the next knight.
        # Keep the historical fallback for callers without a hand estimate.
        non_point = 1. if hidden is None else 1. - (hidden / seat.dev_count) ** seat.dev_count
        cards += .85 * non_point
    road = .65 if not seat.has_road and road_target - 1 <= seat.road_length and seat.hand_size >= 2 else 0.
    build = min(.45, .055 * seat.hand_size) + (.1 if can_settle else 0.)
    return min(2.6, cards + road + build + min(.25, .2 * sum(rates)))


@dataclass(frozen=True)
class BuildForecast:
    """Public routes to the rival's next point and mean production per roll."""
    routes: tuple
    rates: tuple
    ratios: tuple
    hand: tuple

    def delay(self, hand, cost):
        # Compare fractional hands to a cost after production and maritime
        # exchanges. Interpolate between whole table rounds. The inputs are
        # expectations, so this is a relative delay rather than a deadline.
        previous = None
        for horizon in (0, 4, 12, 28):
            missing = spare = 0.
            for h, r, target, ratio in zip(hand, self.rates, cost, self.ratios):
                surplus = h + horizon * r - target
                if surplus < 0:
                    missing -= surplus
                else:
                    spare += surplus / ratio
            gap = missing - spare
            if gap <= 0:
                if previous is None:
                    return 0.
                prev_time, prev_gap = previous
                return prev_time + (horizon - prev_time) * prev_gap / (prev_gap - gap)
            previous = horizon, gap
        return 28 + min(24, gap / max(.03, sum(self.rates) / 4))

    def progress(self, hand):
        # Pick the point route again after a trade; it can unlock a different
        # build altogether. A two-point award has extra value when in reach.
        return max((points / (1 + self.delay(hand, cost) / 6)
                    for cost, points in self.routes), default=0.)

    @cached_property
    def readiness(self):
        return self.progress(self.hand)

    def trade_change(self, gets, pays):
        # A submitted offer or acceptance implies the partner can pay. If our
        # estimated hand disagrees, update it while preserving the hand size.
        total = sum(self.hand)
        remaining = max(0., total - sum(pays))
        free_cards = [max(0., h - n) for h, n in zip(self.hand, pays)]
        weight = sum(free_cards)
        surplus = [h * remaining / weight if weight else 0. for h in free_cards]
        before = [h + p for h, p in zip(surplus, pays)]
        after = [h + g for h, g in zip(surplus, gets)]
        return self.progress(after) - self.progress(before)

    def trade_acceleration(self, gets, pays):
        return max(0., self.trade_change(gets, pays))


def build_forecast(board, seat, rates, road_target):
    houses = cities = 0
    for owner, kind in board.buildings.values():
        if owner == seat.color:
            if kind == "CITY":
                cities += 1
            else:
                houses += 1
    routes = []
    if houses and cities < 4:
        routes.append(((0, 0, 0, 2, 3), 1))
    if houses < 5 and board.buildable_node_ids(seat.color):
        routes.append(((1, 1, 1, 1, 0), 1))
    # Only credit a next-road capture if a legal edge can take the title.
    if not seat.has_road and seat.road_length >= road_target - 1:
        road_count = sum(owner == seat.color for owner in board.roads.values()) // 2
        if road_count < 15:
            for edge in board.buildable_edges(seat.color):
                trial = board.copy()
                trial.build_road(seat.color, edge)
                if trial.road_color == seat.color:
                    routes.append(((1, 1, 0, 0, 0), 2))
                    break
    ports = board.get_player_port_resources(seat.color)
    ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)
    return BuildForecast(tuple(routes), tuple(rates), ratios, seat.holdings)


# Regularized logistic fit on frozen v_15 games, predicting a rival wins
# before the observer gets another turn. Coefficients use only public seat
# features. The audit reports held-out checks on two opponent populations.
FINISH_WEIGHTS = (-6.537, 1.589, .845, .882, .543, .976, 1.183, 1.474, 1.021, .098)


def finish_features(seat, army_target, distance):
    forecast = seat.forecast
    options = [(1 / (1 + forecast.delay(forecast.hand, cost) / 4), points)
               for cost, points in forecast.routes] if forecast else []
    ready = max((value for value, _ in options), default=0.)
    road = max((value for value, points in options if points >= 2), default=0.)
    knight = int(not seat.has_army and seat.knights + 1 >= army_target and seat.dev_count > 0)
    return (1., seat.points - 8, seat.threat - seat.points, min(3, seat.dev_count),
            ready, road, knight, min(12, seat.hand_size) / 6,
            sum(forecast.rates) if forecast else 0., distance - 2)


def finish_probability(features):
    return 1 / (1 + exp(-sum(w * x for w, x in zip(FINISH_WEIGHTS, features))))


def robber_scores(board, color, table, goal, hand, actions, pressure=None):
    seats = {s.color: s for s in table.seats}
    colors = set(seats) | {owner for owner, _ in board.buildings.values()} | {color}
    rates = production_rates(board, colors)
    ports = {c: board.get_player_port_resources(c) for c in colors}
    danger = {c: table.threat(c) for c in colors}
    strongest = max((danger[c] for c in colors if c != color), default=0.)
    weights = {c: max(.35, 1. - .13 * (strongest - d)) for c, d in danger.items()}
    # A nine-point seat with empty hands can have less immediate winning
    # pressure than an eight-point rival holding several development cards.
    # Modulate production denial only; the seat-specific simulated effects
    # and the value of a possible theft remain separate comparisons.
    block_weights = weights.copy()
    if (len(table.seats) == 4 and table.target_points == 10 and color in seats
            and max((s.points for s in table.seats if s.color != color), default=0) >= 6):
        order = tuple(s.color for s in table.seats)
        army = max([3] + [s.knights + 1 for s in table.seats if s.has_army])
        chances = {s.color: finish_probability(finish_features(
            s, army, (order.index(s.color) - order.index(color)) % len(order)))
            for s in table.seats if s.color != color}
        peak = max(chances.values())
        for rival, chance in chances.items():
            block_weights[rival] = max(.35, weights[rival] - .8 * (peak - chance))
    if pressure:
        for rival, strength in pressure.items():
            block_weights[rival] *= .45 + .75 * strength
            weights[rival] *= .55 + .65 * strength
    # A rival less able to lift a blockade makes production denial more
    # durable. Keep this small and independent of the value of stealing.
    pool = table.unseen_development
    for seat in table.seats:
        if pool and seat.knight_odds < 1 and seat.color != color:
            prior = knight_chance(pool[0], sum(pool), seat.dev_count)
            revised = knight_chance(pool[0], sum(pool), seat.dev_count, seat.knight_odds)
            block_weights[seat.color] *= 1 + .5 * (prior - revised)
    adjustments = {}
    if table.plan_blocks:
        from .robber_plan import block_adjustments
        adjustments = block_adjustments(board, table, color)
    payout_values = {}

    def block(coord):
        tile = board.map.land_tiles[coord]
        if not tile.resource:
            return 0.
        i = RESOURCES.index(tile.resource)
        pips = 6 - abs(7 - tile.number)
        units = {}
        for node in tile.nodes.values():
            if node in board.buildings:
                c, kind = board.buildings[node]
                units[c] = units.get(c, 0) + (2 if kind == "CITY" else 1)
        total = 0.
        for c, count in units.items():
            alternative = max(0., rates[c][i] - count * pips / 36)
            # Alternate sources include the player's ability to turn production
            # into imports, and excess production on a matching export port.
            imports = sum(r / (2 if resource in ports[c] else 3 if None in ports[c] else 4)
                          for j, (resource, r) in enumerate(zip(RESOURCES, rates[c])) if j != i)
            demand = (1., 1., .8, 1.3, 1.25)[i]
            dependence = demand / (.65 + 4 * alternative + imports)
            if tile.resource in ports[c]:
                dependence += .25
            forecast = getattr(seats.get(c), "forecast", None)
            if (coord, c) in adjustments:
                priority, denied = adjustments[coord,c]
                dependence = priority * (.85 * dependence + 2.5 * denied / count)
            elif forecast and forecast.routes:
                # What is a payout of this particular tile worth to the
                # player it feeds? Blocking their last ore can stall a city.
                key = c, i, count
                if key not in payout_values:
                    after = list(forecast.hand)
                    after[i] += count
                    payout_values[key] = forecast.progress(after) - forecast.readiness
                dependence *= 1 + .8 * payout_values[key]
            sign = -1.5 if c == color else block_weights[c]
            total += sign * count * pips * dependence
        return total

    own = seats.get(color)
    own_plan = own.forecast if own else None

    routes = own_plan.routes if own_plan else ()
    if own_plan and table.target_points - table.own_points <= 2:
        routes = scoring_routes(board, own)

    def points_available(cards):
        best = 0
        for cost, points in routes:
            short = [max(0, n-h) for n, h in zip(cost, cards)]
            exchanges = sum(max(0, h-n) // ratio for h, n, ratio
                            in zip(cards, cost, own_plan.ratios))
            stock = not table.bank or all(n <= b for n, b in zip(short, table.bank))
            if stock and exchanges >= sum(short):
                best = max(best, points)
        return best

    before = points_available(hand)
    finish = table.target_points - table.own_points
    draw_values = []
    for i, need in enumerate(goal):
        after = list(hand)
        after[i] += 1
        points = points_available(after)
        value = (need > hand[i]) / (.5 + 3 * rates[color][i])
        if points > before:
            # An immediate win is worth gambling on even if another tile
            # denies more production. Earlier in the game this is a smaller bonus.
            value += 85 if before < finish <= points else 3 * (points - before)
        draw_values.append(value)

    def steal(victim):
        if victim is None:
            return 0.
        seat = seats.get(victim)
        gain = 1.
        if seat and seat.holdings and seat.hand_size:
            forecast = seat.forecast
            for i, count in enumerate(seat.holdings):
                probability = count / seat.hand_size
                gain += probability * draw_values[i]
                if forecast and count > 0:
                    # Conditional on stealing this type, the victim had at
                    # least one copy. Reallocate the fractional estimate
                    # without changing their known starting hand size.
                    pay = tuple(int(i == j) for j in range(5))
                    denial = -forecast.trade_change((0,)*5, pay)
                    gain += 3 * weights[victim] * probability * denial
        return gain + weights[victim]

    moves = [a for a in actions if a.action_type == ActionType.MOVE_ROBBER]
    blocks = {coord: block(coord) for coord in {a.value[0] for a in moves}}
    thefts = {c: steal(c) for c in {a.value[1] for a in moves}}
    return {a: blocks[a.value[0]] + thefts[a.value[1]] for a in moves}
