"""Negotiation regressions using the same Catanatron entry points as the browser."""
import json
import unittest

from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_from_json, state_to_json, web_view
from catanatron.state_functions import get_player_freqdeck

from .test_trades import decide, opening, set_hand


ORIGINAL = (1, 0, 0, 0, 0, 0, 0, 0, 1, 0)
FIRST_COUNTER = (2, 1, 0, 0, 0, 0, 0, 1, 1, 0)
SECOND_COUNTER = (1, 1, 0, 0, 0, 0, 0, 0, 1, 1)


def table():
    game = opening()
    hands = [(3, 2, 0, 0, 0), (0, 0, 2, 2, 1), (0, 0, 1, 2, 1), (0, 0, 0, 2, 3)]
    for color, cards in zip(game.state.colors, hands):
        set_hand(game, color, cards)
    return game


def execute(game, kind, terms):
    return game.execute(Action(game.state.current_color(), kind, terms))


def select(game, kind):
    return game.execute(next(a for a in game.playable_actions if a.action_type == kind))


def confirm_choices(game):
    return {a.value[-1]: a for a in game.playable_actions if a.action_type == T.CONFIRM_TRADE}


def restore(game, legacy=False):
    document = json.loads(json.dumps(state_to_json(game)))
    if legacy:
        document.pop("counteroffers")
    return state_from_json(document, game.state.players)


