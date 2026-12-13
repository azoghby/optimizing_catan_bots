"""Small domestic-trade positions played through the normal player interface."""
import unittest
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionRecord, ActionType as T, RESOURCES
from catanatron.serialization import web_view
from catanatron.state_functions import player_key

from bots.player import BotPlayer


def opening():
    game = Game([BotPlayer(color) for color in Color], seed=1)
    while game.state.is_initial_build_phase:
        game.execute(game.playable_actions[0])
    game.execute(Action(game.state.current_color(), T.ROLL, None))
    return game


def set_hand(game, color, counts):
    state = game.state
    for i, (resource, count) in enumerate(zip(RESOURCES, counts)):
        key = f"{player_key(state, color)}_{resource}_IN_HAND"
        state.resource_freqdeck[i] += state.player_state[key] - count
        state.player_state[key] = count
    game.playable_actions = generate_playable_actions(state)


def set_public_points(game, color, points):
    key = player_key(game.state, color)
    game.state.player_state[f"{key}_VICTORY_POINTS"] = points
    game.state.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] = points


def decide(game):
    return game.state.current_player().decide(game, game.playable_actions)


class TradeDecisions(unittest.TestCase):
    def response(self, hand, offered, requested, proposer_points=2):
        game = opening()
        proposer, responder = game.state.colors[:2]
        set_public_points(game, proposer, proposer_points)
        set_hand(game, proposer, offered)
        set_hand(game, responder, hand)
        game.execute(Action(proposer, T.OFFER_TRADE, offered + requested))
        self.assertEqual(game.state.current_color(), responder)
        self.assertIn(T.ACCEPT_TRADE, [a.action_type for a in game.playable_actions])
        return decide(game).action_type

    def test_trade_for_scarce_wheat_before_it_buys_anything(self):
        # This responder produces sheep on multiple numbers and has no wheat hex.
        action = self.response((0, 0, 3, 0, 0), (0, 0, 0, 1, 0), (0, 0, 1, 0, 0))
        self.assertEqual(action, T.ACCEPT_TRADE)

    def test_requested_premium_depends_on_partner_surplus_and_port(self):
        from bots.trade_policy import PublicSeat, TradeTable, propose

        game = opening()
        board = game.state.board
        actor, partner = game.state.colors[:2]
        hand = (1, 0, 0, 0, 0)
        # Hold the proposer's incentive fixed. Only the recipient's public
        # inventory estimate or port changes across these positions.
        def wheat_requested(count, ports, wood_in_bank=10):
            seat = PublicSeat(partner, 2, count, holdings=(0, 0, 0, count, 0))
            with patch.object(board, "get_player_port_resources", return_value=ports):
                terms = propose(hand, lambda cards: 4 * cards[3], board, actor,
                                TradeTable((seat,), actor, bank=(wood_in_bank, 10, 10, 10, 10)), 0)
            return terms[8]

        self.assertEqual(wheat_requested(2, set()), 1)
        self.assertEqual(wheat_requested(4, set()), 2)
        self.assertEqual(wheat_requested(4, {"WHEAT"}), 1)
        self.assertEqual(wheat_requested(4, {"WHEAT"}, wood_in_bank=0), 2)

    def test_mixed_offer_converts_surplus_into_a_city(self):
        action = self.response((2, 0, 3, 1, 2), (0, 0, 0, 1, 1), (1, 0, 1, 0, 0))
        self.assertEqual(action, T.ACCEPT_TRADE)

    def test_mixed_offer_that_gives_away_a_city_is_declined(self):
        action = self.response((2, 0, 3, 2, 3), (1, 0, 1, 0, 0), (0, 0, 0, 1, 1))
        self.assertEqual(action, T.REJECT_TRADE)

    def test_one_offer_per_turn_after_all_partners_decline(self):
        game = opening()
        proposer = game.state.current_color()
        set_hand(game, proposer, (0, 3, 0, 0, 2))
        first = decide(game)
        self.assertEqual(first.action_type, T.OFFER_TRADE)
        game.execute(first)
        for _ in range(3):
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        self.assertEqual(game.state.current_color(), proposer)
        self.assertNotEqual(decide(game).action_type, T.OFFER_TRADE)

    def test_visible_nine_point_proposer_changes_response(self):
        deal = ((0, 0, 3, 0, 0), (0, 0, 0, 1, 0), (0, 0, 1, 0, 0))
        self.assertEqual(self.response(*deal, proposer_points=2), T.ACCEPT_TRADE)
        self.assertEqual(self.response(*deal, proposer_points=9), T.REJECT_TRADE)

    def test_confirm_with_trailing_seat_when_two_players_accept(self):
        game = opening()
        proposer, leader, trailer, _ = game.state.colors
        set_hand(game, proposer, (0, 3, 0, 0, 2))
        for responder in (leader, trailer):
            set_hand(game, responder, (0, 0, 0, 2, 0))
        set_public_points(game, leader, 9)
        terms = (0, 1, 0, 0, 0, 0, 0, 0, 1, 0)
        game.execute(Action(proposer, T.OFFER_TRADE, terms))
        for response in (T.ACCEPT_TRADE, T.ACCEPT_TRADE, T.REJECT_TRADE):
            game.execute(next(a for a in game.playable_actions if a.action_type == response))
        confirmation = decide(game)
        self.assertEqual(confirmation.action_type, T.CONFIRM_TRADE)
        self.assertEqual(confirmation.value[-1], trailer)

    def test_no_offer_to_a_table_of_empty_hands(self):
        game = opening()
        proposer, *opponents = game.state.colors
        set_hand(game, proposer, (0, 3, 0, 0, 2))
        for opponent in opponents:
            set_hand(game, opponent, (0, 0, 0, 0, 0))
        self.assertNotEqual(decide(game).action_type, T.OFFER_TRADE)

    def test_offer_uses_public_pickups_but_not_private_card_identities(self):
        game = opening()
        observer, orange, red, white = game.state.colors
        board = game.state.board
        blocked = board.robber_coordinate
        destination = (0, 0, 0)
        board.robber_coordinate = destination

        def record(actor, kind, value, result=None):
            return ActionRecord(Action(actor, kind, value), result)

        def table_for_history(drawn, discarded, stolen):
            # On this board Orange has two settlements at the 3 sheep hex
            # and one at the 6 ore hex. Establish a known robber location.
            game.state.action_records[:] = [
                record(white, T.MOVE_ROBBER, (blocked, None)),
                record(white, T.ROLL, (1, 2), (1, 2)),  # two sheep
                record(orange, T.ROLL, (3, 3), (3, 3)),  # one ore
                record(red, T.ROLL, (2, 1), (2, 1)),  # two more sheep
                record(orange, T.BUY_DEVELOPMENT_CARD, drawn, drawn),
                record(orange, T.DISCARD_RESOURCE, discarded, discarded),
                record(red, T.MOVE_ROBBER, (destination, orange), stolen),
            ]
            with patch("bots.player.choose", return_value=None) as policy:
                decide(game)
            self.assertEqual(policy.call_args.args[0], observer)
            return policy.call_args.args[-1]

        table = table_for_history("KNIGHT", "SHEEP", "ORE")
        alternative = table_for_history("MONOPOLY", "WHEAT", "SHEEP")
        self.assertEqual(table, alternative)
        # Buying the card spends a sheep and the ore. Each unknown loss
        # weakens the evidence for the remaining sheep by one; a steal
        # does not identify a resource that could be credited to Red.
        estimates = {seat.color: seat.recent_cards for seat in table.seats}
        self.assertEqual(estimates[orange], (0, 0, 1, 0, 0))
        self.assertEqual(estimates[red], (0, 0, 2, 0, 1))

    def test_hidden_hands_and_deck_order_do_not_change_offer(self):
        game = opening()
        proposer, left, right, _ = game.state.colors
        set_hand(game, proposer, (0, 3, 0, 0, 2))
        set_hand(game, left, (0, 0, 0, 3, 0))
        set_hand(game, right, (0, 0, 3, 0, 0))
        observation = web_view(game, proposer)
        deck = game.state.development_listdeck.copy()
        original = decide(game)
        self.assertEqual(original.action_type, T.OFFER_TRADE)
        set_hand(game, left, (0, 0, 3, 0, 0))
        set_hand(game, right, (0, 0, 0, 3, 0))
        game.state.development_listdeck.reverse()
        self.assertNotEqual(game.state.development_listdeck, deck)
        self.assertEqual(web_view(game, proposer), observation)
        self.assertEqual(decide(game), original)


if __name__ == "__main__":
    unittest.main()
