"""V20.2. Check deterministic closing sequences before spending time on rollouts."""
from time import monotonic

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points

from .v20 import Expert, Fast, candidates, search, select


# A knight can take Largest Army before a steal. Never follow it into the
# random steal. Monopoly's total is fixed by the public bank and our hand.
ORDER = (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.PLAY_KNIGHT_CARD, T.PLAY_MONOPOLY,
         T.PLAY_YEAR_OF_PLENTY, T.PLAY_ROAD_BUILDING, T.MARITIME_TRADE, T.BUILD_ROAD)


def winning_line(game, deadline=float("inf"), *, nodes=128, depth=5):
    """Return a legal same-turn winning sequence or () if none was proved.

    Only our points are consulted. Opponent hands, future dice, steals and
    development draws cannot influence the order of explored actions.
    """
    state = game.state
    hero = state.current_color()
    if (state.is_initial_build_phase or state.is_resolving_trade
            or hero != state.colors[state.current_turn_index]
            or get_actual_victory_points(state, hero) < game.vps_to_win - 2):
        return ()

    def visit(position, remaining):
        nonlocal nodes
        if remaining <= 0:
            return ()
        moves = position.playable_actions
        # Before rolling, only an immediate award can finish the game.
        legal = (T.PLAY_KNIGHT_CARD, T.PLAY_ROAD_BUILDING) if any(
            a.action_type == T.ROLL for a in moves) else ORDER
        for kind in legal:
            for action in moves:
                if action.action_type != kind:
                    continue
                if nodes <= 0 or monotonic() >= deadline:
                    return ()
                nodes -= 1
                branch = position.copy()
                branch.execute(action)
                if get_actual_victory_points(branch.state, hero) >= game.vps_to_win:
                    return (action,)
                if kind == T.PLAY_KNIGHT_CARD:
                    continue
                tail = visit(branch, remaining - 1)
                if tail:
                    return (action,) + tail
        return ()

    return visit(game, depth)


class SearchMixin:
    """Compose with a Fast policy. No mutable plan is required across reloads."""
    LABEL = "Expert 20.2"
    budget = Expert.budget
    worlds = Expert.worlds
    rounds = Expert.rounds

    def choose_search(self, game, choices, samples):
        return select(samples)

    def decide(self, game, playable_actions):
        self.last_search = None
        deadline = monotonic() + self.budget
        line = winning_line(game, deadline)
        if line:
            return line[0]
        base = super().decide(game, playable_actions)
        choices = candidates(game, base)
        if not choices:
            return base
        samples = search(game, choices, self.worlds, self.rounds, deadline)
        best = self.choose_search(game, choices, samples)
        self.last_search = (len(samples[0]), best)
        return choices[best][0]


class Expert22(SearchMixin, Fast):
    pass
