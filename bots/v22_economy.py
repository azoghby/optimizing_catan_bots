"""V22 public opening and trade overlays. No private rival hand or deck inputs."""

from catanatron.game import is_valid_action
from catanatron.models.enums import RESOURCES, Action
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points,
    get_player_freqdeck,
    get_visible_victory_points,
    player_num_resource_cards,
)

from .counter_value import confirmation
from .intelligence import production_rates
from .land_strategy import CITY, DEVELOPMENT, SETTLEMENT, LandPlan
from .opening_plan import OpeningDraft
from .trade_policy import PublicSeat, TradeTable
from .turn_search import fund


def pair_security(game_map, first, second):
    """Value income remaining after a rival blocks the strongest shared hex."""
    pips = {}
    for node in (first, second):
        for tile in game_map.adjacent_tiles[node]:
            if tile.resource:
                pips[tile] = pips.get(tile, 0) + 6 - abs(7 - tile.number)
    return (sum(pips.values()) - max(pips.values(), default=0)) / 36


def route_value(land, sites):
    """Expansion options that diversify the island pair or open a usable port."""
    best = 0.0
    for n in sites:
        income = land.board.map.node_production[n]
        missing = sum(p for r, p in income.items() if not land.production[r])
        best = max(best, missing + land.port_gain(n))
    return best


class _Draft(OpeningDraft):
    """Share each simulated return pick between baseline and security terms."""

    def return_options(self, node):
        if node not in self.options:
            self.options[node] = super().return_options(node)
        return self.options[node]

    def __init__(self, board, color, seats):
        super().__init__(board, color, seats)
        self.options = {}


def opening(game, actions, base):
    """Rerank close draft choices. Keep public snake-order, port and tempo forecasts."""
    state, color = game.state, base.color
    if not state.is_initial_build_phase or len(actions) < 2 or len(state.colors) != 4:
        return base
    if base.action_type not in (T.BUILD_SETTLEMENT, T.BUILD_ROAD):
        return base
    board = state.board
    production = dict(zip(RESOURCES, production_rates(board, state.colors)[color]))
    seats = tuple(PublicSeat(c, 0, 0) for c in state.colors)
    land = LandPlan(
        color, (), board, TradeTable(seats, color, initial=True), production
    )
    land.draft = draft = _Draft(board, color, seats)

    def score(a):
        if a.action_type == T.BUILD_ROAD:
            ends = set(a.value) - land.network - board.buildings.keys()
            sites = {
                n
                for end in ends
                for n in board.buildable_subgraph[end]
                if n in draft.available
                and n not in land.network
                and board.get_edge_color((end, n)) is None
            }
            # Price the best *surviving* options in each draft, including
            # the second-best route when opponents close the favorite.
            survival = sum(
                route_value(land, sites & remaining)
                for remaining in draft.surviving_sites
            ) / len(draft.surviving_sites)
            return land.score(a) + 0.18 * survival
        if land.own:
            first = next(iter(land.own))
            safety = pair_security(board.map, first, a.value)
        else:
            options = draft.return_options(a.value)
            if not options:
                return land.score(a)
            security = [pair_security(board.map, a.value, n) for n, _ in options]
            safety = 0.5 * (sum(security) / len(security) + min(security))
        return land.score(a) + 0.15 * safety

    return max(actions, key=lambda a: (score(a), a == base))


def market_power(state, color, hand, resource):
    """A short-lived premium, strongest when rivals have neither stock nor income."""
    rates = production_rates(state.board, state.colors)
    own = rates[color][resource]
    outside = sum(income[resource] for c, income in rates.items() if c != color)
    stock = max(0, 19 - state.resource_freqdeck[resource] - hand[resource])
    # Count distinct buyers. A player cannot manufacture extra scarcity
    # by repeating the same request in a negotiation.
    buyers = set()
    turns = 0
    for record in reversed(state.action_records):
        a = record.action
        if a.action_type == T.END_TURN:
            turns += 1
            if turns >= 2 * len(state.colors):
                break
        elif (
            a.action_type == T.OFFER_TRADE
            and a.color != color
            and a.value[5 + resource]
        ):
            buyers.add(a.color)
    share = own / (own + outside + 1 / 36)
    return share * (1 + 0.2 * len(buyers)) / (1 + 0.35 * stock)


def builds(state, color, hand):
    """An immediately achievable purchase outweighs bargaining for a premium."""
    board = state.board
    ports = board.get_player_port_resources(color)
    ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)
    buildings = [kind for owner, kind in board.buildings.values() if owner == color]
    goals = []
    if "SETTLEMENT" in buildings and buildings.count("CITY") < 4:
        goals.append(CITY)
    if buildings.count("SETTLEMENT") < 5 and board.buildable_node_ids(color):
        goals.append(SETTLEMENT)
    if state.development_listdeck:
        goals.append(DEVELOPMENT)
    return {
        cost
        for cost in goals
        if fund(cost, hand, state.resource_freqdeck, ratios, (0,) * 5)
    }


def negotiate(game, actions, base, style):
    """Price scarcity without overturning a rejected trade or a winning sequence."""
    if base.action_type not in (T.OFFER_TRADE, T.ACCEPT_TRADE):
        return base
    state, color = game.state, base.color
    if game.vps_to_win - get_actual_victory_points(state, color) <= 4:
        return base
    responding = base.action_type == T.ACCEPT_TRADE
    offered, asked = tuple(base.value[:5]), tuple(base.value[5:10])
    pay, get = (asked, offered) if responding else (offered, asked)
    if sum(get) != 1 or max(pay) != (1 if responding else 2) or sum(pay) != max(pay):
        return base
    sold, bought = pay.index(max(pay)), get.index(1)
    hand = get_player_freqdeck(state, color)
    leverage = market_power(state, color, hand, sold)
    threshold = 0.68
    if (style == "road" and sold in (0, 1)) or (style == "development" and sold >= 2):
        threshold -= 0.08
    if leverage < threshold:
        return base
    if responding:
        proposer = state.colors[state.current_turn_index]
        after = tuple(h - p + g for h, p, g in zip(hand, pay, get))
        if builds(state, color, after) - builds(state, color, hand):
            return base
        # Do not demand terms that the proposer cannot pay, or could
        # satisfy at their own port without financing our next purchase.
        if (
            player_num_resource_cards(state, proposer) < 2
            or 19 - state.resource_freqdeck[bought] - hand[bought] < 2
            or (
                RESOURCES[bought] in state.board.get_player_port_resources(proposer)
                and state.resource_freqdeck[sold]
            )
        ):
            return base
        terms = tuple(2 * n for n in get) + pay
        lead = max(
            0,
            get_visible_victory_points(state, proposer)
            - get_actual_victory_points(state, color),
        )
        if confirmation(base.value, terms) * leverage < 0.21 - min(0.06, 0.02 * lead):
            return base
        candidate = Action(color, T.COUNTER_TRADE, terms)
    else:
        # Open at one for one while we control supply. After a failed bid
        # the base policy can sweeten it without being rewritten again.
        terms = tuple(n // 2 for n in pay) + get
        previous = False
        for record in reversed(state.action_records):
            a = record.action
            if a.color != color:
                continue
            if a.action_type == T.END_TURN:
                if previous:
                    break
                previous = True
            if a.action_type == T.OFFER_TRADE and (
                not previous or tuple(a.value[:10]) == terms
            ):
                return base
        candidate = Action(color, T.OFFER_TRADE, terms)
    return candidate if is_valid_action(actions, state, candidate) else base
