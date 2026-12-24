"""Isolated Sites experiment. Protect an award or avoid financing its capture."""

from collections import Counter

import numpy as np
from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, SETTLEMENT
from bots.player import unseen_development
from bots.production_forecast import RoundForecast
from bots.v20_5 import PlanningBoard
from bots.v23 import cached_distance, exchange, shortage
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import deals, posterior, wins_now
from .goal_v2win import extensions, secure


def has_army(state, color):
    return state.player_state[sf.player_key(state, color) + "_HAS_ARMY"]


def road_hunter(state, hero):
    """Only the public Army holder can be the immediate double-award buyer."""
    for rival in state.colors:
        if (rival != hero and state.board.road_color != rival and has_army(state, rival)
                and sf.get_visible_victory_points(state, rival) >= 6):
            return rival


def threat_mix(state, hero, rival):
    """Prioritize captures ending the game and temper those still a point short."""
    own = sf.get_visible_victory_points(state, rival)
    if own >= 10:
        return (0., 0., 0.)
    held = sf.get_dev_cards_in_hand(state, rival)
    pool = unseen_development(state, hero)
    buckets = [0., 0., 0.]
    # Evaluate the next turn, when every card currently down can be used.
    # Use the neutral deck prior here. A special Knight likelihood would also
    # change the odds of holding the mutually exclusive road-funding powers.
    for vp, _, road, year, mass in deals(pool, held, held, 10 - own, 1.):
        weight = (1., .45, .15)[max(0, 8 - own - vp)]
        buckets[1 if road else 2 if year else 0] += weight * mass
    return tuple(buckets)


def funding(forecast, hands, bank, distance, mix):
    """Expected road capture weight after projected ordinary production."""
    income = np.minimum(forecast.income, bank)
    stock = np.asarray(bank) - income
    cards = income[None, :, :] + np.asarray(hands)[:, None, :]

    def afford(n, extra):
        surplus = cards - (n, n, 0, 0, 0)
        imports = np.maximum(-surplus, 0)
        exports = np.maximum(surplus, 0) // forecast.rates
        return ((imports <= stock).all(axis=-1)
                & (imports.sum(axis=-1) <= exports.sum(axis=-1) + extra))

    regular = afford(distance, 0)
    weighted = mix[0] * regular
    if mix[1]:
        weighted += mix[1] * afford(max(0, distance - 2), 0)
    if mix[2]:
        enough = (stock.sum(axis=-1) >= 2)
        weighted += mix[2] * (regular | (enough & afford(distance, 2)))
    return weighted @ forecast.probabilities


def sale_exposure(game, hero, move, memory):
    """Compare identical sampled hands and rolls with and without the sale."""
    s = game.state
    closing = move.action_type == T.CONFIRM_TRADE
    rival = move.value[-1] if closing else s.colors[s.current_turn_index]
    if road_hunter(s, hero) != rival:
        return 0.
    give, get = move.value[:5], move.value[5:10]
    if not closing:
        give, get = get, give
    if not any(give[:2]):
        return 0.
    worlds = posterior(game, hero, memory).get(rival)
    if not worlds:
        return 0.
    counts = Counter(tuple(cards) for cards in worlds if all(a >= b for a, b in zip(cards, get)))
    if not counts:
        return 0.
    board = PlanningBoard.snapshot(s.board)
    distance = cached_distance(board, rival, 3)
    if not distance:
        return 0.
    turns = (s.colors.index(rival) - s.current_turn_index) % 4 or 4
    forecast = RoundForecast(board, rival, turns)
    values = funding(forecast, list(counts) + [exchange(h, get, give) for h in counts],
                     s.resource_freqdeck, distance, threat_mix(s, hero, rival))
    delta = values[len(counts):] - values[:len(counts)]
    return sum(n * max(0., difference) for difference, n in zip(delta, counts.values())) / sum(counts.values())


def price_limit(state, hero, move):
    """Retain leeway when our own high-scoring build depends on the return."""
    closing = move.action_type == T.CONFIRM_TRADE
    cards = tuple(sf.get_player_freqdeck(state, hero))
    give, get = move.value[:5], move.value[5:10]
    if not closing:
        give, get = get, give
    after = exchange(cards, give, get)
    board = PlanningBoard.snapshot(state.board)
    prices = rates(board, hero)
    pieces = list(board.buildings.values())
    houses = pieces.count((hero, "SETTLEMENT"))
    costs = []
    if houses and pieces.count((hero, "CITY")) < 4:
        costs.append(CITY)
    if houses < 5 and board.buildable_node_ids(hero):
        costs.append(SETTLEMENT)
    road = None if board.road_color == hero else cached_distance(board, hero, 2)
    if road:
        costs.append((road, road, 0, 0, 0))
    limit = .12 + .045 * max(0, sum(get) - sum(give))
    for cost in costs:
        if (shortage(cards, cost, prices, state.resource_freqdeck) and
                not shortage(after, cost, prices, state.resource_freqdeck)):
            return limit + (.30 if sf.get_actual_victory_points(state, hero) >= 8 else .12)
    return limit


