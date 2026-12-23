"""Search deterministic build sequences using the acting seat's cards and the public board.

A search edge pays for one build, optionally buying its missing cards at ports
or the bank. The engine's board methods adjudicate connections, blocking, new
ports, and Longest Road. Every decision replans from the observed position.
"""
from dataclasses import dataclass

from catanatron.models.enums import Action, ActionType as T, RESOURCES
from .army_draw import army_purchase
from .land_strategy import CITY, ROAD, ROAD_SETTLEMENT, SETTLEMENT

BUILD_COSTS = {T.BUILD_CITY: CITY, T.BUILD_SETTLEMENT: SETTLEMENT, T.BUILD_ROAD: ROAD}
MAX_BUILDS = 4
MAX_POSITIONS = 88


def fund(cost, hand, bank, rates, production, preserve=None):
    """Buy missing resources with true surplus. Return remaining hand, bank, and first trade."""
    missing = sum(max(0, n - h) for n, h in zip(cost, hand))
    if not missing:
        return tuple(h - n for h, n in zip(hand, cost)), tuple(b + n for b, n in zip(bank, cost)), None
    if missing > sum(max(0, h - n) // rate for n, h, rate in zip(cost, hand, rates)):
        return None
    if any(n - h > b for n, h, b in zip(cost, hand, bank)):
        return None

    h, b = list(hand), list(bank)
    first = None
    for want in range(5):
        while h[want] < cost[want]:
            donors = (i for i in range(5) if h[i] - cost[i] >= rates[i])
            # Spend the cheapest exchange first. Preserve scarce leftovers
            # when two resources trade at the same rate.
            give = min(donors, key=lambda i: (i == preserve, rates[i], -production[i], cost[i] - h[i], i))
            rate = rates[give]
            h[give] -= rate
            b[give] += rate
            h[want] += 1
            b[want] -= 1
            if first is None:
                first = (RESOURCES[give],) * rate + (None,) * (4-rate) + (RESOURCES[want],)
    return tuple(v - n for v, n in zip(h, cost)), tuple(v + n for v, n in zip(b, cost)), first


def payments(cost, hand, bank, rates, production, finishing):
    primary = fund(cost, hand, bank, rates, production)
    if primary is None:
        return
    yield primary
    if not finishing or primary[2] is None:
        return
    # The cheapest donor for this piece can be indispensable for the next.
    # Try preserving each surplus resource, suppressing equivalent payments.
    seen = {primary[0]}
    for i, available in enumerate(hand):
        if available - cost[i] < rates[i]:
            continue
        alternative = fund(cost, hand, bank, rates, production, preserve=i)
        if alternative and alternative[0] not in seen:
            seen.add(alternative[0])
            yield alternative


@dataclass
class Position:
    board: object
    hand: tuple
    bank: tuple
    first: object
    points_gained: int
    income: float
    houses: int
    cities: int
    roads: int
    free_roads: int = 0


def targets_for_build(pos, color, kind, hand_after_payment, depth):
    board = pos.board
    if kind == T.BUILD_CITY:
        if not pos.houses or pos.cities >= 4:
            return ()
        return [n for n, (owner, building) in board.buildings.items()
                if owner == color and building == 'SETTLEMENT']
    if kind == T.BUILD_SETTLEMENT:
        return board.buildable_node_ids(color) if pos.houses < 5 else ()

    if pos.roads >= 15:
        return ()
    needed = max(5, board.road_length + 1)
    extra_roads = min(hand_after_payment[:2])
    may_trade_for_another = pos.roads + 2 >= needed and sum(hand_after_payment) >= 4
    award_possible = (board.road_color != color and
                      (pos.roads + 1 + extra_roads >= needed or may_trade_for_another))
    can_settle_later = sum(hand_after_payment) >= 4 and pos.houses < 5 and depth + 1 < MAX_BUILDS
    return board.buildable_edges(color) if award_possible or can_settle_later else ()


def project_build(land, pos, kind, target, first, hand, bank):
    color = land.color
    trial = pos.board.copy()
    houses, cities, roads = pos.houses, pos.cities, pos.roads
    income = pos.income
    if kind == T.BUILD_CITY:
        trial.build_city(color, target)
        houses -= 1
        cities += 1
        income += land.building_gain(kind, target)
    elif kind == T.BUILD_SETTLEMENT:
        trial.build_settlement(color, target)
        houses += 1
        income += land.building_gain(kind, target) + (.085 if land.contested(target) else 0)
    else:
        trial.build_road(color, target)
        roads += 1
    award = 2 * (int(trial.road_color == color) - int(pos.board.road_color == color))
    points = pos.points_gained + int(kind != T.BUILD_ROAD) + award
    free = max(0, pos.free_roads - 1)
    if free and (roads == 15 or not trial.buildable_edges(color)):
        free = 0
    return Position(trial, hand, bank, first, points, income, houses, cities, roads, free)


def search_builds(land, actions, default_action, draw=None):
    color = land.color
    kinds = {a.action_type for a in actions}
    if draw is None and not kinds.intersection((*BUILD_COSTS, T.MARITIME_TRADE)):
        return default_action, False
    remaining = land.table.target_points - land.table.own_points
    held = list(land.hand)
    bank = list(land.table.bank or (0,)*5)
    if draw and draw.action_type == T.PLAY_YEAR_OF_PLENTY:
        for resource in draw.value:
            index = RESOURCES.index(resource)
            held[index] += 1
            bank[index] -= 1
    count = sum(held)
    # A normal build directly available with a small hand is already ranked
    # by LandPlan. Search when exchanges, a road award or multiple builds fit.
    if not draw and not land.table.free_roads and count < 6 and T.MARITIME_TRADE not in kinds and (
            land.board.road_color == color or land.roads_used + count // 2 < 5):
        return default_action, False

    legal = set(actions)
    production = tuple(land.production[r] for r in RESOURCES)
    root = Position(land.board, tuple(held), tuple(bank),
                    draw, 0, 0., land.settlements, land.cities, land.roads_used,
                    2 if draw and draw.action_type == T.PLAY_ROAD_BUILDING else land.table.free_roads)
    frontier = [root]
    best_value = 0.
    best = default_action
    budget = MAX_POSITIONS
    # These choices can provide extra cards or a better negotiated price
    # before building. Interrupt them only for a guaranteed finish.
    defer = default_action.action_type in {T.PLAY_KNIGHT_CARD, T.PLAY_YEAR_OF_PLENTY,
            T.PLAY_ROAD_BUILDING, T.PLAY_MONOPOLY, T.OFFER_TRADE}

    def value(pos):
        spent = count - sum(pos.hand)
        followup = 0.
        if pos.points_gained == 1 and pos.first.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
            followup = land.followup_chance(pos.first.action_type, pos.first.value)
        exposure = 0.
        if pos.board.road_color == color and land.board.road_color != color:
            exposure = land.road_retake(pos.board)
        return (16 * pos.points_gained + 8 * followup - 20 * exposure + pos.income * (11 if remaining <= 2 else 22)
                - .65 * spent + .1 * (pos.first == default_action))

    for depth in range(MAX_BUILDS):
        following = []
        for pos in frontier:
            board = pos.board
            ports = board.get_player_port_resources(color)
            rates = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)
            for kind, cost in BUILD_COSTS.items():
                if pos.free_roads:
                    if kind != T.BUILD_ROAD:
                        continue
                    options = ((pos.hand, pos.bank, None),)
                else:
                    options = payments(cost, pos.hand, pos.bank, rates, production, remaining <= 2)
                for hand, bank, trade in options:
                    targets = (board.buildable_edges(color) if pos.free_roads else
                               targets_for_build(pos, color, kind, hand, depth))
                    for target in sorted(targets):
                        first = pos.first or (Action(color, T.MARITIME_TRADE, trade) if trade
                                              else Action(color, kind, target))
                        if first not in legal:
                            continue
                        if budget <= 0:
                            break
                        budget -= 1
                        result = project_build(land, pos, kind, target, first, hand, bank)
                        if result.points_gained >= remaining:
                            return first, True
                        score = value(result)
                        if not defer and result.points_gained and score > best_value:
                            best_value, best = score, first
                        if sum(hand) >= 2 or result.free_roads:
                            following.append(result)
        if not following or not budget:
            break
        # Keep a mix of continuation states. Near an award, extending an
        # existing chain is a useful tiebreak between otherwise equal roads.
        following.sort(key=lambda p: (value(p), p.board.road_lengths.get(color, 0),
                                      len(p.board.buildable_node_ids(color))), reverse=True)
        frontier = following[:8]
    return best, False

def expansion_finish(land, actions):
    """Fund the whole shortest road-to-settlement route in one plan."""
    if land.settlements >= 5 or land.sites or land.table.own_points + 1 < land.table.target_points:
        return
    board, color = land.board, land.color
    card = next((a for a in actions if a.action_type == T.PLAY_ROAD_BUILDING), None)
    free = 2 if card else land.table.free_roads
    ports = land.ports
    rates = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)
    production = tuple(land.production[r] for r in RESOURCES)
    frontier = {n: None for n in land.network}
    seen = set(frontier)
    for distance in range(1, 16 - land.roads_used):
        paid = max(0, distance - free)
        cost = (1 + paid, 1 + paid, 1, 1, 0)
        payment = fund(cost, land.hand, land.table.bank or (0,)*5, rates, production)
        if not payment:
            return
        following = {}
        for node, first_edge in frontier.items():
            for end in sorted(board.buildable_subgraph[node]):
                if end in seen or end in board.buildings or board.get_edge_color((node, end)):
                    continue
                seen.add(end)
                edge = first_edge or tuple(sorted((node, end)))
                if end in board.board_buildable_ids:
                    move = (card or (Action(color, T.MARITIME_TRADE, payment[2])
                            if payment[2] and not free else Action(color, T.BUILD_ROAD, edge)))
                    if move in actions:
                        return move
                following[end] = edge
        if not following:
            return
        frontier = following


