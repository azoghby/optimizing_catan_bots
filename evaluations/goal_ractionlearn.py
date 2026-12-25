"""Research-only action contrast. No policy is registered for ranked or offline use."""

from math import exp, log

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.midgame_policy import options
from bots.v22_value import probabilities, ready
from bots.v23 import exchange
from .goal_rproof import Candidate as Rproof
from .goal_rfinish import witness

PROJECTS = (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUY_DEVELOPMENT_CARD, T.BUILD_ROAD)
FEATURES = ("score_gap", "max_points", "hand", "down_cards", "price_margin", "price_size",
            "stock_depth", "buyers", "city_change", "settlement_change", "draw_change",
            "road", "development", "road_gap", "port_quality")


def contrast(game, actions, move):
    """The first active offer this turn against one immediately available purchase."""
    s, hero = game.state, move.color
    if (move.action_type != T.OFFER_TRADE or game.vps_to_win != 10 or len(s.colors) != 4
            or s.is_initial_build_phase or s.is_resolving_trade or s.current_color() != hero
            or s.colors[s.current_turn_index] != hero or not sf.player_has_rolled(s, hero)
            or not any(a.action_type in PROJECTS for a in actions)):
        return
    for record in reversed(s.action_records):
        if record.action.action_type == T.END_TURN:
            break
        if record.action.action_type == T.OFFER_TRADE and record.action.color == hero:
            return
    points = sf.get_actual_victory_points(s, hero)
    rival = max(sf.get_visible_victory_points(s, c) for c in s.colors if c != hero)
    if not 4 <= points <= 8 or max(points, rival) < 5:
        return
    choices = {a.action_type:a for a, _ in options(game, move) if a in actions}
    other = next((choices[k] for k in PROJECTS if k in choices), None)
    if other is None:
        return
    give, take = move.value[:5], move.value[5:10]
    hand = tuple(sf.get_player_freqdeck(s, hero))
    after = exchange(hand, give, take)
    if points >= 6 and witness(s, hero, after, 10-points):
        return  # Preserve prices that could immediately fund a winning line.
    prices = rates(s.board, hero)
    bank = s.resource_freqdeck
    supply = min((19-b-h)/n for b,h,n in zip(bank,hand,take) if n)
    possible = sum(sf.player_num_resource_cards(s, c) >= sum(take) for c in s.colors if c != hero)
    delta = [ready(after, cost, prices, bank)-ready(hand, cost, prices, bank)
             for cost in (CITY, SETTLEMENT, DEVELOPMENT)]
    gap = max(5, s.board.road_length + 1) - s.board.road_lengths.get(hero, 0)
    x = (points-rival, max(points, rival), sum(hand), sf.get_dev_cards_in_hand(s, hero),
         sum(take)-sum(give), sum(take), min(5., supply), possible, *delta,
         int(other.action_type == T.BUILD_ROAD), int(other.action_type == T.BUY_DEVELOPMENT_CARD),
         min(6, gap), sum(4-r for r in prices))
    base = probabilities(game, hero)[hero]
    return other, log(base / (1-base)), x


def predict(logit, inputs, model):
    """Estimated P(win | offer) and P(win | spend) under the rollout policy."""
    weights = model["weights"]
    common = weights[0] + weights[1] * logit
    treatment = weights[2] + sum(a*b for a,b in zip(weights[3:], inputs, strict=True))
    return tuple(1 / (1 + exp(-max(-30., min(30., common + arm*treatment)))) for arm in (-.5, .5))


class Candidate(Rproof):
    LABEL = "Rproof action contrast"
    model = None
    minimum = .02

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if self.model is None:
            return move
        pair = contrast(game, playable_actions, move)
        if pair:
            other, base, x = pair
            offer, spend = predict(base, x, self.model)
            if spend - offer >= self.minimum:
                return other
        return move


def trained_candidate(model):
    """Opt-in only. Freeze the supplied parameter snapshot before inference."""
    from math import isfinite

    if model.get("schema") != "r-action-v1" or tuple(model.get("features", ())) != FEATURES:
        raise ValueError("Incompatible action model schema")
    values = tuple(model["weights"])
    if len(values) != len(FEATURES) + 3 or not all(isfinite(x) for x in values):
        raise ValueError("Incompatible action coefficients")
    if model.get("minimum") != Candidate.minimum:
        raise ValueError("Unexpected switching threshold")

    class Fitted(Candidate):
        model = {"weights": values}

    return Fitted
