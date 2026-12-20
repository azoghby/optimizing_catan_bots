"""Experimental planning on top of the frozen v18 policy."""
import numpy as np
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck

from .land_strategy import CITY, SETTLEMENT, ROAD_SETTLEMENT, DEVELOPMENT
from .v18 import BotPlayer as Parent
from .v18_plan import ROLLS, production
from .v18_phases import funded


def outlook(board, color, hand, limit, first=4, closing=False):
    """Expected funding over two visits. Discount delays and interrupt on discard."""
    ports = board.get_player_port_resources(color)
    rates = np.array([2 if r in ports else 3 if None in ports else 4 for r in RESOURCES])
    own = [k for owner, k in board.buildings.values() if owner == color]
    targets = []
    if "SETTLEMENT" in own and own.count("CITY") < 4:
        targets.append(CITY)
    if own.count("SETTLEMENT") < 5:
        if board.buildable_node_ids(color):
            targets.append(SETTLEMENT)
        elif (sum(c == color for c in board.roads.values()) < 30
              and any(n in board.board_buildable_ids for edge in board.buildable_edges(color) for n in edge)):
            targets.append(ROAD_SETTLEMENT)
    rolls = ROLLS[:192, :first+4]
    payouts = production(board, color)
    cards = hand + payouts[rolls].cumsum(axis=1)
    broken = np.logical_or.accumulate((rolls == 7) & (cards.sum(axis=2) > limit), axis=1)
    windows = [first-1, first+3]
    held = cards[:, windows]
    ready = np.zeros(held.shape[:2], dtype=bool)
    for cost in targets:
        ready |= funded(held, rates, cost)
    value = ready.astype(float)
    if not closing:
        value = np.maximum(value, .32 * funded(held, rates, DEVELOPMENT))
    value[broken[:, windows]] = 0
    score = np.maximum(value[:, 0], (.35 if closing else .55)*value[:, 1]).mean()
    return float(score)


def placement(game, actions, base, points):
    """Compare same-cost sites early, then city versus settlement at eight."""
    state, color = game.state, base.color
    if state.is_initial_build_phase or points >= 9:
        return base
    costs = {T.BUILD_CITY: CITY, T.BUILD_SETTLEMENT: SETTLEMENT}
    candidates = [a for a in actions if a.action_type in costs and
                  (points == 8 or a.action_type == base.action_type)]
    if len(candidates) < 2:
        return base
    hand = np.array(get_player_freqdeck(state, color))
    # Keep multi-build lines, road cuts and immediate victories intact.
    if sum(hand) - sum(costs[base.action_type]) >= 4:
        return base
    board = state.board
    if any(a.action_type == T.BUILD_SETTLEMENT and any(
            a.value in edge and c != color for edge, c in board.roads.items()) for a in candidates):
        return base

    def score(a):
        trial = board.copy()
        build = trial.build_city if a.action_type == T.BUILD_CITY else trial.build_settlement
        build(color, a.value)
        left = hand - costs[a.action_type]
        value = outlook(trial, color, left, state.discard_limit, closing=points == 8)
        if points < 8:
            value += .45 * sum(board.map.node_production[a.value].values())
        return value

    scores = {a: score(a) for a in candidates}
    best = max(scores, key=scores.get)
    return best if scores[best] > scores[base] + (.035 if points == 8 else .065) else base


def protect_trade(game, actions, base, points):
    """Reject accepted terms that materially reduce our next build chances."""
    state, color = game.state, base.color
    reject = next((a for a in actions if a.action_type == T.REJECT_TRADE), None)
    if reject is None:
        return base
    turns = (state.colors.index(color) - state.current_turn_index) % 4
    if not turns:
        return base
    hand = np.array(get_player_freqdeck(state, color))
    after = hand + np.array(base.value[:5]) - np.array(base.value[5:10])
    def value(h):
        return outlook(state.board, color, h, state.discard_limit, turns, points >= 9)
    return reject if value(hand) > value(after) + .09 else base


class BotPlayer(Parent):
    LABEL = "v19 forecast"
    sites = trades = True

    def decide(self, game, playable_actions):
        base = super().decide(game, playable_actions)
        if game.vps_to_win != 10 or len(game.state.colors) != 4:
            return base
        points = get_actual_victory_points(game.state, self.color)
        if self.trades and base.action_type == T.ACCEPT_TRADE:
            return protect_trade(game, playable_actions, base, points)
        if self.sites and base.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
            return placement(game, playable_actions, base, points)
        return base


class Sites(BotPlayer):
    trades = False


class Trades(BotPlayer):
    sites = False


