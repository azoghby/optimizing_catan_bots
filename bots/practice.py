"""Live practice modes. Keep historical league policies reproducible."""
from time import monotonic

from catanatron.models.enums import RESOURCES, ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_largest_army, get_played_dev_cards, get_player_freqdeck,
)

from .last_point import PracticeFast
from .endgame import EndgamePolicy
from .intelligence import production_rates
from .land_strategy import CITY, SETTLEMENT, LandPlan
from .trade_policy import TradeTable
from .turn_search import road_finish
from .v20 import candidates, followup, search, select
from .v20_5 import PlanningBoard


def repeated_counter(state, move):
    """Replay the current bargaining sequence, including after a browser reload."""
    proposer = state.colors[state.current_turn_index]
    original = tuple(state.current_trade[:10])
    same_price = False
    for record in reversed(state.action_records):
        a = record.action
        if a.action_type == T.OFFER_TRADE:
            if same_price and a.color == proposer and tuple(a.value[:10]) == original:
                return True
            same_price = False
        elif a.action_type == T.COUNTER_TRADE and a.color == move.color:
            same_price = tuple(a.value) == tuple(move.value)
        elif a.action_type not in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.COUNTER_TRADE, T.CANCEL_TRADE):
            # A completed deal, build, roll or turn change invalidates old prices.
            break
    return False


def road_card_award(game, actions):
    """Catch a midgame Longest Road before passing or spending a Knight."""
    state = game.state
    hero = state.current_color()
    board = state.board
    if (board.road_color == hero or state.is_initial_build_phase
            or not 5 <= get_actual_victory_points(state, hero) <= game.vps_to_win - 4):
        return
    free = state.free_roads_available
    if not free and not any(a.action_type == T.END_TURN for a in actions):
        return
    if any(a.action_type == T.PLAY_ROAD_BUILDING for a in actions):
        # Keep the existing choice when a Knight could take Largest Army.
        owner, count = get_largest_army(state)
        if (owner != hero and get_played_dev_cards(state, hero, "KNIGHT") >= max(2, count or 0)
                and any(a.action_type == T.PLAY_KNIGHT_CARD for a in actions)):
            return
        free = 2
    elif not free:
        # Reconstruct a live line after the two free placements. OpenHex may
        # create a fresh player for the port exchange and the paid road.
        for record in reversed(state.action_records):
            move = record.action
            if move.color != hero:
                return
            if move.action_type == T.PLAY_ROAD_BUILDING:
                break
            if move.action_type not in (T.BUILD_ROAD, T.MARITIME_TRADE):
                return
        else:
            return
    hand = get_player_freqdeck(state, hero)
    if sum(hand) > 5:
        return  # Leave larger multi-build hands to the regular planner.
    table = TradeTable((), hero, bank=tuple(state.resource_freqdeck),
                       free_roads=state.free_roads_available)
    production = dict(zip(RESOURCES, production_rates(board, state.colors)[hero]))
    land = LandPlan(hero, hand, PlanningBoard.snapshot(board), table, production)
    return road_finish(land, actions, max_length=free + 1, budget=250)


class Normal(PracticeFast):
    LABEL = "Normal"
    plan_blocks = True
    plan_road_card = True

    def decide(self, game, playable_actions):
        if self.plan_road_card:
            award = road_card_award(game, playable_actions)
            if award:
                return award
        move = super().decide(game, playable_actions)
        if move.action_type == T.COUNTER_TRADE and repeated_counter(game.state, move):
            return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move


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
