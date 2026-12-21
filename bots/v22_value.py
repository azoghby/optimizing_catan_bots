"""Observer-relative, portable four-seat win estimates for nonterminal positions."""

import json
from functools import lru_cache
from math import exp
from pathlib import Path

from catanatron.models.enums import RESOURCES
from catanatron.state_functions import (
    get_dev_cards_in_hand,
    get_played_dev_cards,
    get_player_freqdeck,
)

from .land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from .v20_public import design as public_design


def ready(cards, cost, ratios, bank):
    """Fractional readiness including bank conversions and unavailable stock."""
    missing = [max(0, n - h) for n, h in zip(cost, cards)]
    unavailable = sum(max(0, n - b) for n, b in zip(missing, bank))
    surplus = sum(max(0, h - n) // r for h, n, r in zip(cards, cost, ratios))
    return 1 / (1 + max(unavailable, sum(missing) - surplus))


def design(state, observer):
    """Opponent hands contribute only public card counts, even in simulations."""
    if observer not in state.colors or len(state.colors) != 4:
        raise ValueError("Expected an observer seated at a four-player table")
    public = public_design(state)
    board = state.board
    late = min(1.0, max(0.0, (max(x[0] for x in public) - 5) / 4))
    tile = board.map.land_tiles[board.robber_coordinate]
    houses = dict.fromkeys(state.colors, 0)
    cities = dict.fromkeys(state.colors, 0)
    blocked = dict.fromkeys(state.colors, 0.0)
    for n, (owner, kind) in board.buildings.items():
        counts = cities if kind == "CITY" else houses
        counts[owner] += 1
        if tile.resource and n in tile.nodes.values():
            blocked[owner] += (6 - abs(7 - tile.number)) * (1 + (kind == "CITY")) / 36
    army = max(
        [3]
        + [
            get_played_dev_cards(state, c, "KNIGHT") + 1
            for c, x in zip(state.colors, public)
            if x[11]
        ]
    )
    rows = []
    for color, x in zip(state.colors, public):
        wood, brick, sheep, wheat, ore = x[1:6]
        gap = 10 - x[0]
        roads = board.road_lengths.get(color, 0)
        road_gap = max(5, board.road_length + 1) - roads
        sites = board.buildable_node_ids(color)
        best_site = max(
            (sum(board.map.node_production[n].values()) for n in sites), default=0.0
        )
        knights = get_played_dev_cards(state, color, "KNIGHT")
        army_gap = army - knights
        public_extra = [
            blocked[color],
            cities[color],
            houses[color],
            best_site,
            min(wood, brick),
            min(sheep, wheat, ore),
            min(wheat / 2, ore / 3),
            int(road_gap <= 1 and not x[9]),
            int(army_gap <= 1 and x[14] and not x[11]),
            int(gap <= 2 and road_gap <= 1 and not x[9]),
            int(gap <= 1),
            int(gap <= 2),
            int(gap <= 3),
            int(x[16] == 0),
        ]
        private = [0.0] * 10
        if color == observer:
            cards = get_player_freqdeck(state, color)
            ports = board.get_player_port_resources(color)
            ratios = [2 if r in ports else 3 if None in ports else 4 for r in RESOURCES]
            vp = get_dev_cards_in_hand(state, color, "VICTORY_POINT")
            held = get_dev_cards_in_hand(state, color, "KNIGHT")
            city, house, draw = [
                ready(cards, cost, ratios, state.resource_freqdeck)
                for cost in (CITY, SETTLEMENT, DEVELOPMENT)
            ]
            city *= bool(houses[color] and cities[color] < 4)
            house *= bool(sites and houses[color] < 5)
            private = [
                1.0,
                vp,
                x[14],
                held,
                int(held > 0 and army_gap <= 1 and not x[11]),
                city,
                house,
                draw,
                int(gap - vp == 1),
                int(gap - vp == 1 and max(city, house) == 1),
            ]
        extra = public_extra + private
        rows.append(x + extra + [v * late for v in extra])
    return rows


@lru_cache(maxsize=1)
def weights():
    return tuple(
        json.loads((Path(__file__).parent / "models/v22_value.json").read_text())[
            "weights"
        ]
    )


def probabilities(game, observer):
    """Estimate each seat's winning chance from the observer's current information."""
    if game.vps_to_win != 10:
        raise ValueError("V22 value is fitted to ten-point games")
    values = weights()
    scores = [
        sum(a * w for a, w in zip(row, values, strict=True))
        for row in design(game.state, observer)
    ]
    peak = max(scores)
    mass = [exp(v - peak) for v in scores]
    total = sum(mass)
    return {c: m / total for c, m in zip(game.state.colors, mass)}
