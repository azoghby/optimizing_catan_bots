"""Projected public awards and actual wins on the pinned OpenHex engine."""
from copy import deepcopy
from itertools import product
from random import Random
from unittest import TestCase, skipUnless
from unittest.mock import patch

from evaluations.hexbridge.agent import Seat
from evaluations.v2departures import DepartureSeat, Sites, departure_win, reaches

try:
    import openhex as oh
    from openhex.json_codec import (_action_from_json, convert_state_field_names,
                                    normalize_action_fields, strip_static_board)
    from openhex.state import DiceResult
    from services.hidden_info import filter_state_for_player
except ModuleNotFoundError as exc:
    if exc.name != "openhex":
        raise
    oh = None


class TrailTests(TestCase):
    def test_loop_fork_and_cut(self):
        # A loop may return to its first junction, but a road cannot be reused.
        edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (0, 6)]
        self.assertTrue(reaches(edges, set(), 7))
        self.assertFalse(reaches(edges, {0}, 7))
        self.assertTrue(reaches(edges, {0}, 6))
        self.assertFalse(reaches([(0, 1), (0, 2), (0, 3)], set(), 3))

    def test_no_departures_delegates_to_sites(self):
        seat = DepartureSeat.__new__(DepartureSeat)
        seat.geometry = None
        with patch.object(Seat, "decide", return_value={"type": "rollDice"}) as decide:
            view = {"leftPlayers": []}
            self.assertEqual(seat.decide(view, "red", [], allow_offers=False), {"type": "rollDice"})
            decide.assert_called_once_with(view, "red", [], allow_offers=False)
            self.assertIsNone(seat.decide({"leftPlayers": ["red"]}, "red", []))


def view(state):
    raw = filter_state_for_player(oh.to_json(state), state.current_player.value)
    return convert_state_field_names(strip_static_board(raw))


def fixture(*, counts=(2, 1, 2, 4), points=8, roads=False, free=False,
            rolled=False, block=None, rival_length=0, hero_length=4):
    """Construct an award race, then let the engine process the departure."""
    state = oh.GameState.new_game(oh.GameConfig(), oh.generate_standard_board(9), list(oh.PlayerColor))
    hero, rival, other, holder = state.turn_order
    state.current_player = hero
    state.is_setup_phase = False
    state.pending_action = oh.PendingAction(type="rollDice")
    if rolled or roads:
        state.dice = DiceResult(2, 3)
        state.pending_action = None
    seat = DepartureSeat(convert_state_field_names(oh.to_json(state))["board"])
    me = state.get_player(hero)

    def vertex(n):
        return oh.VertexPoint(**seat.geometry.vertices[n])

    def path(owner, nodes):
        for a, b in zip(nodes, nodes[1:]):
            state.board.roads.append(oh.Road(oh.Edge.between(vertex(a), vertex(b)), owner))

    for n in (24, 27, 31):
        state.board.cities.append(oh.VertexBuilding(vertex(n), hero))
    vp = oh.DevCard.VICTORY_POINT
    me.dev_cards[vp] = points - 6
    state.dev_card_deck[vp] -= points - 6
    engine = oh.OpenHexEngine()
    if roads:
        path(hero, [0, 1, 2, 3, 4, 5][:hero_length + 1])
        path(holder, [37, 38, 39, 41, 42, 40, 44, 43])
        path(rival, [20, 19, 46, 48, 49, 50, 51][:rival_length + 1])
        if block is not None:
            state.board.settlements.append(oh.VertexBuilding(vertex(block), holder))
        engine._update_longest_road(state, [])
        if free:
            state.pending_action = oh.PendingAction(type="placeFreeRoad", remaining=1)
            state.played_dev_card_this_turn = True
        else:
            for r in (oh.Resource.WOOD, oh.Resource.BRICK):
                me.hand[r] = 1
                state.bank[r] -= 1
    else:
        k = oh.DevCard.KNIGHT
        for c, n in zip(state.turn_order, counts):
            state.get_player(c).knights_played = n
            state.get_player(c).played_dev_cards[k] = n
            state.dev_card_deck[k] -= n
        state.largest_army_player = holder
        me.dev_cards[k] = 1
        state.dev_card_deck[k] -= 1
    left = engine.execute_action(state, oh.Action(type="leaveGame", player=holder))
    if not left.success:
        raise AssertionError(left.error)
    return seat, left.state


