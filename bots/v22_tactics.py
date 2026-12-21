"""Public threat management and tactical safeguards shared by V22 and its sparring partners."""

from catanatron.models.enums import RESOURCES
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points,
    get_largest_army,
    get_played_dev_cards,
    get_player_freqdeck,
    get_visible_victory_points,
    player_num_resource_cards,
)

from .intelligence import production_rates
from .land_strategy import LandPlan
from .trade_policy import TradeTable
from .turn_search import road_finish
from .v20_5 import PlanningBoard
from .v21 import immediate

BUILDS = {T.BUILD_ROAD, T.BUILD_SETTLEMENT, T.BUILD_CITY, T.BUY_DEVELOPMENT_CARD}


def takes_army(state, hero):
    owner, n = get_largest_army(state)
    return owner != hero and get_played_dev_cards(state, hero, "KNIGHT") >= max(
        2, n or 0
    )


def finish(game, actions):
    """Secure deterministic wins before strategy, pricing or sampled search.

    When combining awards pay for roads first. Never count a Knight and
    Road Building on the same turn. Recompute after every payment or build.
    """
    s = game.state
    c = s.current_color()
    gap = game.vps_to_win - get_actual_victory_points(s, c)
    if gap > 4 or s.is_initial_build_phase or s.is_resolving_trade:
        return None
    knight = next((a for a in actions if a.action_type == T.PLAY_KNIGHT_CARD), None)
    army = knight and takes_army(s, c)
    if army and gap <= 2:
        return knight
    direct = immediate(game, actions)
    if direct:
        return direct
    if not any(a.action_type == T.END_TURN for a in actions):
        return None
    if army and gap <= 3:
        point = next(
            (a for a in actions if a.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT)),
            None,
        )
        if point:
            return point
    if gap > 2 and not army:
        return None
    if s.board.road_color == c:
        return None
    hand = get_player_freqdeck(s, c)
    production = dict(zip(RESOURCES, production_rates(s.board, s.colors)[c]))
    table = TradeTable((), c, bank=tuple(s.resource_freqdeck))
    land = LandPlan(c, hand, PlanningBoard.snapshot(s.board), table, production)
    return road_finish(
        land, [a for a in actions if not army or a.action_type != T.PLAY_ROAD_BUILDING]
    )


def first_fork(state, color):
    """One strategic intervention after rolling. Never redirect a payment sequence."""
    for row in reversed(state.action_records):
        a = row.action
        if a.action_type == T.END_TURN:
            return False
        if a.color == color:
            if a.action_type == T.ROLL:
                return True
            if a.action_type in BUILDS or a.action_type in (
                T.MARITIME_TRADE,
                T.OFFER_TRADE,
                T.CONFIRM_TRADE,
                T.PLAY_YEAR_OF_PLENTY,
                T.PLAY_ROAD_BUILDING,
            ):
                return False
    return False


def visible_gain(game, action):
    if action.action_type not in (
        T.BUILD_ROAD,
        T.BUILD_CITY,
        T.BUILD_SETTLEMENT,
        T.PLAY_KNIGHT_CARD,
    ):
        return 0
    copy = game.copy()
    copy.execute(action)
    c = action.color
    return get_visible_victory_points(copy.state, c) - get_visible_victory_points(
        game.state, c
    )


def exposure(game, action):
    """Small cost for becoming the visible leader and for a vulnerable award.

    A simulated reply can outweigh this prior. Never look up an opponent's
    private VP or cards. This is a ranking adjustment, not a win probability.
    """
    s = game.state
    hero = action.color
    gain = visible_gain(game, action)
    if not gain:
        return 0.0
    visible = get_visible_victory_points(s, hero)
    rivals = [c for c in s.colors if c != hero]
    lead = visible + gain - max(get_visible_victory_points(s, c) for c in rivals)
    if lead <= 0 or visible + gain < 6:
        return 0.0
    cost = 0.035 * min(2, lead)
    if action.action_type == T.BUILD_ROAD:
        board = PlanningBoard.snapshot(s.board)
        board.build_road(hero, action.value)
        for c in rivals:
            if player_num_resource_cards(s, c) < 1:
                continue
            if (
                sum(owner == c for owner in board.roads.values()) // 2
                < board.road_length
            ):
                continue
            for edge in sorted(board.buildable_edges(c)):
                reply = board.copy()
                reply.build_road(c, edge)
                if reply.road_color == c:
                    return cost + 0.12
    return cost


def alternative_builds(game, actions, base):
    """Keep one productive placement of each type and the strongest road extension."""
    board = game.state.board
    moves = []
    for kind in (
        T.BUILD_CITY,
        T.BUILD_SETTLEMENT,
        T.BUY_DEVELOPMENT_CARD,
        T.BUILD_ROAD,
    ):
        if kind == base.action_type:
            continue
        options = [a for a in actions if a.action_type == kind]
        if not options:
            continue
        if kind == T.BUILD_ROAD:

            def merit(a):
                trial = PlanningBoard.snapshot(board)
                trial.build_road(a.color, a.value)
                sites = set(trial.buildable_node_ids(a.color)) - set(
                    board.buildable_node_ids(a.color)
                )
                return (
                    trial.road_color == a.color,
                    trial.road_lengths[a.color],
                    max(
                        (sum(board.map.node_production[n].values()) for n in sites),
                        default=0,
                    ),
                )

            moves.append(max(options, key=merit))
        elif kind == T.BUY_DEVELOPMENT_CARD:
            moves.append(options[0])
        else:
            moves.append(
                max(
                    options,
                    key=lambda a: sum(board.map.node_production[a.value].values()),
                )
            )
    return moves
