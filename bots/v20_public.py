"""Rate opposing seats using public evidence only."""
from catanatron.state_functions import (get_visible_victory_points, get_dev_cards_in_hand,
    get_played_dev_cards, get_longest_road_length, player_num_resource_cards, player_key)
from catanatron.models.enums import RESOURCES
from .intelligence import production_rates


def design(state):
    board = state.board
    rates = production_rates(board, state.colors)
    rows = []
    for color in state.colors:
        pts = get_visible_victory_points(state, color)
        ports = board.get_player_port_resources(color)
        income = rates[color]
        exports = sum(v/(2 if r in ports else 3 if None in ports else 4)
                      for v, r in zip(income, RESOURCES))
        knights = get_played_dev_cards(state, color, "KNIGHT")
        hand = player_num_resource_cards(state, color)
        dev = get_dev_cards_in_hand(state, color)
        rows.append([pts, *income, exports, min(2, len(board.buildable_node_ids(color))),
                     min(7, get_longest_road_length(state, color)), int(board.road_color == color),
                     min(3, knights), int(state.player_state[player_key(state, color)+"_HAS_ARMY"]),
                     min(hand, 7), max(0, hand-7), dev, int(dev > 0 and knights == 2),
                     (state.colors.index(color)-state.current_turn_index) % 4])
    late = min(1., max(0., (max(x[0] for x in rows)-5)/4))
    return [x + [v*late for v in x] for x in rows]


WEIGHTS = (
    0.901124, 0.873146, 1.253001, 1.32296, 0.707474, 0.89834,
    0.955076, 0.21008, 0.181642, -1.797492, 0.191223, -1.068225,
    0.151821, 0.135302, 0.792384, 0.110554, 0.009498, -0.002363,
    -0.195352, 0.051972, -0.082206, 0.219177, 0.234551, 0.312339,
    0.08168, 0.130234, 0.758381, -0.055642, 0.749406, 0.030266,
    0.04412, 0.242539, 0.018029, -0.087159,
)
