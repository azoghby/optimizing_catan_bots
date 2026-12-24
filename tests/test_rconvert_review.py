"""Adversarial active-only finish tests using fresh production Seat instances."""

import unittest
from random import Random

try:
    from openhex import DevCard, Resource
except ModuleNotFoundError as exc:
    if exc.name != "openhex":
        raise
    raise unittest.SkipTest("Optional local OpenHex engine unavailable") from exc
from openhex.state import DiceResult

from evaluations.hexbridge import local as ref
from evaluations.goal_rconvert import Candidate
from evaluations.r_convert_audit import filtered, route


def push(engine, state, events, move):
    who = state.current_player.value
    act = ref._action_from_json(dict(ref.normalize_action_fields(move), player=who))
    response = engine.execute_action(state, act)
    if not response.success:
        raise ValueError(response.error)
    for event in response.events:
        events.append(ref.convert_event_field_names(
            ref.filter_event_for_player(ref.to_json(event), "red")))
    return response.state


def supply(state, player, counts):
    seat = state.get_player(player)
    for resource, n in zip(Resource, counts, strict=True):
        state.bank[resource] += seat.hand.get(resource, 0) - n
        if state.bank[resource] < 0:
            raise ValueError("Inconsistent fixture bank")
        seat.hand[resource] = n


def position(seed=193, gap=3, card=DevCard.YEAR_OF_PLENTY):
    """Four roads already down. The fifth opens a site cutting a six-edge rival.

    All placements use the reference engine. We inject inventories and skip
    intervening turns to isolate the hand and geometry after rolling.
    """
    engine = ref.OpenHexEngine(Random(seed))
    state = ref.GameState.new_game(
        ref.GameConfig(), ref.generate_standard_board(seed), list(ref.PlayerColor))
    board = ref.convert_state_field_names(ref.to_json(state))["board"]
    geo = ref.Seat(board, "expert").geometry
    events = []
    hero, rival = state.turn_order[:2]
    setup = [(11, (10, 11)), (18, (16, 18)), (25, (24, 25)), (31, (30, 31)),
             (35, (34, 35)), (43, (43, 44)), (19, (19, 20)), (2, (1, 2))]
    for node, edge in setup:
        state = push(engine, state, events, dict(type="placeInitialSettlement", vertex=geo.vertices[node]))
        state = push(engine, state, events, dict(type="placeInitialRoad", edge=[geo.vertices[n] for n in edge]))
    state.pending_action = None
    state.dice = DiceResult(2, 2)
    for c, roads in ((hero, [(9, 10), (2, 9)]), (rival, [(5, 16), (0, 5), (0, 20), (19, 46)])):
        state.current_player = c
        supply(state, c, (6, 6, 0, 0, 0))
        for edge in roads:
            state = push(engine, state, events, dict(type="buildRoad", edge=[geo.vertices[n] for n in edge]))
    state.current_player = hero
    state.turn_number = 41
    me = state.get_player(hero)
    state.largest_army_player = hero
    me.played_dev_cards[DevCard.KNIGHT] = 3
    me.knights_played = 3
    state.dev_card_deck[DevCard.KNIGHT] -= 3
    for face, n in [(card, 1), (DevCard.VICTORY_POINT, 10 - gap - state.compute_vp(hero))]:
        me.dev_cards[face] = n
        state.dev_card_deck[face] -= n
    supply(state, hero, (2, 2, 0, 0, 0))
    return engine, state, board, events


class ReviewActiveFinisher(unittest.TestCase):
    def test_road_after_plenty_reaches_the_cut(self):
        for gap in (2, 3):
            _, state, board, events = position(gap=gap)
            result, path = route(board, state, events)
            self.assertEqual(result, "won")
            self.assertEqual([m["type"] for _, m in path],
                             ["playYearOfPlenty", "buildRoad", "buildSettlement"])

    def test_monopoly_cut(self):
        _, state, board, events = position(card=DevCard.MONOPOLY)
        supply(state, state.current_player, (0, 2, 1, 1, 0))
        result, path = route(board, state, events)
        self.assertEqual(result, "won")
        self.assertEqual(path[0][1], dict(type="playMonopoly", resource="wood"))

    def test_counter_price_survives_every_refresh(self):
        engine, state, board, events = position()
        hero, rival = state.turn_order[:2]
        supply(state, hero, (2, 1, 0, 0, 1))
        supply(state, rival, (0, 1, 0, 0, 0))
        state = push(engine, state, events, dict(type="proposeTrade", offering={"ore": 1},
                                                 requesting={"brick": 1}))
        action = ref._action_from_json(dict(type="acceptTrade", player=rival.value,
                                            tradeId=state.trades[0].trade_id))
        response = engine.execute_action(state, action)
        self.assertTrue(response.success, response.error)
        state = response.state
        events.extend(ref.convert_event_field_names(ref.filter_event_for_player(ref.to_json(e), hero.value))
                      for e in response.events)
        before = filtered(state, hero.value)
        seat = ref.Seat(board, "expert")
        seat.policy = Candidate
        self.assertEqual(seat.decide(before, hero.value, events)["type"], "confirmTrade")
        for short in (False, True):
            result, path = route(board, state, events, short=short)
            self.assertEqual(result, "won")
            self.assertEqual(path[0][1]["type"], "confirmTrade")


