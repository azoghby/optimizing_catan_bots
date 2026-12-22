"""Live practice modes. Keep historical league policies reproducible."""
from time import monotonic

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck

from .last_point import PracticeFast
from .endgame import EndgamePolicy
from .land_strategy import CITY, SETTLEMENT
from .v20 import candidates, followup, search, select


class Normal(PracticeFast):
    LABEL = "Normal"


def trade_window(game, color):
    """Check for a missing card that the routine simulation would skip."""
    if not any(a.action_type == T.END_TURN for a in game.playable_actions):
        return False
    hand = get_player_freqdeck(game.state, color)
    for cost in (CITY, SETTLEMENT):
        if sum(hand) < sum(cost) or sum(max(0, n-h) for h, n in zip(hand, cost)) != 1:
            continue
        board = game.state.board
        if cost == CITY and (color, "SETTLEMENT") in board.buildings.values():
            return True
        if cost == SETTLEMENT and board.buildable_node_ids(color):
            return True
    return False


def tactical_rollout(game, tree, path, rng):
    """Use the current non-recursive policy when the cheap rollout misses tactics."""
    state = game.state
    # The branch owns these players. Reuse their public memory between
    # simulated actions without touching the live seats or recursing.
    if not isinstance(state.current_player(), Normal):
        state.players = [Normal(c) for c in state.colors]
    color = state.current_color()
    points = get_actual_victory_points(state, color)
    if (state.is_resolving_trade or game.playable_actions[0].action_type == T.MOVE_ROBBER
            or points >= 8 or (points >= 6 and trade_window(game, color))):
        return state.current_player().decide(game, game.playable_actions)
    return followup(game, tree, path)


class Expert(Normal):
    LABEL = "Expert"
    budget = 1.25
    worlds = 10
    rounds = 2

    def search_settings(self, game, choices):
        return self.budget, self.rounds, tactical_rollout

    def compare(self, game, choices, started):
        budget, rounds, rollout = self.search_settings(game, choices)
        return search(game, choices, self.worlds, rounds, started + budget,
                      rollout=rollout)

    def decide(self, game, playable_actions):
        self.last_search = None
        started = monotonic()
        base = super().decide(game, playable_actions)
        if monotonic() >= started + self.budget:
            return base
        # Synthetic offers bypass Normal's price and acceptance checks.
        choices = [pair for pair in candidates(game, base)
                   if pair[0] == base or pair[0].action_type != T.OFFER_TRADE]
        if len(choices) < 2:
            return base
        samples = self.compare(game, choices, started)
        best = select(samples)
        self.last_search = (len(samples[0]), best)
        return choices[best][0]


class TrialNormal(EndgamePolicy, Normal):
    LABEL = "Trial Normal"


class TrialExpert(EndgamePolicy, Expert):
    LABEL = "Trial Expert"