def road_finish(land, actions, *, max_length=5, budget=1000):
    """Find an affordable trail taking Longest Road before committing any cards."""
    board, color = land.board, land.color
    if board.road_color == color:
        return
    target = max(5, board.road_length + 1)
    card = next((a for a in actions if a.action_type == T.PLAY_ROAD_BUILDING), None)
    free = 2 if card else land.table.free_roads
    lower = max(1, target - land.roads_used)
    upper = min(max_length, 15 - land.roads_used, free + sum(land.hand) // 2)
    if upper < lower:
        return
    ports = board.get_player_port_resources(color)
    rates = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)
    production = tuple(land.production[r] for r in RESOURCES)
    legal = set(actions)
    # Keep a separate budget from the city/settlement beam. An award often
    # requires crossing a low-value intermediate edge to join two old roads.
    for length in range(lower, upper + 1):
        paid = max(0, length - free)
        payment = fund((paid, paid, 0, 0, 0), land.hand, land.table.bank or (0,)*5,
                       rates, production)
        if payment is None:
            break
        trade = Action(color, T.MARITIME_TRADE, payment[2]) if payment[2] else None
        first = card or (None if free else trade)
        if first and first not in legal:
            continue
        seen = set()
        def extend(pos, placed, move):
            nonlocal budget
            children = []
            for edge in sorted(pos.buildable_edges(color)):
                path = placed | {edge}
                if path in seen:
                    continue
                seen.add(path)
                if not budget:
                    break
                budget -= 1
                step = move or Action(color, T.BUILD_ROAD, edge)
                if step not in legal:
                    continue
                trial = pos.copy()
                trial.build_road(color, edge)
                if trial.road_color == color:
                    return step
                if len(path) < length:
                    children.append((trial, path, step))
            children.sort(key=lambda c: c[0].road_lengths[color], reverse=True)
            for child in children:
                result = extend(*child)
                if result:
                    return result
        result = extend(board, frozenset(), first)
        if result or not budget:
            return result


