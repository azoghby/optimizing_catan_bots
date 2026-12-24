"""Blind behavioral probes for the complete Sites stack and OpenHex adapter."""
from collections import Counter
from unittest import TestCase, skipUnless
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionPrompt, ActionType as T, DEVELOPMENT_CARDS

from evaluations.goal_v2threat import army_possible
from evaluations.goal_v2win import secure
from evaluations.hexbridge import ladder
from evaluations.hexbridge.agent import Seat
from evaluations.hexbridge.position import Geometry
from evaluations.v2privacy import Sites, check_view, perturb, rival_cards
from .test_trades import opening, set_hand, set_public_points
from .test_v2dev import BID, HAUL, R, answer as sale, turn21
from .test_v2integration import observed
from .test_v2threat import B, O, W, turn60
from .test_v2win import SHEEP_WOOD, answer, road_position
from .test_v2win_review import vacant_army

try:
    import openhex as oh
    from openhex.json_codec import convert_state_field_names, strip_static_board
    from services.hidden_info import filter_state_for_player
except ModuleNotFoundError as exc:
    if exc.name != "openhex":
        raise
    oh = None


def totals(game, hero):
    cards = rival_cards(game.state, hero)
    unseen = Counter(game.state.development_listdeck)
    for _, dev in cards.values():
        unseen.update(dict(zip(DEVELOPMENT_CARDS, dev)))
    return (unseen, tuple(map(sum, zip(*(r for r, _ in cards.values())))),
            [(c, sum(r), sum(d), sf.get_visible_victory_points(game.state, c))
             for c, (r, d) in cards.items()],
            tuple(sf.get_player_freqdeck(game.state, hero)),
            tuple(sf.get_dev_cards_in_hand(game.state, hero, d) for d in DEVELOPMENT_CARDS),
            sf.get_actual_victory_points(game.state, hero), tuple(game.state.resource_freqdeck))


def shadow(game, hero, seed):
    bot = observed(game, Sites, hero, limit=0)
    other = game.copy()
    flags = perturb(other, hero, seed)
    clone = Sites(hero)
    clone.limit = 0
    clone.budget = 0
    clone.observe_openhex(other, bot._messages)
    if bot._observed is None or clone._observed is None:
        raise AssertionError("The fixed evidence must yield a posterior in both worlds")
    return other, clone.decide(other, other.playable_actions), flags


def overlapping(second, attempts=1):
    g = opening()
    active, hero, other, last = g.state.colors
    set_hand(g, active, (1, 0, 1, 0, 1))
    set_hand(g, hero, (0, 2, 0, 0, 0))
    for c in (other, last):
        set_hand(g, c, (0,) * 5)
    g.execute(Action(active, T.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 2, 0, 0, 0)))
    g.state.action_records.pop()
    rival, me = active.name.lower(), hero.name.lower()
    events = [dict(type="tradeProposed", player=rival, tradeId=1,
                   offering={"wood": 1}, requesting={"brick": 2})]
    if second:
        events.append(dict(type="tradeProposed", player=rival, tradeId=2,
                           offering={"sheep": 1}, requesting={"brick": 2}))
    d = dict(currentPlayer=rival, trades=[dict(e, proposer=rival, accepting=[], rejected=[],
                                                counterTo=None) for e in events])
    for tid in range(len(events) + 1, len(events) + attempts + 1):
        events.extend([
            dict(type="tradeProposed", player=me, tradeId=tid, counterTo=1,
                 offering={"brick": 1}, requesting={"sheep": 1, "ore": 1}),
            dict(type="tradeRejected", player=rival, tradeId=tid),
            dict(type="tradeCancelled", player=me, tradeId=tid, reason="allRejected"),
        ])
    Geometry.__new__(Geometry).history(g.state, events)
    bot = observed(g, Sites, hero, messages=events)
    return Seat.__new__(Seat).trade(d, me, g.state, lambda: bot.decide(g, g.playable_actions))


