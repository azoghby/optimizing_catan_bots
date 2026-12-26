"""Check the interaction of the two cooperative hooks on synthetic positions."""
import unittest
from unittest.mock import Mock, patch

from catanatron.models.enums import Action, ActionType as T

from evaluations import goal_v3trade as trade
from evaluations.goal_auctionv22 import Candidate as Frozen
from evaluations.goal_v3deal import Candidate, Trade, Market
from evaluations.v3_memory import support
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position
from tests.test_v3market import HISTORY, PREMIUM, WORLDS
from tests.test_v3retry import BRICK, REFUSED, SHEEP


class SelectiveDeals(unittest.TestCase):
    def test_one_shared_observer(self):
        self.assertTrue(support(Candidate))
        self.assertIs(Candidate.decide, Trade.decide)
        self.assertIs(Candidate.rank, Market.rank)
        self.assertEqual(Candidate.__mro__.count(Frozen), 1)

    def test_reprice_unless_a_plausible_supplier_accepted_before(self):
        game = opening()
        hero = game.state.current_color()
        set_hand(game, hero, SHEEP)
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, None)
        bot = Candidate(hero)
        bot._messages = REFUSED
        bot._hand_memory = Mock(worlds=[{}], index=len(game.state.action_records))
        bot._hand_memory.posterior.return_value = (None, None, WORLDS)
        menu = [(1., PREMIUM), (.85, SHEEP + BRICK)]
        self.assertEqual(Frozen(hero).rank(game.state, hero, menu), PREMIUM)
        self.assertEqual(bot.rank(game.state, hero, menu), SHEEP + BRICK)
        bot._messages = HISTORY + REFUSED
        self.assertEqual(bot.rank(game.state, hero, menu), PREMIUM)

    def test_veto_city_funding_independent_of_hidden_distribution(self):
        game = opening()
        rival, hero, extra, _ = game.state.colors
        ore = (0, 0, 0, 0, 1)
        wood = (2, 0, 0, 0, 0)
        set_public_points(game, rival, 8)
        set_hand(game, hero, ore)
        accept = Action(hero, T.ACCEPT_TRADE, wood + ore)
        reject = Action(hero, T.REJECT_TRADE, None)
        # Preserve bank, public totals and inferred worlds across a private swap.
        possible = (2, 0, 0, 2, 2)
        with patch.object(Frozen, 'decide', return_value=accept), patch.object(
                trade, 'posterior', return_value={rival: [possible]}):
            for cards, spare in ((possible, SHEEP), ((2, 0, 1, 2, 1), ore)):
                set_hand(game, rival, cards)
                set_hand(game, extra, spare)
                self.assertEqual(Candidate(hero).decide(game, [accept, reject]), reject)

    def test_proven_road_line_survives_both_hooks(self):
        game, hero, supplier = road_position()
        bot = Candidate(hero)
        bot.observe_openhex(game, [dict(type='resourcesProduced', production={
            hero.name.lower(): {'sheep': 1, 'brick': 1}, supplier.name.lower(): {'wood': 1}
        })])
        with patch.object(Market, 'rank', side_effect=AssertionError('repriced proof')):
            offer = bot.decide(game, game.playable_actions)
            self.assertEqual(offer, Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
            game.execute(offer)
            answer(game, supplier)
            with patch.object(trade, 'margin', return_value=1.) as risk:
                confirm = Candidate(hero).decide(game, game.playable_actions)
                risk.assert_called_once()
                self.assertEqual(confirm.action_type, T.CONFIRM_TRADE)
            game.execute(confirm)
            road = Candidate(hero).decide(game, game.playable_actions)
            self.assertEqual(road.action_type, T.BUILD_ROAD)
            game.execute(road)
            self.assertEqual(game.winning_color(), hero)
