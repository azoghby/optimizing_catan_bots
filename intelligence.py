"""Assess visible production, races and robber choices from an acting seat's view."""
from catanatron.models.enums import RESOURCES, ActionType


def production_rates(board, colors):
    rates = {color: [0.] * 5 for color in colors}
    for node, (color, building) in board.buildings.items():
        for resource, p in board.map.node_production[node].items():
            rates[color][RESOURCES.index(resource)] += p * (2 if building == "CITY" else 1)
    return rates


def race_bonus(seat, rates, army_target, road_target, can_settle):
    # Fractional point equivalents. An unplayed card can be a hidden point or
    # the next knight, but cannot simultaneously do both.
    cards = .21 * seat.dev_count
    if not seat.has_army and seat.knights + 1 >= army_target and seat.dev_count:
        cards += .85
    road = .65 if not seat.has_road and road_target - 1 <= seat.road_length and seat.hand_size >= 2 else 0.
    build = min(.45, .055 * seat.hand_size) + (.1 if can_settle else 0.)
    return min(2.6, cards + road + build + min(.25, .2 * sum(rates)))


def robber_scores(board, color, table, goal, hand, actions):
    seats = {s.color: s for s in table.seats}
    colors = set(seats) | {owner for owner, _ in board.buildings.values()} | {color}
    rates = production_rates(board, colors)
    ports = {c: board.get_player_port_resources(c) for c in colors}
    danger = {c: table.threat(c) for c in colors}
    strongest = max((danger[c] for c in colors if c != color), default=0.)
    weights = {c: max(.35, 1. - .13 * (strongest - d)) for c, d in danger.items()}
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
            sign = -1.5 if c == color else weights[c]
            total += sign * count * pips * dependence
        return total

    def steal(victim):
        if victim is None:
            return 0.
        seat = seats.get(victim)
        gain = 1.
        if seat and seat.holdings and seat.hand_size:
            gain += sum(n / seat.hand_size * (need > have) / (.5 + 3 * r)
                        for n, need, have, r in zip(seat.holdings, goal, hand, rates[color]))
        return gain + weights[victim]

    moves = [a for a in actions if a.action_type == ActionType.MOVE_ROBBER]
    blocks = {coord: block(coord) for coord in {a.value[0] for a in moves}}
    thefts = {c: steal(c) for c in {a.value[1] for a in moves}}
    return {a: blocks[a.value[0]] + thefts[a.value[1]] for a in moves}
