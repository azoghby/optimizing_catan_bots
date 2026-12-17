"""Sample routine opponent moves by legal action family in Expert simulations."""
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points
from .v20 import Expert, followup

KINDS = (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUY_DEVELOPMENT_CARD, T.BUILD_ROAD, T.END_TURN)


def context(game):
    kinds = {a.action_type for a in game.playable_actions}
    if len(kinds) < 2 or T.END_TURN not in kinds or not kinds.issubset(KINDS):
        return None
    state = game.state
    points = get_actual_victory_points(state, state.current_color())
    if points >= 8:
        return None
    return (int(points >= 5), sum(1 << i for i, kind in enumerate(KINDS[:-1]) if kind in kinds))


# 2126 games, 64421 moves
COUNTS = {
    (0, 1): (1593, 0, 0, 0, 0),
    (0, 4): (0, 0, 9856, 0, 1960),
    (0, 5): (1292, 0, 0, 0, 0),
    (0, 8): (0, 0, 0, 10098, 7631),
    (0, 9): (364, 0, 0, 3, 0),
    (0, 10): (0, 5560, 0, 325, 0),
    (0, 12): (0, 0, 1707, 1446, 3),
    (0, 13): (236, 0, 0, 19, 0),
    (0, 14): (0, 2772, 0, 196, 0),
    (0, 15): (47, 31, 0, 5, 0),
    (1, 1): (805, 0, 0, 0, 0),
    (1, 4): (0, 0, 4196, 0, 794),
    (1, 5): (578, 0, 0, 0, 0),
    (1, 8): (0, 0, 0, 4481, 2955),
    (1, 9): (133, 0, 0, 4, 0),
    (1, 10): (0, 2564, 0, 232, 0),
    (1, 12): (0, 0, 529, 549, 23),
    (1, 13): (112, 0, 0, 5, 0),
    (1, 14): (0, 1184, 0, 83, 0),
    (1, 15): (25, 23, 0, 1, 0),
}


def new_followup(game, tree, path, rng):
    # Keep the hero's open-loop search and special decisions unchanged.
    key = context(game) if tree is None else None
    if key not in COUNTS:
        return followup(game, tree, path)
    kind = rng.choices(KINDS, weights=COUNTS[key], k=1)[0]
    moves = [a for a in game.playable_actions if a.action_type == kind]
    if len(moves) == 1:
        return moves[0]
    board = game.state.board
    if kind == T.BUILD_ROAD:
        return max(moves, key=lambda a: sum(sum(board.map.node_production[n].values())
                                           for n in a.value if n in board.board_buildable_ids))
    return max(moves, key=lambda a: sum(board.map.node_production[a.value].values()))


class Expert210(Expert):
    LABEL = "Expert 20.10"
    rollout = staticmethod(new_followup)
