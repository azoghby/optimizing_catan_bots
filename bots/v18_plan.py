"""Experimental two-turn city reserve for otherwise discretionary draws."""
import numpy as np

from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import (
    get_actual_victory_points, get_dev_cards_in_hand, get_played_dev_cards,
    get_player_freqdeck, get_visible_victory_points,
)

from .land_strategy import CITY, DEVELOPMENT
from .v18 import BotPlayer as Challenger


# Identical futures for spending and waiting. Independent of the game's RNG.
ROLLS = np.random.default_rng(1819).integers(1, 7, (512, 8, 2)).sum(axis=2)


def production(board, color):
    """Each dice total pays all matching buildings together."""
    payouts = np.zeros((13, 5), dtype=int)
    blocked = board.map.land_tiles[board.robber_coordinate]
    for node, (owner, kind) in board.buildings.items():
        if owner != color:
            continue
        for tile in board.map.adjacent_tiles[node]:
            if tile.resource and tile is not blocked:
                payouts[tile.number, RESOURCES.index(tile.resource)] += 2 if kind == "CITY" else 1
    return payouts


def city_windows(hand, income, rolls, rates, limit):
    """First chance to pay at the next two main phases without a discard.

    Approximate a fixed board with sufficient bank stock. A forced discard
    breaks the plan. Count a successful first round only once.
    """
    cards = hand + income
    broken = (rolls == 7) & (cards.sum(axis=2) > limit)
    surplus = cards[:, [3, 7]] - CITY
    exports = (np.maximum(surplus, 0) // rates).sum(axis=2)
    imports = np.maximum(-surplus, 0).sum(axis=2)
    funded = (exports >= imports) & ~np.logical_or.accumulate(broken, axis=1)[:, [3, 7]]
    return funded[:, 0].mean(), (funded[:, 1] & ~funded[:, 0]).mean()


def reserve_city(game, actions, chosen):
    if chosen.action_type != T.BUY_DEVELOPMENT_CARD or game.vps_to_win != 10:
        return chosen
    state, color = game.state, chosen.color
    if len(state.colors) != 4 or get_actual_victory_points(state, color) >= 7:
        return chosen
    if any(get_visible_victory_points(state, c) >= 8 for c in state.colors if c != color):
        return chosen
    # Avoid abandoning point builds, immediate army threats and active card plays.
    end = next((a for a in actions if a.action_type == T.END_TURN), None)
    if not end or any(a.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT)
                      or a.action_type.name.startswith("PLAY_") for a in actions):
        return chosen
    if get_played_dev_cards(state, color, "KNIGHT") + get_dev_cards_in_hand(state, color, "KNIGHT") >= 2:
        return chosen
    board = state.board
    own = [kind for owner, kind in board.buildings.values() if owner == color]
    if "SETTLEMENT" not in own or own.count("CITY") >= 4:
        return chosen
    hand = np.array(get_player_freqdeck(state, color))
    if hand.sum() > state.discard_limit or not 1 <= np.maximum(CITY - hand, 0).sum() <= 2:
        return chosen
    ports = board.get_player_port_resources(color)
    rates = np.array([2 if r in ports else 3 if None in ports else 4 for r in RESOURCES])
    if (np.maximum(hand - CITY, 0) // rates).sum() >= np.maximum(CITY - hand, 0).sum():
        return chosen  # Already fundable via the bank.
    income = production(board, color)[ROLLS].cumsum(axis=1)
    keep = city_windows(hand, income, ROLLS, rates, state.discard_limit)
    spend = city_windows(hand - DEVELOPMENT, income, ROLLS, rates, state.discard_limit)
    # Give the second opportunity less value. Require a clear gain to pass
    # up a card whose identity and tactical value are still unknown.
    gain = keep[0] - spend[0] + .5 * (keep[1] - spend[1])
    return end if keep[0] >= .18 and gain >= .32 else chosen


class BotPlayer(Challenger):
    LABEL = "v18 two-turn city reserve"

    def decide(self, game, playable_actions):
        chosen = super().decide(game, playable_actions)
        return reserve_city(game, playable_actions, chosen)
