"""Auction experiment. Compare final legal prices and moves before dispatch."""
from time import monotonic

from catanatron.game import is_valid_action
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, player_num_resource_cards,
)

from bots.midgame_policy import options
from bots.practice import Normal
from bots.v20 import select
from .goal_auction import Candidate as Auction
from .goal_opposition import bid


ROUTED = (T.OFFER_TRADE, T.MARITIME_TRADE, T.END_TURN)
PURCHASES = (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUY_DEVELOPMENT_CARD, T.BUILD_ROAD)


def window(state, hero):
    """At most two opportunities, reconstructible after a fresh seat projection."""
    prior = []
    for record in reversed(state.action_records):
        action = record.action
        if action.action_type == T.END_TURN:
            break
        if action.action_type == T.ROLL:
            if action.color != hero:
                break
            if not prior:
                return 1
            # Reconsider just after the first material change. Rejections,
            # cancelled offers and unfinished payment sequences cannot trigger it.
            if (prior[0] in (T.CONFIRM_TRADE, T.BUILD_CITY, T.BUILD_SETTLEMENT)
                    and all(k in (T.OFFER_TRADE, T.CANCEL_TRADE) for k in prior[1:])):
                return 2
            break
        if action.color == hero:
            prior.append(action.action_type)
    return 0


def market_bid(bot, game, actions):
    """Exactly the supplier-conditioned price Auction can emit, or no offer."""
    state, hero = game.state, bot.color
    memory = getattr(bot, "_hand_memory", None)
    if not memory or not memory.matches(game) or bot.limit == 0:
        return None
    sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
    hand = tuple(get_player_freqdeck(state, hero))
    suppliers = memory.posterior(hand, sizes, True)[2]
    offer = bid(game, hero, suppliers, bot.style(state) == 0, rank=bot.rank, limit=bot.limit)
    if offer and is_valid_action(actions, state, offer):
        return offer
    return None


def branches(game, actions, base, routed, offer):
    """One actual price, the planned bank payment and representative purchases."""
    # The generic option generator may invent a substitute price. Never use
    # it, even if the seller can afford it. Preserve the real bank price too.
    chosen = [routed]
    if offer and offer != routed:
        chosen.append(offer)
    if base.action_type == T.MARITIME_TRADE and base != routed:
        chosen.append(base)
    representatives = {move.action_type: move for move, _ in options(game, routed)
                       if move.action_type != T.OFFER_TRADE and move in actions}
    for kind in (*PURCHASES, T.MARITIME_TRADE, T.END_TURN):
        move = representatives.get(kind)
        if move and all(existing.action_type != kind for existing in chosen):
            chosen.append(move)
    # Do not compare an offer to an empty pass when no purchase is possible.
    # Rejected offers can still be followed by other bids in the real market.
    return [(move, None) for move in chosen[:3]]


class Candidate(Auction):
    LABEL = "Auction routed decisions"
    followup = True

    def decide(self, game, playable_actions):
        self.last_search = None
        state, hero = game.state, self.color
        end = next((a for a in playable_actions if a.action_type == T.END_TURN), None)
        if (not end or state.is_initial_build_phase or state.is_resolving_trade
                or game.vps_to_win != 10 or len(state.colors) != 4):
            return super().decide(game, playable_actions)
        points = get_actual_victory_points(state, hero)
        gate = window(state, hero) if 4 <= points <= 8 else 0
        if not gate or (gate == 2 and not self.followup) or self.budget <= 0:
            return super().decide(game, playable_actions)

        # Skip Expert's pre-routing search. The ordinary heuristic still does
        # its full board analysis and updates the public hand memory.
        started = monotonic()
        base = Normal.decide(self, game, playable_actions)
        if base.action_type not in (*ROUTED, T.BUY_DEVELOPMENT_CARD, T.BUILD_ROAD):
            return base
        protected = points == 8 and base.action_type != T.BUY_DEVELOPMENT_CARD
        if base.action_type not in ROUTED and (protected or monotonic() >= started + self.budget):
            return base
        offer = market_bid(self, game, playable_actions)
        routed = base
        if base.action_type in ROUTED:
            routed = offer or (end if base.action_type == T.OFFER_TRADE else base)
        if protected or monotonic() >= started + self.budget:
            return routed
        choices = branches(game, playable_actions, base, routed, offer)
        if len(choices) < 2:
            return routed
        samples = self.compare(game, choices, started)
        best = select(samples)
        self.last_search = len(samples[0]), best
        return choices[best][0]