def adjust_offer(game, base, points, predict=None, eligible_only=False, preserve=False, preferences=None):
    """Preserve the requested bundle and compare payment alternatives."""
    from catanatron.game import is_valid_action
    from catanatron.state_functions import get_visible_victory_points
    from evaluations.v18_trades import offer_features
    from .v18_offers import predictor

    state, color = game.state, base.color
    give, ask = tuple(base.value[:5]), tuple(base.value[5:10])
    others = [c for c in state.colors if c != color]
    if points >= 8 or sum(give) != 1 or any(get_visible_victory_points(state, c) >= 8 for c in others):
        return base
    hand = np.array(get_player_freqdeck(state, color))
    seen = set()
    for record in reversed(state.action_records):
        a = record.action
        if a.action_type == T.END_TURN:
            break
        if a.action_type == T.OFFER_TRADE:
            seen.add(tuple(a.value))
        elif preserve and a.action_type == T.CONFIRM_TRADE:
            seen.add(tuple(a.value[:10]))
    deals = [give + ask]
    for i in range(5):
        if hand[i] and not give[i] and not ask[i]:
            terms = tuple(int(i == j) for j in range(5)) + ask
            if terms not in seen:
                deals.append(terms)
    if len(deals) == 1:
        return base
    board = state.board
    own = [kind for c, kind in board.buildings.values() if c == color]
    costs = [DEVELOPMENT]
    if "SETTLEMENT" in own and own.count("CITY") < 4:
        costs.append(CITY)
    if own.count("SETTLEMENT") < 5 and board.buildable_node_ids(color):
        costs.append(SETTLEMENT)
    hands = [hand + ask - np.array(t[:5]) for t in deals]
    # Keep every directly affordable build from the original terms.
    required = [cost for cost in costs if np.all(hands[0] >= cost)]
    if preserve:
        # Protect bank/port conversions and the road needed to reach an open
        # site. The received cards must still buy what the original deal bought.
        ports = board.get_player_port_resources(color)
        ratios = np.array([2 if r in ports else 3 if None in ports else 4 for r in RESOURCES])
        if (own.count("SETTLEMENT") < 5 and not board.buildable_node_ids(color)
                and any(n in board.board_buildable_ids for e in board.buildable_edges(color) for n in e)):
            costs.append(ROAD_SETTLEMENT)
        def payable(h, cost):
            delta = h - cost
            missing = np.maximum(0, -delta)
            return np.all(missing <= state.resource_freqdeck) and funded(h, ratios, cost)
        protected = [c for c in costs if payable(hands[0], c)]
    moves = [(a.color.name, a.action_type.name, list(a.value) if a.action_type == T.OFFER_TRADE else None)
             for a in (r.action for r in state.action_records)]
    inputs = [x for deal in deals for x in offer_features(moves, color.name, deal, [c.name for c in others])]
    if eligible_only:
        from catanatron.state_functions import player_num_resource_cards
        eligible = [i for i, c in enumerate(others) if player_num_resource_cards(state, c) >= sum(ask)]
        if not eligible:
            return base
    else:
        eligible = range(len(others))
    estimates = predict(inputs) if predict else predictor().predict_proba(inputs, thread_count=1)
    by_seat = estimates[:, 2].reshape(-1, 3)
    if preferences:
        # Rank alternative payments for the same request. Preserve the
        # existing build, conversion, legality and final confirmation checks.
        factors = [[preferences[c].factor(t[:5], t[5:10]) for c in others] for t in deals]
        by_seat = np.minimum(1., by_seat * factors)
    acceptance = by_seat[:, eligible].max(axis=1)

    def value(h):
        immediate = max((.35 if cost == DEVELOPMENT else 1. for cost in costs
                         if np.all(h >= cost)), default=0.)
        return .55 * immediate + .45 * outlook(board, color, h, state.discard_limit)

    wait = value(hand)
    # Discount speculative benefits by the most receptive player's probability.
    scores = [p * (value(h) - wait) if all(np.all(h >= cost) for cost in required) else -np.inf
              for p, h in zip(acceptance, hands)]
    if preserve:
        for i, h in enumerate(hands):
            if not all(payable(h, c) for c in protected):
                scores[i] = -np.inf
    best = int(np.argmax(scores))
    if scores[best] > max(0., scores[0]) + .025:
        action = base._replace(value=deals[best])
        if is_valid_action(game.playable_actions, state, action):
            return action
    return base


class Negotiator(Parent):
    LABEL = "v19 outgoing offers"
    predict = None
    preserve = False
    model_preferences = False

    def decide(self, game, playable_actions):
        action = super().decide(game, playable_actions)
        if action.action_type == T.OFFER_TRADE and game.vps_to_win == 10 and len(game.state.colors) == 4:
            memory = getattr(self, "_hand_memory", None)
            prefs = memory.preferences if self.model_preferences and memory and memory.matches(game) else None
            return adjust_offer(game, action, get_actual_victory_points(game.state, self.color),
                                self.predict, self.remember_terms, self.preserve, prefs)
        return action


class Combined(Negotiator, BotPlayer):
    LABEL = "v19 combined"
