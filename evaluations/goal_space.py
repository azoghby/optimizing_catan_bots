"""Keep an uncontested expansion when Expert's return pick consumes its last one."""

from catanatron.models.enums import RESOURCES, ActionType as T

from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.practice import Expert
from bots.trade_policy import PublicSeat, TradeTable


def reachable(board, color):
    return {n for edge in board.buildable_edges(color)
            for n in edge if n in board.board_buildable_ids}


def open_sites(state, hero):
    """One road from a rival is a race, even if nobody owns the site yet."""
    board = state.board
    races = set().union(*(reachable(board, c) for c in state.colors if c != hero))
    return {n for n in board.board_buildable_ids - races
            if any(t.resource for t in board.map.adjacent_tiles[n])}


def preserve_site(state, actions, base):
    hero, board = base.color, state.board
    homes = [n for n, (c, _) in board.buildings.items() if c == hero]
    settlement = base.action_type == T.BUILD_SETTLEMENT
    if len(homes) != (1 if settlement else 2):
        return base  # Both first placements are unchanged.
    safe = open_sites(state, hero)
    existing = safe & reachable(board, hero)
    if not safe or (not settlement and existing):
        return base

    rates = dict(zip(RESOURCES, production_rates(board, state.colors)[hero]))
    seats = tuple(PublicSeat(c, 0, 0) for c in state.colors)
    land = LandPlan(hero, (0,) * 5, board, TradeTable(seats, hero, initial=True), rates)
    if settlement:
        draft = land.draft

        def escape(move):
            direct, beyond = draft.expansion_routes(move.value)
            return safe & (direct | beyond)

        if existing:
            # Avoid covering the only good destination of the first road,
            # but allow Expert to spend one of several viable corridors.
            if existing - draft.excludes[base.value]:
                return base
            alternatives = [a for a in actions if existing - draft.excludes[a.value]]
        elif not escape(base):
            alternatives = [a for a in actions if escape(a)]
        else:
            return base
        if alternatives:
            best = max(alternatives, key=land.score)
            # A clear economic advantage can justify a longer expansion.
            if land.score(base) - land.score(best) <= .03:
                return best
        return base

    def targets(a):
        trial = board.copy()
        trial.build_road(hero, a.value)
        return safe & reachable(trial, hero)

    if targets(base):
        return base
    return max((a for a in actions if targets(a)), key=land.score, default=base)


class Candidate(Expert):
    LABEL = "Expert expansion space"

    def decide(self, game, playable_actions):
        base = super().decide(game, playable_actions)
        s = game.state
        if (s.is_initial_build_phase and len(s.colors) == 4 and game.vps_to_win == 10
                and base.action_type in (T.BUILD_SETTLEMENT, T.BUILD_ROAD)):
            return preserve_site(s, playable_actions, base)
        return base
