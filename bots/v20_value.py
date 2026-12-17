"""Within-board win estimates for simulated worlds only."""
from math import exp

from catanatron.models.enums import RESOURCES
from catanatron.state_functions import (get_actual_victory_points, get_dev_cards_in_hand,
    get_played_dev_cards, get_longest_road_length, get_player_freqdeck)
from .land_strategy import CITY, SETTLEMENT, DEVELOPMENT


def features(state, color):
    board = state.board
    points = get_actual_victory_points(state, color)
    rates = [0.] * 5
    blocked = 0.
    cities = houses = 0
    for n, (owner, kind) in board.buildings.items():
        if owner != color:
            continue
        cities += kind == "CITY"
        houses += kind == "SETTLEMENT"
        for r, v in board.map.node_production[n].items():
            rates[RESOURCES.index(r)] += v * (1 + (kind == "CITY"))
        tile = board.map.land_tiles[board.robber_coordinate]
        if tile.resource and n in tile.nodes.values():
            blocked += (6-abs(7-tile.number)) * (1+(kind == "CITY")) / 36
    ports = board.get_player_port_resources(color)
    ratios = [2 if r in ports else 3 if None in ports else 4 for r in RESOURCES]
    cards = get_player_freqdeck(state, color)
    sites = len(board.buildable_node_ids(color))

    def ready(cost):
        excess = [a-b for a, b in zip(cards, cost)]
        missing = sum(max(0, -d) for d in excess)
        exports = sum(max(0, d)//k for d, k in zip(excess, ratios))
        return 1/(1+max(0, missing-exports))

    knights = get_played_dev_cards(state, color, "KNIGHT")
    road = get_longest_road_length(state, color)
    held = get_dev_cards_in_hand(state, color, "KNIGHT")
    unused = get_dev_cards_in_hand(state, color) - get_dev_cards_in_hand(state, color, "VICTORY_POINT")
    return [points, cities, houses, *rates, blocked, sum(r/k for r,k in zip(rates, ratios)),
            min(sites, 2), min(road, 7), int(board.road_color == color),
            min(3, knights), held, int(knights < 3 <= knights+held), unused,
            min(sum(cards), 7), max(0, sum(cards)-7), ready(CITY) if houses and cities < 4 else 0.,
            ready(SETTLEMENT) if sites and houses < 5 else 0., ready(DEVELOPMENT),
            (state.colors.index(color)-state.current_turn_index) % 4]


def design(state):
    rows = [features(state, c) for c in state.colors]
    late = min(1., max(0., (max(x[0] for x in rows)-5)/4))
    return [x + [v*late for v in x] for x in rows]


WEIGHTS = (
    0.615383, 0.599014, 0.313488, 0.963502, 1.411636, 1.357703,
    0.8914, 1.09833, -0.817391, 0.566062, 0.197973, 0.159613,
    -1.320884, 0.101671, -0.162876, 0.633114, 0.682197, 0.118259,
    0.085107, 0.366524, 0.143686, 0.134106, 0.002262, 0.425256,
    -0.842292, -0.330604, 0.061734, 0.116124, 0.181333, 0.431686,
    0.473364, 0.220894, 0.318952, -0.007446, 0.092794, 0.026666,
    -0.118457, -0.208928, 0.366131, 0.162044, 0.014672, 0.041717,
    0.037914, 0.273739, 0.061635, -0.087219,
)


def probabilities(state):
    scores = [sum(a*b for a, b in zip(row, WEIGHTS, strict=True)) for row in design(state)]
    peak = max(scores)
    mass = [exp(s-peak) for s in scores]
    total = sum(mass)
    return dict(zip(state.colors, (m/total for m in mass)))


def leaf(game, hero):
    # Map probability zero and one to the same utilities as terminal leaves.
    return 20*probabilities(game.state)[hero]-10