def contested_plenty_expansion(land, actions):
    """A road can give a ready Year of Plenty a site to fund immediately."""
    if land.sites or land.settlements >= 5:
        return
    needs = [r for r, cost, held in zip(RESOURCES, ROAD_SETTLEMENT, land.hand)
             for _ in range(max(0, cost - held))]
    if not 1 <= len(needs) <= 2:
        return
    draws = [a.value for a in actions if a.action_type == T.PLAY_YEAR_OF_PLENTY]
    if not any(all(draw.count(r) >= needs.count(r) for r in needs) for draw in draws):
        return
    # A rival can occupy the site before our next turn. Choose among roads
    # that enter such a site now, preserving the existing site valuation.
    targets = [(land.site(node), a) for a in actions if a.action_type == T.BUILD_ROAD
               for node in a.value if node in land.board.board_buildable_ids
               and node not in land.network and land.contested(node)]
    if targets:
        return max(targets, key=lambda pair: pair[0])[1]


def tactical_action(land, actions, default_action):
    if land.table.free_roads:
        if land.table.own_points >= land.table.target_points - 2:
            win = expansion_finish(land, actions) or road_finish(land, actions)
            if win:
                return win
        return search_builds(land, actions, default_action)[0]
    if not any(a.action_type == T.END_TURN for a in actions):
        return default_action
    best, wins = search_builds(land, actions, default_action)
    if wins:
        return best
    if land.table.target_points - land.table.own_points > 2:
        if (land.table.own_points >= 4 and best.action_type in (T.END_TURN, T.BUY_DEVELOPMENT_CARD)
                and any(a.action_type == T.PLAY_YEAR_OF_PLENTY for a in actions)):
            return contested_plenty_expansion(land, actions) or best
        return army_purchase(land, actions, best)

    # A deterministic draw can be the first step of a road/port/build line.
    # Only override the normal decision when that complete line is found.
    draws = [a for a in actions if a.action_type in (T.PLAY_YEAR_OF_PLENTY, T.PLAY_ROAD_BUILDING)]
    for draw in sorted(draws, key=lambda a: a != best):
        _, finishes = search_builds(land, actions, best, draw)
        if finishes:
            return draw
    return expansion_finish(land, actions) or road_finish(land, actions) or army_purchase(land, actions, best)