@skipUnless(oh, "Requires the pinned OpenHex engine")
class DepartureTests(TestCase):
    def finish(self, seat, state, kind):
        hero = state.current_player
        before = view(state)
        original = deepcopy(before)
        self.assertIs(seat.policy, Sites)
        with patch.object(Seat, "decide", side_effect=AssertionError("unexpected fallback")):
            move = seat.decide(before, hero.value, [], allow_offers=False)
        self.assertEqual(before, original)
        self.assertEqual(move["type"], kind)
        action = _action_from_json(dict(normalize_action_fields(move), player=hero.value))
        result = oh.OpenHexEngine().execute_action(state, action)
        self.assertTrue(result.success, result.error)
        self.assertEqual(result.state.winner, hero)
        self.assertEqual(result.state.compute_vp(hero), state.compute_vp(hero) + 2)
        return result.state

    def miss(self, seat, state):
        self.assertIsNone(departure_win(seat.geometry, view(state), state.current_player.value))

    def test_departed_knights_stay_public_before_and_after_roll(self):
        for rolled in (False, True):
            seat, state = fixture(rolled=rolled)
            self.assertEqual(state.compute_vp(state.current_player), 8)
            self.assertIsNone(state.largest_army_player)
            after = self.finish(seat, state, "playKnight")
            self.assertEqual(after.largest_army_player, after.current_player)
            self.assertEqual(after.get_player(after.left_players[0]).knights_played, 4)
            self.assertEqual(after.dev_card_deck, state.dev_card_deck)

    def test_ties_incumbency_and_insufficient_points(self):
        for counts in ((2, 3, 3, 4), (2, 3, 1, 4), (1, 1, 1, 4)):
            self.miss(*fixture(counts=counts))
        self.miss(*fixture(points=7))
        self.miss(*fixture(counts=(3, 2, 1, 4), points=6))  # Already holds Army.
        self.finish(*fixture(counts=(3, 3, 1, 4)), "playKnight")

    def test_second_departure_and_an_old_knight_beside_a_new_one(self):
        seat, state = fixture(counts=(2, 3, 1, 4), rolled=True)
        self.miss(seat, state)
        left = oh.OpenHexEngine().execute_action(
            state, oh.Action(type="leaveGame", player=state.turn_order[1]))
        self.assertTrue(left.success, left.error)
        me = left.state.get_player(state.current_player)
        me.dev_cards_bought_this_turn[oh.DevCard.KNIGHT] = 1
        me.dev_cards[oh.DevCard.KNIGHT] += 1
        left.state.dev_card_deck[oh.DevCard.KNIGHT] -= 1
        self.finish(seat, left.state, "playKnight")

    def test_unavailable_knight_or_wrong_window(self):
        seat, state = fixture(rolled=True)
        me = state.get_player(state.current_player)
        me.dev_cards_bought_this_turn[oh.DevCard.KNIGHT] = 1
        self.miss(seat, state)
        me.dev_cards_bought_this_turn.clear()
        state.played_dev_card_this_turn = True
        self.miss(seat, state)
        state.played_dev_card_this_turn = False
        state.pending_action = oh.PendingAction(type="moveRobber")
        self.miss(seat, state)
        state.pending_action = None
        state.config.robber_mode = oh.RobberMode.FRIENDLY
        self.miss(seat, state)

    def test_departed_road_length_stays_public_paid_and_free(self):
        for free in (False, True):
            seat, state = fixture(roads=True, free=free)
            self.assertIsNone(state.longest_road_player)
            after = self.finish(seat, state, "placeFreeRoad" if free else "buildRoad")
            self.assertEqual(after.longest_road_player, state.current_player)
            self.assertEqual(after.get_player(state.left_players[0]).longest_road_length, 7)
            self.assertEqual(after.get_player(state.current_player).longest_road_length, 5)

    def test_departed_building_still_blocks_a_road(self):
        seat, state = fixture(roads=True, block=2)
        self.assertEqual(state.get_player(state.current_player).longest_road_length, 2)
        self.miss(seat, state)
        # The building at the end of the trail still permits its use as an endpoint.
        self.finish(*fixture(roads=True, block=4), "buildRoad")

    def test_longest_road_active_tie_and_breaking_vacant_tie(self):
        self.miss(*fixture(roads=True, rival_length=5))
        self.finish(*fixture(roads=True, rival_length=5, hero_length=5), "buildRoad")
        seat, state = fixture(roads=True)
        state.get_player(state.current_player).hand.clear()
        self.miss(seat, state)

    def test_hidden_rival_composition_does_not_change_the_move(self):
        for roads in (False, True):
            seat, state = fixture(roads=roads)
            hero, a, b, _ = state.turn_order
            left, right = state.get_player(a), state.get_player(b)
            for owner, resource, card in ((left, oh.Resource.ORE, oh.DevCard.VICTORY_POINT),
                                          (right, oh.Resource.WOOD, oh.DevCard.KNIGHT)):
                owner.hand[resource] = 1
                state.bank[resource] -= 1
                owner.dev_cards[card] = 1
                state.dev_card_deck[card] -= 1
            before = view(state)
            expected = departure_win(seat.geometry, before, hero.value)
            self.assertIsNotNone(expected)
            left.hand, right.hand = right.hand, left.hand
            left.dev_cards, right.dev_cards = right.dev_cards, left.dev_cards
            self.assertEqual(before, view(state))
            self.assertEqual(seat.decide(view(state), hero.value, []), expected)

    def test_generated_trails(self):
        self.assertGreater(check_trails(12), 0)