class CounterOffers(unittest.TestCase):
    def test_multiple_responses_survive_reload_and_selected_terms_clear(self):
        game = table()
        proposer, first, second, third = game.state.colors
        hands = {c: get_player_freqdeck(game.state, c) for c in game.state.colors}
        bank = game.state.resource_freqdeck.copy()
        execute(game, T.OFFER_TRADE, ORIGINAL)
        execute(game, T.COUNTER_TRADE, FIRST_COUNTER)
        game = restore(game)
        execute(game, T.COUNTER_TRADE, SECOND_COUNTER)
        select(game, T.ACCEPT_TRADE)
        game = restore(game)
        choices = confirm_choices(game)
        self.assertEqual(set(choices), {first, second, third})
        self.assertEqual(choices[first].value[:10], FIRST_COUNTER)
        self.assertEqual(choices[second].value[:10], SECOND_COUNTER)
        self.assertEqual(choices[third].value[:10], ORIGINAL)
        game.execute(choices[first])
        self.assertEqual(get_player_freqdeck(game.state, proposer), [1, 1, 1, 1, 0])
        self.assertEqual(get_player_freqdeck(game.state, first), [2, 1, 1, 1, 1])
        for unselected in (second, third):
            self.assertEqual(get_player_freqdeck(game.state, unselected), hands[unselected])
        self.assertEqual(game.state.resource_freqdeck, bank)
        self.assertEqual(game.state.current_color(), proposer)
        self.assertFalse(game.state.is_resolving_trade)
        with self.assertRaises(ValueError):
            game.execute(choices[first])

    def test_counter_validation_and_one_response_per_partner(self):
        game = table()
        _, first, second, _ = game.state.colors
        with self.assertRaises(ValueError):
            execute(game, T.COUNTER_TRADE, FIRST_COUNTER)
        execute(game, T.OFFER_TRADE, ORIGINAL)
        invalid = (
            ORIGINAL,  # unchanged terms
            FIRST_COUNTER[:-1],
            (1, 0, 0, 0, 0, 0, 0, 0, 0, 0),  # gift
            (1, 0, 0, 0, 0, 1, 0, 0, 1, 0),  # same resource both ways
            (1, -1, 0, 0, 0, 0, 0, 0, 1, 0),
            (1, 0, 0, 0, 0, 0, 0, 0, 0.5, 0),
            (1, 0, 0, 0, 0, 0, 0, 0, 3, 0),  # responder owns two wheat
        )
        for terms in invalid:
            with self.subTest(terms=terms), self.assertRaises(ValueError):
                execute(game, T.COUNTER_TRADE, terms)
        with self.assertRaises(ValueError):
            game.execute(Action(second, T.COUNTER_TRADE, SECOND_COUNTER))
        execute(game, T.COUNTER_TRADE, FIRST_COUNTER)
        with self.assertRaises(ValueError):
            game.execute(Action(first, T.COUNTER_TRADE, FIRST_COUNTER))
        self.assertEqual(game.state.current_color(), second)

    def test_unpayable_counter_is_filtered_only_at_confirmation(self):
        game = table()
        _, _, second, _ = game.state.colors
        execute(game, T.OFFER_TRADE, ORIGINAL)
        # First responder cannot see how many brick the proposer has.
        execute(game, T.COUNTER_TRADE, (0, 4, 0, 0, 0, 0, 0, 0, 1, 0))
        execute(game, T.COUNTER_TRADE, SECOND_COUNTER)
        select(game, T.REJECT_TRADE)
        self.assertEqual(set(confirm_choices(game)), {second})
        select(game, T.CANCEL_TRADE)
        self.assertFalse(game.state.is_resolving_trade)

    def test_spectating_a_partner_decision_hides_its_legal_replies(self):
        game = table()
        proposer, first, _, _ = game.state.colors
        execute(game, T.OFFER_TRADE, ORIGINAL)
        self.assertTrue(web_view(game, first)["current_playable_actions"])
        self.assertFalse(web_view(game, proposer)["current_playable_actions"])
        execute(game, T.COUNTER_TRADE, FIRST_COUNTER)
        select(game, T.REJECT_TRADE)
        select(game, T.REJECT_TRADE)
        self.assertTrue(web_view(game, proposer)["current_playable_actions"])
        self.assertFalse(web_view(game, first)["current_playable_actions"])

    def test_proposer_selects_the_more_valuable_amendment(self):
        game = table()
        proposer, first, second, _ = game.state.colors
        set_hand(game, proposer, (2, 0, 1, 1, 2))
        execute(game, T.OFFER_TRADE, ORIGINAL)
        # Same price, same partner scores. Only the second deal completes a city.
        execute(game, T.COUNTER_TRADE, (1, 0, 0, 0, 0, 0, 0, 1, 0, 0))
        execute(game, T.COUNTER_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 1, 1))
        select(game, T.REJECT_TRADE)
        self.assertEqual(set(confirm_choices(game)), {first, second})
        choice = decide(game)
        self.assertEqual(choice.action_type, T.CONFIRM_TRADE)
        self.assertEqual(choice.value[-1], second)

    def test_legacy_pending_trade_restores_as_original_acceptance(self):
        game = table()
        execute(game, T.OFFER_TRADE, ORIGINAL)
        select(game, T.ACCEPT_TRADE)
        game = restore(game, legacy=True)
        select(game, T.REJECT_TRADE)
        select(game, T.REJECT_TRADE)
        first = game.state.colors[1]
        self.assertEqual(confirm_choices(game)[first].value[:10], ORIGINAL)

    def test_bot_substitutes_a_surplus_it_can_pay_and_ignores_hidden_cards(self):
        game = table()
        proposer, responder, third, fourth = game.state.colors
        # Orange has sheep production, no wheat, and cannot pay the requested ore.
        set_hand(game, proposer, (1, 2, 0, 2, 0))
        set_hand(game, responder, (0, 0, 3, 0, 0))
        original = (0, 0, 0, 1, 0, 0, 0, 0, 0, 1)
        execute(game, T.OFFER_TRADE, original)
        self.assertFalse(any(a.action_type == T.ACCEPT_TRADE for a in game.playable_actions))
        decision = decide(game)
        self.assertEqual(decision.action_type, T.COUNTER_TRADE)
        self.assertEqual(decision.value, (0, 0, 0, 1, 0, 0, 0, 1, 0, 0))

        # Swap unseen cards between two other players, keeping public totals
        # and the bank fixed. No response may depend on the real allocation.
        left = get_player_freqdeck(game.state, third)
        right = get_player_freqdeck(game.state, fourth)
        left[2] -= 1
        left[4] += 1
        right[2] += 1
        right[4] -= 1
        set_hand(game, third, left)
        set_hand(game, fourth, right)
        self.assertEqual(decide(game), decision)
        game.execute(decision)
        self.assertEqual(game.state.current_color(), third)

    def test_bot_cancels_counter_that_gives_away_a_city(self):
        game = table()
        proposer = game.state.current_color()
        set_hand(game, proposer, (1, 1, 0, 2, 3))
        execute(game, T.OFFER_TRADE, ORIGINAL)
        execute(game, T.COUNTER_TRADE, (0, 0, 0, 2, 3, 0, 0, 1, 0, 0))
        select(game, T.REJECT_TRADE)
        select(game, T.REJECT_TRADE)
        self.assertTrue(confirm_choices(game))
        self.assertEqual(decide(game).action_type, T.CANCEL_TRADE)


if __name__ == "__main__":
    unittest.main()
