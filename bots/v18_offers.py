"""Offline challenger. Price public one-for-one offers that fund a point now."""
from functools import lru_cache

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, get_visible_victory_points, player_key,
)

from .card_memory import COST
from .v18 import BotPlayer as Midgame, MODEL

TRADE_MODEL = MODEL.parent / "trades/personal.cbm"


@lru_cache(maxsize=1)
def predictor():
    from catboost import CatBoostClassifier
    return CatBoostClassifier().load_model(str(TRADE_MODEL))


def funding_terms(hand, targets):
    """Keep the development purchase available. Buy a city or settlement if accepted."""
    reserve = COST[T.BUY_DEVELOPMENT_CARD]
    for target in targets:
        cost = COST[target]
        missing = [max(0, c-n) for n, c in zip(hand, cost)]
        if sum(missing) != 1:
            continue
        for give, n in enumerate(hand):
            if n > max(cost[give], reserve[give]):
                yield tuple(int(i == give) for i in range(5)) + tuple(missing)


def offer_before_purchase(game, baseline):
    if baseline.action_type != T.BUY_DEVELOPMENT_CARD or game.vps_to_win != 10:
        return baseline
    state, seat = game.state, baseline.color
    others = [c for c in state.colors if c != seat]
    if (len(others) != 3 or not 3 <= get_actual_victory_points(state, seat) <= 7
            or any(get_visible_victory_points(state, c) >= 8 for c in others)):
        return baseline
    for record in reversed(state.action_records):
        if record.action.action_type == T.END_TURN:
            break
        if record.action.action_type == T.OFFER_TRADE:
            return baseline
    key = player_key(state, seat)
    targets = []
    if (state.player_state[f"{key}_CITIES_AVAILABLE"] and
            (seat, "SETTLEMENT") in state.board.buildings.values()):
        targets.append(T.BUILD_CITY)
    if state.player_state[f"{key}_SETTLEMENTS_AVAILABLE"] and state.board.buildable_node_ids(seat):
        targets.append(T.BUILD_SETTLEMENT)
    terms = list(dict.fromkeys(funding_terms(get_player_freqdeck(state, seat), targets)))
    if not terms:
        return baseline

    from evaluations.v18_trades import offer_features
    moves = [(a.color.name, a.action_type.name, list(a.value) if a.action_type == T.OFFER_TRADE else None)
             for a in (r.action for r in state.action_records)]
    inputs = [x for deal in terms for x in offer_features(
        moves, seat.name, list(deal), [c.name for c in others])]
    # Rank by the most receptive individual. Responses aren't independent.
    accept = predictor().predict_proba(inputs, thread_count=1)[:, 2].reshape(len(terms), -1)
    scores = accept.max(axis=1)
    best = int(scores.argmax())
    offer = Action(seat, T.OFFER_TRADE, terms[best])
    if scores[best] >= .15 and is_valid_action(game.playable_actions, state, offer):
        return offer
    return baseline


class BotPlayer(Midgame):
    LABEL = "v18 public trade history"

    def decide(self, game, playable_actions):
        return offer_before_purchase(game, super().decide(game, playable_actions))
