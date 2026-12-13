import unittest
from collections import Counter

from catanatron import Color, Game
from catanatron.models.decks import starting_devcard_bank
from catanatron.models.enums import ActionRecord, ActionType as T, DEVELOPMENT_CARDS, RESOURCES
from catanatron.state_functions import (
    get_dev_cards_in_hand, get_played_dev_cards, get_player_freqdeck, player_key,
)
from experiments.midgame_world import branch_wins, sampled_game
from bots.player import BotPlayer


class MidgameWorldTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game = Game([BotPlayer(c) for c in Color], seed=13)
        while True:
            state = game.state
            hero = state.current_color()
            if (state.num_turns > 24 and any(a.action_type == T.END_TURN for a in game.playable_actions)
                    and any(get_dev_cards_in_hand(state, c) for c in state.colors if c != hero)
                    and not state.is_resolving_trade):
                break
            game.play_tick()
        cls.game = game

    def test_world_conserves_stock_and_public_counts(self):
        original = self.game.state
        hero = original.current_color()
        for seed in range(8):
            sim = sampled_game(self.game, seed)
            state = sim.state
            self.assertIsNone(sim.winning_color())
            self.assertEqual(get_player_freqdeck(original, hero), get_player_freqdeck(state, hero))
            self.assertEqual(sim.playable_actions, self.game.playable_actions)
            self.assertEqual(state.resource_freqdeck, original.resource_freqdeck)
            self.assertEqual([19] * 5, [state.resource_freqdeck[i] + sum(get_player_freqdeck(state, c)[i]
                             for c in state.colors) for i in range(5)])
            cards = Counter(state.development_listdeck)
            for c in state.colors:
                self.assertEqual(sum(get_player_freqdeck(state, c)), sum(get_player_freqdeck(original, c)))
                self.assertEqual(get_dev_cards_in_hand(original, c), get_dev_cards_in_hand(state, c))
                for card in DEVELOPMENT_CARDS:
                    cards[card] += get_dev_cards_in_hand(state, c, card) + get_played_dev_cards(state, c, card)
            self.assertEqual(cards, Counter(starting_devcard_bank()))

    def test_invariant_to_unobservable_changes_in_history_hands_and_deck(self):
        copy = self.game.copy()
        state = copy.state
        hero = state.current_color()
        for c in state.colors:
            if c == hero:
                continue
            key = player_key(state, c)
            for types in (DEVELOPMENT_CARDS, RESOURCES):
                fields = [f"{key}_{name}_IN_HAND" for name in types]
                values = [state.player_state[f] for f in fields]
                state.player_state.update(zip(fields, values[1:] + values[:1]))
            state.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] = 42
        state.development_listdeck.reverse()
        for i, record in enumerate(state.action_records):
            a = record.action
            if a.color != hero and a.action_type in (T.BUY_DEVELOPMENT_CARD, T.DISCARD_RESOURCE):
                state.action_records[i] = ActionRecord(a._replace(value="hidden"), "hidden")
            if a.color != hero and a.action_type == T.MOVE_ROBBER and a.value[1] != hero:
                state.action_records[i] = ActionRecord(a, "hidden")
        left, right = sampled_game(self.game, 51).state, sampled_game(copy, 51).state
        self.assertEqual(left.player_state, right.player_state)
        self.assertEqual(left.development_listdeck, right.development_listdeck)
        self.assertEqual(left.action_records, right.action_records)

    def test_duplicate_actions_share_future(self):
        action = next(a for a in self.game.playable_actions if a.action_type == T.END_TURN)
        before = self.game.state.player_state.copy()
        a, b = branch_wins(self.game, [action, action], 71)
        self.assertEqual(a, b)
        self.assertEqual(self.game.state.player_state, before)