class Privacy(TestCase):
    def test_redaction_checker(self):
        d = {"players": [{"color": "blue", "hand": {"wood": 1}}], "devCardDeck": {"remaining": 17}}
        with self.assertRaises(ValueError):
            check_view(d, "red", [])
        check_view(d, "blue", [])
        d["players"].clear()
        with self.assertRaises(ValueError):
            check_view(dict(d, balancedDice={"deck": [7, 6]}), "red", [])
        with self.assertRaises(ValueError):
            check_view(dict(d, devCardDeck={"knight": 1}), "red", [])
        with self.assertRaises(ValueError):
            check_view(d, "red", [dict(type="devCardBought", player="blue", card="knight")])
        with self.assertRaises(ValueError):
            check_view(d, "red", [dict(type="resourceStolen", player="blue", target="white", resource="ore")])

    @skipUnless(oh, "OpenHex reference engine unavailable")
    def test_server_hand_and_unseen_development_swap(self):
        state = oh.GameState.new_game(oh.GameConfig(), oh.generate_standard_board(42),
                                      list(oh.PlayerColor))
        hero, a, b, _ = state.turn_order
        me = hero.value
        a, b = state.get_player(a), state.get_player(b)
        wood, ore = oh.Resource.WOOD, oh.Resource.ORE
        for r in (wood, ore):
            state.bank[r] -= 1
        a.hand[wood], b.hand[ore] = 1, 1
        knight, vp = oh.DevCard.KNIGHT, oh.DevCard.VICTORY_POINT
        a.dev_cards[knight], b.dev_cards[vp] = 1, 1
        for d in (knight, vp):
            state.dev_card_deck[d] -= 1

        def filtered():
            view = convert_state_field_names(strip_static_board(filter_state_for_player(oh.to_json(state), me)))
            check_view(view, me, [])
            return view

        before = filtered()
        a.hand, b.hand = b.hand, a.hand
        a.dev_cards, b.dev_cards = b.dev_cards, a.dev_cards
        self.assertEqual(filtered(), before)
        a.dev_cards[vp], a.dev_cards[knight] = 0, 1
        state.dev_card_deck[vp] += 1
        state.dev_card_deck[knight] -= 1
        self.assertEqual(filtered(), before)

    @skipUnless(oh, "OpenHex reference engine unavailable")
    def test_departed_holder_audit(self):
        # Characterize the projection's conservative false negative. Reference
        # awards count only active knights. The bridge retains departed records.
        state = oh.GameState.new_game(oh.GameConfig(), oh.generate_standard_board(9),
                                      list(oh.PlayerColor))
        hero, _, _, departed = state.turn_order
        state.pending_action = oh.PendingAction(type="rollDice")
        state.is_setup_phase = False
        state.current_player = hero
        state.largest_army_player = departed
        knight = oh.DevCard.KNIGHT
        for c, n in zip(state.turn_order, (2, 1, 2, 4)):
            player = state.get_player(c)
            player.knights_played = n
            player.played_dev_cards[knight] = n
            state.dev_card_deck[knight] -= n
        state.get_player(hero).dev_cards[knight] = 1
        state.dev_card_deck[knight] -= 1
        engine = oh.OpenHexEngine()
        left = engine.execute_action(state, oh.Action(type="leaveGame", player=departed))
        self.assertTrue(left.success, left.error)
        self.assertIsNone(left.state.largest_army_player)
        me = hero.value
        public = filter_state_for_player(oh.to_json(left.state), me)
        seat = Seat(convert_state_field_names(public)["board"], "expert")
        view = convert_state_field_names(strip_static_board(public))
        game = seat.geometry.project(view, me, [])
        self.assertFalse(army_possible(game.state, game.state.current_color()))
        target = next(t.location for t in state.board.tiles if t.location != state.board.robber)
        result = engine.execute_action(left.state, oh.Action(type="playKnight", player=hero,
                                                             location=target))
        self.assertTrue(result.success, result.error)
        self.assertEqual(result.state.largest_army_player, hero)

    def test_sale_execution_and_recovery(self):
        game = turn21()
        self.assertEqual(observed(game, Sites, R).decide(game, game.playable_actions), BID)
        sale(game, True)
        for expected in (T.CONFIRM_TRADE, HAUL.action_type):
            action = observed(game, Sites, R, limit=0).decide(game, game.playable_actions)
            self.assertEqual(action.action_type, expected)
            for seed in range(4):
                self.assertEqual(shadow(game, R, seed)[1], action)
            game.execute(action)
        self.assertEqual(action, HAUL)

    def test_fixed_public_evidence_wins_over_fake_private_cards(self):
        g, _ = turn60()
        s = g.state
        s.current_turn_index = s.colors.index(O)
        s.current_prompt = ActionPrompt.DECIDE_TRADE
        s.is_resolving_trade = True
        s.current_trade = (0, 0, 0, 2, 0, 1, 0, 0, 0, 0, s.current_turn_index)
        set_public_points(g, O, 9)
        s.player_state[sf.player_key(s, O) + "_KNIGHT_IN_HAND"] = 0
        set_hand(g, O, (0, 1, 1, 3, 0))
        set_hand(g, B, (3, 0, 0, 0, 0))
        set_hand(g, W, (1, 0, 0, 0, 3))
        s.player_state[sf.player_key(s, B) + "_KNIGHT_IN_HAND"] = 1
        # Of 14 knights, nine were played and Red and Blue hold one each.
        s.development_listdeck = ["KNIGHT"] * 3 + ["VICTORY_POINT"] * 3 + ["ROAD_BUILDING", "YEAR_OF_PLENTY"]
        base = totals(g, W)
        original = observed(g, Sites, W, limit=0).decide(g, g.playable_actions)
        self.assertEqual(original.action_type, T.REJECT_TRADE)
        changed = Counter()
        for seed in range(16):
            trial, move, flags = shadow(g, W, seed)
            self.assertEqual(totals(trial, W), base)
            self.assertEqual(move, original)
            changed.update(flags)
        for field in ("hidden_points", "resources", "development", "deck"):
            self.assertGreater(changed[field], 0)

    def test_winning_confirmation_survives_disabled_offers_and_unknown_cards(self):
        g, hero, rival = road_position()
        other = g.state.colors[2]
        set_hand(g, other, (0, 0, 2, 0, 0))
        set_hand(g, g.state.colors[3], (0, 0, 0, 1, 0))
        g.state.player_state[sf.player_key(g.state, other) + "_KNIGHT_IN_HAND"] = 1
        g.state.development_listdeck.remove("KNIGHT")
        g.execute(Action(hero, T.OFFER_TRADE, (0, 0, 1, 0, 0, 0, 0, 0, 0, 1)))
        answer(g, rival, counter=SHEEP_WOOD)
        for expected in (T.CONFIRM_TRADE, T.BUILD_ROAD):
            original = observed(g, Sites, hero, limit=0).decide(g, g.playable_actions)
            self.assertEqual(original.action_type, expected)
            for seed in range(4):
                self.assertEqual(shadow(g, hero, seed)[1], original)
            g.execute(original)
        self.assertEqual(g.winning_color(), hero)

    def test_vacant_army_tie_does_not_certify_win(self):
        game, hero, rival = road_position(points=6)
        vacant_army(game, hero)
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, rival)
        bot = observed(game, Sites, hero)
        self.assertIsNone(secure(bot, game, game.playable_actions))

    def test_counter_overlap_probe(self):
        prior = dict(type="proposeTrade", counterTo=1, offering={"brick": 1},
                     requesting={"sheep": 1, "ore": 1})
        for second in (False, True):
            self.assertEqual(overlapping(second, 0), prior)
        self.assertEqual(overlapping(False), dict(type="rejectTrade", tradeId=1))
        self.assertEqual(overlapping(True), prior)
        self.assertEqual(overlapping(True, 2), dict(type="rejectTrade", tradeId=1))

    def test_clock_boundary_with_in_memory_transport(self):
        for current in ("red", "blue"):
            submitted = []
            t = dict(tradeId=1, proposer="blue", accepting=[], rejected=[], counterTo=None)
            state = dict(currentPlayer=current, board={"tiles": []}, turnNumber=10,
                         trades=[t] if current == "blue" else [])

            def fake(path, payload=None):
                if path.endswith("/state"):
                    return dict(game=dict(status="finished" if submitted else "active", players=[]),
                                state=state, your_color="red")
                if path.endswith("/events?after=-1"):
                    return {"events": []}
                self.assertTrue(path.endswith("/actions"))
                submitted.append(payload["action"])
                return dict(success=True)

            proposal = {"type": "proposeTrade", "counterTo": 1 if current == "blue" else None}
            with patch.object(ladder, "Seat") as seat, patch.object(
                    ladder, "remaining", side_effect=[15.1, 11.9]) as clock:
                seat.return_value.decide.return_value = proposal
                ladder.match(fake, "local", "expert", policy=Sites)
                self.assertEqual(clock.call_count, 2 if current == "red" else 0)
                self.assertEqual(submitted, [{"type": "endTurn"} if current == "red" else proposal])