def capture_in_two(board, rival):
    """Distance 3 is a lower bound when neither one nor two edges suffice."""
    if board.road_color == rival:
        return 0
    used = sum(c == rival for c in board.roads.values()) // 2
    depth = min(2, 15 - used)
    if used + depth < max(5, board.road_length + 1):
        return 3
    for trial, path in extensions(board, rival, depth):
        if trial.road_color == rival:
            return len(path)
    return 3


def defend(game, hero, actions, original):
    """Raise the capture requirement with a cheap move that changes geometry."""
    s, board = game.state, game.state.board
    ending = original.action_type == T.END_TURN
    if ending and board.road_color not in (None, hero):
        rival = board.road_color
        knights = sf.get_played_dev_cards(s, hero, "KNIGHT")
        if (knights >= 2 and sf.get_played_dev_cards(s, rival, "KNIGHT") == knights
                and sf.get_visible_victory_points(s, rival) >= 6 and sf.get_dev_cards_in_hand(s, rival)
                and (has_army(s, hero) or not any(has_army(s, c) for c in s.colors))):
            card = next((a for a in actions if a.action_type == T.PLAY_KNIGHT_CARD), None)
            if card:
                return card

    rival = road_hunter(s, hero)
    if not rival:
        return
    settling = original.action_type == T.BUILD_SETTLEMENT
    if not settling and board.road_color != hero:
        return
    moves = [a for a in actions if a.action_type == (T.BUILD_SETTLEMENT if settling else T.BUILD_ROAD)]
    if not moves or (s.is_road_building and sf.get_actual_victory_points(s, hero) >= 8):
        return
    if sf.get_visible_victory_points(s, rival) + sf.get_dev_cards_in_hand(s, rival) < 8:
        return
    geometry = PlanningBoard.snapshot(board)
    danger = capture_in_two(geometry, rival)
    if danger > 2:
        return
    if not ending and not s.is_road_building and secure(Sites(hero), game, actions):
        return

    def income(node):
        return sum(6 - abs(7 - t.number) for t in board.map.adjacent_tiles[node] if t.resource)

    best, score = None, (danger, 0)
    for move in sorted(moves, key=lambda a: (a != original, a.value)):
        trial = geometry.copy()
        if settling:
            if income(move.value) + 3 < income(original.value):
                continue
            trial.build_settlement(hero, move.value)
            tie = income(move.value)
        else:
            trial.build_road(hero, move.value)
            if trial.road_length <= geometry.road_length and move != original:
                continue
            tie = trial.road_length
        distance = capture_in_two(trial, rival)
        if move == original and distance > danger:
            return
        if distance > danger and (distance, tie) > score:
            score, best = (distance, tie), move
    return best


class Patrol(Sites):
    LABEL = "Sites award defense"

    def decide(self, game, playable_actions):
        choice = super().decide(game, playable_actions)
        s = game.state
        if (game.vps_to_win == 10 and len(s.colors) == 4 and not s.is_initial_build_phase
                and s.colors[s.current_turn_index] == self.color and choice.action_type in
                (T.END_TURN, T.BUILD_ROAD, T.BUILD_SETTLEMENT)):
            return defend(game, self.color, playable_actions, choice) or choice
        return choice


class Candidate(Patrol):
    LABEL = "Sites award defense and road pricing"

    def decide(self, game, playable_actions):
        choice = super().decide(game, playable_actions)
        s = game.state
        if (game.vps_to_win != 10 or len(s.colors) != 4 or choice.action_type not in
                (T.CONFIRM_TRADE, T.ACCEPT_TRADE, T.COUNTER_TRADE)):
            return choice
        exposure = sale_exposure(game, self.color, choice, getattr(self, "_hand_memory", None))
        if exposure < .12 or exposure < price_limit(s, self.color, choice):
            return choice
        if choice.action_type == T.CONFIRM_TRADE:
            if wins_now(game, choice) or secure(Sites(self.color), game, playable_actions) == choice:
                return choice
            fallback = T.CANCEL_TRADE
        else:
            fallback = T.REJECT_TRADE
        return next((a for a in playable_actions if a.action_type == fallback), choice)
