"""Decide when to buy development cards and when to spend each playable card."""
from collections import Counter

from catanatron.models.enums import ActionType as T, RESOURCES

from .knight_inference import knight_chance
from .army_draw import knight_leverage, point_draw_chance
from .production_forecast import RoundForecast
from .land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, SETTLEMENT
CARD_ACTIONS = {T.BUY_DEVELOPMENT_CARD, T.PLAY_KNIGHT_CARD, T.PLAY_ROAD_BUILDING,
                T.PLAY_YEAR_OF_PLENTY, T.PLAY_MONOPOLY}


def deficit(hand, cost):
    return sum(max(0, n - h) for n, h in zip(cost, hand))


def development_scores(color, hand, board, actions, table, production, goals,
                       road_value, road_distance):
    """Compare only legal cards. A negative score means keep the card or its purchase cost."""
    cards = [a for a in actions if a.action_type in CARD_ACTIONS]
    if not cards:
        return {}

    own = next((s for s in table.seats if s.color == color), None)
    others = [s for s in table.seats if s.color != color]
    remaining = table.target_points - table.own_points
    before_roll = any(a.action_type == T.ROLL for a in actions)
    holder = next((s for s in table.seats if s.has_army), None)
    owns_army = holder is not None and holder.color == color
    army_gap = max(3, holder.knights + 1 if holder else 3) - (own.knights if own else 0)
    build_costs = {tuple(cost) for cost, _ in goals if tuple(cost) in (CITY, SETTLEMENT)}
    initial_gaps = {tuple(cost): deficit(hand, cost) for cost, _ in goals}
    rates = tuple(production[r] for r in RESOURCES)

    conversion = getattr(table, "card_port_builds", False)
    if conversion:
        ports = board.get_player_port_resources(color)
        ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)

    def funded(cards, cost, stock):
        gaps = [max(0, need - have) for have, need in zip(cards, cost)]
        return (sum(gaps) <= sum(max(0, h - n) // rate for h, n, rate in zip(cards, cost, ratios))
                and (not stock or all(g <= available for g, available in zip(gaps, stock))))

    def windfall(after, stock=None):
        # A card matters most when it converts into a legal point this turn.
        # Check every feasible goal because the best build can change after a draw.
        best = 0.
        for cost, gap in initial_gaps.items():
            if conversion and cost in build_costs:
                if funded(hand, cost, table.bank) or not funded(after, cost, stock):
                    continue
            elif gap == 0 or deficit(after, cost) > 0:
                continue
            if cost in build_costs:
                value = 100 if remaining <= 1 else 9 if cost == CITY else 8
            elif cost == DEVELOPMENT:
                value = 2.
            else:
                value = 4.
            best = max(best, value)
        return best

    def buying():
        after = tuple(h - n for h, n in zip(hand, DEVELOPMENT))
        score = 5.75 + min(3, max(0, sum(hand) - 7))
        unseen = getattr(table, "unseen_development", ()) or (14, 5, 2, 2, 2)
        count = max(1, sum(unseen))
        if remaining <= 1:
            score += 30 * point_draw_chance(table, color, unseen)
        # If another seat could finish before we play again, a VP drawn now
        # can beat saving for a future build. Count only immediately payable
        # draws and use sampling without replacement for a two-point finish.
        imminent = any(getattr(s, "points", 0) >= table.target_points - 2 and
                       table.threat(s.color) >= table.target_points - .65 for s in others)
        if imminent and remaining in (1, 2) and unseen[1] >= remaining:
            draws = min(hand[i] for i in (2, 3, 4))
            undealt = count - sum(getattr(s, "dev_count", 0) for s in others)
            draws = min(draws, undealt)
            if draws >= remaining:
                score += 36 * point_draw_chance(table, color, unseen, draws, remaining)
        if not owns_army and army_gap == 1 and not table.own_knights_in_hand:
            score += 4 * unseen[0] / count
        if not owns_army and army_gap <= 2 and table.own_knights_in_hand < army_gap:
            score += 2.
        if (owns_army and not any(a.action_type == T.BUILD_CITY for a in actions)
                and any(s.knights >= own.knights - 1 and getattr(s, "dev_count", 0) for s in others)):
            score += 10 * unseen[0] / count * knight_leverage(table, color, actions, unseen)
        # Compare the identical dice futures with and without the purchase.
        # This credits clustered payouts and surplus that a port can convert.
        purchases = build_costs.copy()
        if ROAD_SETTLEMENT in initial_gaps and initial_gaps[ROAD_SETTLEMENT] <= 2:
            purchases.add(ROAD_SETTLEMENT)
        if purchases and sum(hand) <= 9 and len(table.seats) >= 2:
            forecast = RoundForecast(board, color, len(table.seats))
            # A city doubles one particular settlement. Early in a slow race,
            # price the cards that upgrade can produce over the next six rounds.
            # Discount the occupied hex since the robber may move again.
            city_income = 0.
            if CITY in build_costs and remaining > 2:
                blocked = board.map.land_tiles[board.robber_coordinate]
                for node, (owner, kind) in board.buildings.items():
                    if owner == color and kind == "SETTLEMENT":
                        income = sum((6 - abs(7 - t.number)) / 36
                                     * (.5 if t is blocked else 1.)
                                     for t in board.map.adjacent_tiles[node] if t.resource)
                        city_income = max(city_income, income)
            leader = max((table.threat(s.color) for s in others), default=0)
            horizon = min(6, remaining, max(1, table.target_points - leader)) * len(table.seats)
            losses = []
            for cost in purchases:
                delay = forecast.chance(hand, cost) - forecast.chance(after, cost)
                weight = 14 if remaining <= 1 else 12
                if cost == CITY and remaining > 2:
                    weight = 8 + 2 * horizon * city_income
                losses.append(weight * delay)
            return score - max(losses)
        for cost in build_costs:
            missing = initial_gaps[cost]
            if missing <= 1 and deficit(after, cost) > missing:
                # Hold a nearly complete build when the last card has a
                # credible source. Remote ore with no income can take ages.
                income = max((r for h, n, r in zip(hand, cost, rates) if h < n), default=1.)
                if income >= .075:
                    score -= 8.
                    break
        return score

    def knight():
        if army_gap == 1 and not owns_army:
            return 105 if remaining <= 2 else 19
        if owns_army:
            # A tie leaves the award with its holder. The rival can overtake
            # on its very next turn only with a ready knight and a tied count.
            unseen = getattr(table, "unseen_development", ()) or (14, 5, 2, 2, 2)
            total = sum(unseen)
            for rival in others:
                draws = min(total, getattr(rival, "dev_count", 0))
                if rival.knights != holder.knights or not draws:
                    continue
                if knight_chance(unseen[0], total, draws, getattr(rival, "knight_odds", 1.)) > .44:
                    return 18 if table.threat(rival.color) >= table.target_points - 2 else 11
        tile = board.map.land_tiles[board.robber_coordinate]
        block = sum(2 if kind == "CITY" else 1 for node in tile.nodes.values()
                    for owner, kind in [board.buildings.get(node, (None, None))]
                    if owner == color)
        pips = 6 - abs(7 - tile.number) if tile.number else 0
        blocked_pips = block * pips
        if blocked_pips >= 4 or (block and pips >= 2 and table.own_knights_in_hand > 1):
            return 10 + min(5, blocked_pips * .5)
        # With several knights, spending one now starts the one-per-turn clock.
        # With one available knight, keep it for defense if the army is secured.
        if before_roll:
            return 0.
        threat = max((table.threat(s.color) for s in others if s.hand_size), default=0)
        steal = any(s.hand_size for s in others)
        # A voluntary Knight lifts the existing blockade. Price the income
        # restored to a rival against the best replacement hex.
        def pressure(hex_tile):
            if not hex_tile.number:
                return 0.
            units = 0.
            for node in hex_tile.nodes.values():
                if node in board.buildings:
                    owner, kind = board.buildings[node]
                    weight = (-1.5 if owner == color else
                              .55 + .65 * min(1., table.threat(owner) / table.target_points))
                    units += weight * (2 if kind == "CITY" else 1)
            return units * (6 - abs(7 - hex_tile.number))

        alternatives = [pressure(t) for coord, t in board.map.land_tiles.items()
                        if coord != board.robber_coordinate]
        blockade = min(4., max(-10., .95 * (max(alternatives, default=0.) - pressure(tile))))
        # Reserve our last knight when another block would shut down a city.
        # A live army race instead rewards starting the one-card-per-turn clock.
        needs_cover = any(
            (6 - abs(7 - t.number)) * sum(2 for n in t.nodes.values()
                if board.buildings.get(n) == (color, "CITY")) >= 8
            for t in board.map.land_tiles.values() if t.number and t is not tile)
        progressing_army = not holder and any(s.knights >= 2 and getattr(s, "dev_count", 0)
                                               for s in others)
        reserve = (12 if needs_cover and table.own_knights_in_hand == 1 and not progressing_army
                   and threat < table.target_points - 2 else 0)
        return ((4 if not owns_army and army_gap <= 3 else -3) - reserve
                + blockade + 2 * steal + 3 * (table.own_knights_in_hand > 1)
                + 3 * (threat >= table.target_points - 2))

    def roads():
        edges = board.buildable_edges(color)
        if any(road_distance(edge) is not None for edge in edges):
            return 105 if remaining <= 2 else 18
        if before_roll:
            return 0.
        routes = {edge: road_value(edge) for edge in edges}
        expansion = max(routes.values(), default=0.)
        if expansion <= 0:
            return -1.
        if deficit(hand, SETTLEMENT) > 1:
            # Waiting conceals the intended settlement and preserves both
            # free roads. An opponent who can take our best edge changes that.
            valuable = {edge for edge, value in routes.items() if value >= .8 * expansion}
            if not any(valuable.intersection(board.buildable_edges(s.color)) for s in others):
                return -1.
        return 6 + min(5., 10 * expansion) + 3 * (deficit(hand, SETTLEMENT) <= 1)

    monopoly_available = any(a.action_type == T.PLAY_MONOPOLY for a in cards)
    ports = board.get_player_port_resources(color) if monopoly_available else set()

    def monopoly_trade_payoff(after, resource_index):
        # A known haul can fund immediate port conversions. Reserve cards
        # needed for the build itself before counting the tradeable surplus.
        resource = RESOURCES[resource_index]
        rate = 2 if resource in ports else 3 if None in ports else 4
        best = 0.
        for cost in build_costs:
            gap = deficit(after, cost)
            if gap == 0:
                continue
            needed = [max(0, n - h) for n, h in zip(cost, after)]
            if table.bank and any(n > b for n, b in zip(needed, table.bank)):
                continue
            if hand[resource_index] - cost[resource_index] >= rate * gap:
                continue
            if after[resource_index] - cost[resource_index] >= rate * gap:
                best = max(best, 95 if remaining <= 1 else 6)
        return best

    def monopoly_denial(index):
        # A small haul can still prevent a winning build. Check whether the
        # rival retains another equally good route, including port exchanges.
        danger = 0.
        for rival in others:
            forecast = getattr(rival, "forecast", None)
            if not forecast or not forecast.routes or table.threat(rival.color) < table.target_points - 3:
                continue
            samples = rival.hand_worlds or (rival.holdings,)
            delays = 0
            for cards in samples:
                if not cards or not cards[index]:
                    continue
                best = best_after = 0
                for cost, points in forecast.routes:
                    def funded(removed):
                        gap = surplus = 0
                        for j, (held, need, ratio) in enumerate(zip(cards, cost, forecast.ratios)):
                            diff = (0 if removed and j == index else int(held)) - need
                            gap += max(0, -diff)
                            surplus += max(0, diff) // ratio
                        return surplus >= gap
                    if points > best and funded(False):
                        best = points
                    if points > best_after and funded(True):
                        best_after = points
                delays += best > best_after
            weight = 12 if rival.points >= table.target_points - 1 else 4
            danger = max(danger, weight * delays / len(samples))
        return danger

    scores = {}
    for action in cards:
        t = action.action_type
        if t == T.BUY_DEVELOPMENT_CARD:
            score = buying()
        elif t == T.PLAY_KNIGHT_CARD:
            score = knight()
        elif t == T.PLAY_ROAD_BUILDING:
            score = roads()
        elif before_roll:
            # The roll supplies information for free and a seven could
            # otherwise discard part of the windfall.
            score = -1.
        elif t == T.PLAY_MONOPOLY:
            i = RESOURCES.index(action.value)
            # Estimate the haul from observed gains, spending, and public hand
            # sizes. The browser does not display exact per-resource bank counts.
            worlds = getattr(table, "monopoly_worlds", ())
            if worlds:
                outcomes = Counter(world[i] for world in worlds)
            else:
                estimated = sum(s.holdings[i] for s in others if s.holdings)
                outcomes = {estimated: 1}
            score = 0.
            for take, frequency in outcomes.items():
                after = list(hand)
                after[i] += int(take)
                payoff = windfall(after, table.bank) if take else 0.
                if take and not conversion:
                    payoff = max(payoff, monopoly_trade_payoff(after, i))
                # Beyond a feasible build, excess copies usually buy other
                # resources at this seat's exchange rate. Eight wood need
                # not be worth eight immediately useful cards.
                useful = min(take, max((max(0, cost[i] - hand[i])
                                        for cost in initial_gaps), default=0))
                rate = 2 if action.value in ports else 3 if None in ports else 4
                buying_power = useful + (take - useful) / rate
                gain = (2.3 * min(8, buying_power) - 7.6 + payoff
                        + min(take, 3) / (2 + 9 * rates[i] + hand[i]))
                score += frequency * gain
            score = score / sum(outcomes.values()) + monopoly_denial(i)
        else:
            after = list(hand)
            for resource in action.value:
                after[RESOURCES.index(resource)] += 1
            stock = tuple(b - (a - h) for b, a, h in zip(table.bank, after, hand)) if conversion else ()
            payoff = windfall(after, stock)
            scarcity = sum(1 / (.5 + 3 * rates[i] + hand[i])
                           for i, resource in enumerate(RESOURCES)
                           for _ in range(after[i] - hand[i]))
            score = payoff + .25 * scarcity if payoff else -1.
        scores[action] = score
    return scores
