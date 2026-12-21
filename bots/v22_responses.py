"""Alternate public strategies for V22 search and matched adversarial games."""

from catanatron.game import is_valid_action
from catanatron.models.enums import RESOURCES, Action
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points,
    get_player_freqdeck,
    get_visible_victory_points,
)

from evaluations.eval_trade_styles import styled_decision

from .v22_tactics import alternative_builds, finish, first_fork, visible_gain

STYLES = ("road", "development", "merchant", "concealed")


def monopoly_bid(state, actions, hero):
    """Sell a concentrated surplus once, then try to recover it with Monopoly."""
    playable = {a.value: a for a in actions if a.action_type == T.PLAY_MONOPOLY}
    if not playable or not any(a.action_type == T.END_TURN for a in actions):
        return None
    for row in reversed(state.action_records):
        a = row.action
        if a.action_type == T.END_TURN:
            break
        if a.color != hero:
            continue
        if a.action_type == T.CONFIRM_TRADE and max(a.value[:5]) >= 3:
            return playable.get(RESOURCES[a.value[:5].index(max(a.value[:5]))])
        if a.action_type == T.OFFER_TRADE:
            return None
    hand = get_player_freqdeck(state, hero)
    i = max(range(5), key=hand.__getitem__)
    if hand[i] < 3 or RESOURCES[i] not in playable:
        return None
    wants = [
        j for j in range(5) if j != i and 19 - state.resource_freqdeck[j] > hand[j]
    ]
    if not wants:
        return None
    j = min(wants, key=lambda k: (hand[k], k))
    terms = [0] * 10
    terms[i], terms[5 + j] = min(4, hand[i]), 1
    move = Action(hero, T.OFFER_TRADE, tuple(terms))
    return move if is_valid_action(actions, state, move) else None


def respond(style, player, game, actions):
    """Constrain a specialist to legal, seat-visible moves; tactical wins come first."""
    s = game.state
    if s.is_initial_build_phase or style not in STYLES:
        return player.decide(game, actions)
    if s.is_resolving_trade:
        return styled_decision(
            "premium" if style == "merchant" else "cautious", player, game, actions
        )
    hero = player.color
    if win := finish(game, actions):
        return win
    base = player.decide(game, actions)
    if style == "merchant":
        return monopoly_bid(s, actions, hero) or base
    if not any(a.action_type == T.END_TURN for a in actions) or not first_fork(s, hero):
        return base
    if get_actual_victory_points(s, hero) >= 9:
        return base
    draw = next((a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD), None)
    if style == "development" and draw and base.action_type != T.BUILD_CITY:
        return draw
    if style == "road" and base.action_type in (
        T.END_TURN,
        T.BUY_DEVELOPMENT_CARD,
        T.OFFER_TRADE,
    ):
        return next(
            (
                a
                for a in alternative_builds(game, actions, base)
                if a.action_type == T.BUILD_ROAD
            ),
            base,
        )
    if (
        style == "concealed"
        and draw
        and visible_gain(game, base)
        and (
            get_visible_victory_points(s, hero) >= 6
            and not any(
                get_visible_victory_points(s, c) >= 8 for c in s.colors if c != hero
            )
        )
    ):
        return draw
    return base


def predicted_styles(journal, game):
    """Mix the observed plan with alternative reactions in different sampled worlds."""
    profiles = {}
    for c, e in journal.seats.items():
        if c == game.state.current_color():
            continue
        style = e.history.style
        if e.ports >= 1.5 or e.history.trade_turns >= 3:
            style = "merchant"
        elif e.age >= 3 and get_visible_victory_points(game.state, c) >= 6:
            style = "concealed"
        profiles[c] = style
    return profiles
