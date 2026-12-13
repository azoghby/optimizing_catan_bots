"""Experimental midgame evaluator. Live decisions use the acting seat's information."""
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import (
    get_actual_victory_points, get_longest_road_length, get_player_freqdeck,
    get_visible_victory_points,
)

from .card_memory import COST
from .player import BotPlayer

KINDS = (T.BUILD_SETTLEMENT, T.BUILD_CITY, T.BUY_DEVELOPMENT_CARD, T.BUILD_ROAD,
         T.OFFER_TRADE, T.MARITIME_TRADE, T.END_TURN)
FEATURES = tuple(k.name for k in KINDS) + (
    "baseline", "production_added", "road_site_production", "new_port_income",
    "settlement_readiness", "city_readiness", "dev_readiness", "over_seven",
    "road_site_ready", "dev_close_race", "point_close_race", "offer_close_race",
    "road_near_award", "ore_wheat_income_after_dev", "trade_cards_received",
)


def options(game, baseline_action):
    """Return the baseline and one representative per available strategic choice."""
    state = game.state
    legal = game.playable_actions
    if baseline_action.action_type not in KINDS or not any(a.action_type == T.END_TURN for a in legal):
        return []
    color = baseline_action.color
    pts = get_actual_victory_points(state, color)
    if game.vps_to_win != 10 or len(state.colors) != 4 or not 3 <= pts <= 8:
        return []
    build_types = {a.action_type for a in legal}.intersection(COST)
    if not build_types:
        return []
    board = state.board
    hand = tuple(get_player_freqdeck(state, color))
    rival = max(get_visible_victory_points(state, c) for c in state.colors if c != color)
    urgency = max(0, max(pts, rival) - 5) / 4
    rates = [0.] * 5
    for node, (owner, building) in board.buildings.items():
        if owner == color:
            for r, prob in board.map.node_production[node].items():
                rates[RESOURCES.index(r)] += prob * (1 + (building == "CITY"))
    ports = board.get_player_port_resources(color)
    sites = set(board.buildable_node_ids(color))
    road_length = get_longest_road_length(state, color)

    def readiness(cards, cost):
        missing = [max(0, need - h) for h, need in zip(cards, cost)]
        delay = sum(n / (.12 + rate) for n, rate in zip(missing, rates))
        return 1 / (1 + delay / 4)

    def value(cards):
        return max(readiness(cards, COST[t]) for t in (T.BUILD_CITY, T.BUY_DEVELOPMENT_CARD, T.BUILD_SETTLEMENT))

    candidates = list(legal)
    if baseline_action.action_type == T.OFFER_TRADE:
        candidates.append(baseline_action)
    else:
        offered = False
        for record in reversed(state.action_records):
            if record.action.action_type == T.END_TURN:
                break
            if record.action.action_type == T.OFFER_TRADE and record.action.color == color:
                offered = True
                break
        if not offered:
            current_value = value(hand)
            deals = []
            for give in range(5):
                if hand[give] < 2:
                    continue
                for ask in range(5):
                    if give == ask or hand[ask]:
                        continue
                    cards = list(hand)
                    cards[give] -= 1
                    cards[ask] += 1
                    gain = value(cards) - current_value
                    if gain > 0:
                        deals.append((gain, give, ask))
            if deals:
                _, give, ask = max(deals)
                terms = tuple(int(i == give) for i in range(5)) + tuple(int(i == ask) for i in range(5))
                candidates.append(Action(color, T.OFFER_TRADE, terms))

    def describe(a):
        k = a.action_type
        cost = COST.get(k, (0,) * 5)
        after = [h - n for h, n in zip(hand, cost)]
        if k == T.OFFER_TRADE:
            after = [h - pay + get for h, pay, get in zip(hand, a.value[:5], a.value[5:])]
        if k == T.MARITIME_TRADE:
            for r in a.value[:-1]:
                if r:
                    after[RESOURCES.index(r)] -= 1
            after[RESOURCES.index(a.value[-1])] += 1
        point = k in (T.BUILD_SETTLEMENT, T.BUILD_CITY)
        nodes = [a.value] if point else []
        if k == T.BUILD_ROAD:
            nodes = [n for n in a.value if n in board.board_buildable_ids and n not in sites]
        production = max((sum(board.map.node_production[n].values()) for n in nodes), default=0.)
        port_income = max((max(rates) if r is None else rates[RESOURCES.index(r)]
                           for r, ns in board.map.port_nodes.items() if r not in ports and any(n in ns for n in nodes)),
                          default=0.)
        house = readiness(after, COST[T.BUILD_SETTLEMENT])
        city = readiness(after, COST[T.BUILD_CITY])
        dev = readiness(after, COST[T.BUY_DEVELOPMENT_CARD])
        feat = tuple(float(k == t) for t in KINDS) + (
            float(a == baseline_action), production if point else 0., production if k == T.BUILD_ROAD else 0.,
            port_income, house, city, dev, max(0, sum(after)-7)/4, house * production if k == T.BUILD_ROAD else 0.,
            urgency * (k == T.BUY_DEVELOPMENT_CARD), urgency * point, urgency * (k == T.OFFER_TRADE),
            min(1, road_length / 5) * (k == T.BUILD_ROAD), sum(rates[-2:]) * (k == T.BUY_DEVELOPMENT_CARD),
            sum(a.value[5:]) if k == T.OFFER_TRADE else 0.,
        )
        priority = production + port_income + max(city, dev, house)
        return priority, feat

    representatives = {}
    for a in candidates:
        if a.action_type not in KINDS:
            continue
        priority, features = describe(a)
        rank = (a == baseline_action, priority)
        if a.action_type not in representatives or rank > representatives[a.action_type][0]:
            representatives[a.action_type] = rank, a, features
    ordered = sorted(representatives.values(), key=lambda item: item[1] != baseline_action)
    return [(a, f) for _, a, f in ordered] if len(ordered) > 1 else []


class LearnedPlayer(BotPlayer):
    LABEL = "midgame experiment"

    def decide(self, game, playable_actions):
        from .midgame_weights import WEIGHTS, MARGIN

        baseline = super().decide(game, playable_actions)
        choices = options(game, baseline)
        if not choices:
            return baseline
        # A deterministic road award or road split can win from eight points.
        if (baseline.action_type in (T.BUILD_SETTLEMENT, T.BUILD_ROAD)
                and get_actual_victory_points(game.state, self.color) >= game.vps_to_win - 2):
            trial = game.copy()
            trial.execute(baseline)
            if get_actual_victory_points(trial.state, self.color) >= game.vps_to_win:
                return baseline
        scores = [sum(x * w for x, w in zip(features, WEIGHTS, strict=True)) for _, features in choices]
        best = max(range(len(scores)), key=scores.__getitem__)
        return choices[best][0] if scores[best] > scores[0] + MARGIN else baseline