def four_roads():
    """Rebuild archive 96230155's turn 56 geometry. Inventories are synthetic."""
    engine = ref.OpenHexEngine(Random(15))
    state = ref.GameState.new_game(
        ref.GameConfig(), ref.generate_standard_board(96230155), list(ref.PlayerColor))
    board = ref.convert_state_field_names(ref.to_json(state))["board"]
    geo = ref.Seat(board, "expert").geometry
    events = []
    red, blue, white, hero = state.turn_order
    setup = [(17, 18), (9, 10), (5, 0), (19, 21), (14, 37), (12, 13), (22, 23), (1, 6)]

    def apply(move):
        nonlocal state
        action = ref._action_from_json(dict(ref.normalize_action_fields(move), player=state.current_player.value))
        result = engine.execute_action(state, action)
        if not result.success:
            raise ValueError(result.error)
        state = result.state
        events.extend(ref.convert_event_field_names(
            ref.filter_event_for_player(ref.to_json(e), hero.value)) for e in result.events)

    for node, other in setup:
        apply(dict(type="placeInitialSettlement", vertex=geo.vertices[node]))
        apply(dict(type="placeInitialRoad", edge=[geo.vertices[n] for n in (node, other)]))
    state.pending_action = None
    state.dice = DiceResult(2, 1)
    for c, part in (
        (blue, (23, 52)), (hero, (37, 38)), (hero, 38), (red, -17), (blue, 52),
        (red, (7, 6)), (white, (13, 34)), (white, (35, 34)), (hero, -19), (red, 7),
        (blue, (29, 10)), (white, 34), (hero, (37, 36)), (blue, 29), (blue, (29, 28)),
        (blue, (27, 28)), (white, (35, 36)), (white, (11, 12)), (hero, 36),
        (red, -1), (blue, (27, 26)),
    ):
        state.current_player = c
        if isinstance(part, tuple):
            supply(state, c, (1, 1, 0, 0, 0))
            apply(dict(type="buildRoad", edge=[geo.vertices[n] for n in part]))
        elif part > 0:
            supply(state, c, (1, 1, 1, 1, 0))
            apply(dict(type="buildSettlement", vertex=geo.vertices[part]))
        else:
            supply(state, c, (0, 0, 0, 2, 3))
            apply(dict(type="buildCity", vertex=geo.vertices[-part]))
    state.current_player = hero
    state.turn_number = 56
    for face, n in ((DevCard.VICTORY_POINT, 2), (DevCard.ROAD_BUILDING, 1), (DevCard.MONOPOLY, 1)):
        state.get_player(hero).dev_cards[face] = n
        state.dev_card_deck[face] -= n
    for c, hand in zip(state.turn_order, [(1, 1, 0, 0, 0), (3, 0, 0, 0, 0), (2, 0, 0, 0, 1),
                                          (3, 3, 8, 0, 0)], strict=True):
        supply(state, c, hand)
    return state, board, events


class FourRoadReview(unittest.TestCase):
    def test_sites_has_a_win_that_r33_loses_during_reprojection(self):
        # The R33 snapshot used one maximum search depth across different
        # development options. After Monopoly its paid cap drops back to 3.
        from evaluations.goal_v2sites import Candidate as Sites

        state, board, events = four_roads()
        self.assertEqual(state.compute_vp(state.current_player), 7)
        result, path = route(board, state, events, Sites)
        self.assertEqual(result, "won")
        self.assertEqual(path[0][1]["type"], "playRoadBuilding")
        result, path = route(board, state, events, Candidate)
        self.assertEqual(path[0][1], dict(type="playMonopoly", resource="wood"))
        self.assertIsNone(path[1][0])
        self.assertEqual(result, "uncertain")
        self.assertEqual(path[-1][1]["type"], "endTurn")