def check_trails(count):
    """Compare with every legal one-road extension on synthetic networks."""
    rng = Random(91143)
    engine = oh.OpenHexEngine()
    wins = 0
    for i in range(count):
        seat, state = fixture(roads=True, free=bool(i % 2), rival_length=(0, 5, 6)[i % 3])
        hero = state.current_player
        board = state.board
        board.roads = [r for r in board.roads if r.player != hero]
        edges = list(dict.fromkeys(edge for t in board.tiles for edge in t.location.edges()))

        def available():
            return [e for e in edges if board.road_at(e) is None
                    and engine._is_road_connected(state, hero, e)]

        for _ in range(rng.randint(4, 15)):
            board.roads.append(oh.Road(rng.choice(available()), hero))
        # Construct cuts through the middle of a network, including a left
        # seat's piece which still blocks traversal in the reference rules.
        if i % 4:
            junctions = [v for r in board.roads if r.player == hero for v in r.edge.vertices
                         if not board.building_at(v)
                         and not any(board.building_at(n) for n in v.adjacent_vertices())]
            if junctions:
                board.settlements.append(oh.VertexBuilding(rng.choice(junctions), state.left_players[0]))
        engine._update_longest_road(state, [])
        legal_wins = []
        if state.longest_road_player != hero and board.player_road_count(hero) < 15:
            target = max(5, 1 + max(state.get_player(c).longest_road_length
                                    for c in state.seats_in_play() if c != hero))
            for edge in available():
                board.roads.append(oh.Road(edge, hero))
                if engine._compute_longest_road(state, hero) >= target:
                    legal_wins.append(edge)
                board.roads.pop()
        move = departure_win(seat.geometry, view(state), hero.value)
        if bool(move) != bool(legal_wins):
            raise AssertionError((i, legal_wins, move))
        if move:
            action = _action_from_json(dict(normalize_action_fields(move), player=hero.value))
            result = engine.execute_action(state, action)
            if action.edge() not in legal_wins or not result.success or result.state.winner != hero:
                raise AssertionError((i, move, result.error))
            wins += 1
    return wins


def check_armies():
    """Cross-check the one-Knight certificate over physically possible counts."""
    engine = oh.OpenHexEngine()
    cases = wins = 0
    for h, a, b, d in product(range(5), range(5), range(5), range(3, 6)):
        if d < max(h, a, b) or h + a + b + d + 1 > 14:
            continue  # The departing player held Army. Reserve our old Knight.
        seat, state = fixture(counts=(h, a, b, d), rolled=bool(cases % 2))
        if state.winner:
            continue
        hero = state.current_player
        target = next(t.location for t in state.board.tiles if t.location != state.board.robber)
        result = engine.execute_action(state, oh.Action(type="playKnight", player=hero, location=target))
        move = departure_win(seat.geometry, view(state), hero.value)
        if not result.success or bool(move) != (result.state.winner == hero):
            raise AssertionError((h, a, b, d, result.error, move))
        if move:
            action = _action_from_json(dict(normalize_action_fields(move), player=hero.value))
            actual = engine.execute_action(state, action)
            if not actual.success or actual.state.winner != hero:
                raise AssertionError((h, a, b, d, actual.error))
            wins += 1
        cases += 1
    return wins, cases
