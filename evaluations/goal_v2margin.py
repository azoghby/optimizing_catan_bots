"""Prefer accumulating cheap cards and buying from seats with weaker outside options."""
from collections import Counter
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck, get_visible_victory_points
from bots.v23 import exchange
from .goal_auction import Candidate as Auction
from .goal_opposition import valuation
from .goal_v2threat import posterior, wins_now


def price(gain, net, points, benefit, active):
    """We can spend first on our own turn. Cards paid away lose option value."""
    pressure = max(0, points - 4)
    return (gain + .25 * net - .015 * points - .10 * max(0, points - 6)
            - (0.09 + .085 * pressure + .09 * (not active)) * max(0, benefit))


def best_exchange(game, hero, actions, memory, active):
    s = game.state
    worlds = posterior(game, hero, memory)
    if not worlds:
        return None
    hand = tuple(get_player_freqdeck(s, hero))
    value = valuation(s, hero)
    best = next(a for a in actions if a.action_type == (T.CANCEL_TRADE if active else T.REJECT_TRADE))
    margin = .01
    for move in actions:
        if move.action_type != (T.CONFIRM_TRADE if active else T.ACCEPT_TRADE):
            continue
        if active and get_actual_victory_points(s, hero) >= 7 and wins_now(game, move):
            return move
        pay, take = move.value[:5], move.value[5:10]
        rival = move.value[-1] if active else s.colors[s.current_turn_index]
        if not active:
            pay, take = take, pay
        gain = value(exchange(hand, pay, take)) - value(hand)
        net = sum(take) - sum(pay)
        estimate = valuation(s, rival)
        mass, total = 0, 0.
        for cards, weight in Counter(map(tuple, worlds.get(rival, ()))).items():
            if all(x >= n for x, n in zip(cards, take)):
                total += weight * (estimate(exchange(cards, take, pay)) - estimate(cards))
                mass += weight
        if not mass:
            return None
        utility = price(gain, net, get_visible_victory_points(s, rival), total / mass, active)
        if utility > margin:
            best, margin = move, utility
    return best


class Candidate(Auction):
    def decide(self, game, playable_actions):
        kinds = {a.action_type for a in playable_actions}
        if T.CONFIRM_TRADE in kinds or T.ACCEPT_TRADE in kinds:
            move = best_exchange(game, self.color, playable_actions,
                                 getattr(self, '_hand_memory', None), T.CANCEL_TRADE in kinds)
            if move:
                return move
        return super().decide(game, playable_actions)
