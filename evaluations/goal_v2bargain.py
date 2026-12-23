"""Selective off-turn bargaining for the automated four-player market."""
from collections import Counter
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck, get_visible_victory_points

from bots.v23 import exchange
from .goal_auction import Candidate as Auction
from .goal_opposition import bundles, valuation
from .goal_v2threat import added_risk, posterior


def allowance(events, hero, partner):
    """Count distinct attempts per active turn. Censor offers still pending.

    An executed counter indicates willingness to negotiate. A counter losing
    to another supplier is a missed opportunity, not evidence of inability.
    """
    ours, theirs = hero.name.lower(), partner.name.lower()
    originals, counters, executed, closed = set(), {}, set(), set()
    seen = set()
    for e in events:
        kind, actor, tid = e['type'], e.get('player'), e.get('tradeId')
        if kind == 'tradeProposed':
            if actor == theirs and e.get('counterTo') is None:
                originals.add(tid)
            if actor == ours and e.get('counterTo') in originals:
                counters[tid] = e['counterTo']
                seen.add(tid)
        elif kind == 'tradeExecuted' and tid in counters:
            executed.add(tid)
        elif kind in ('tradeRejected', 'tradeCancelled') and tid in counters:
            closed.add(tid)
        elif kind == 'turnEnded':
            seen.clear()
    # A weak prior allows discovery. Keep the extra traffic bounded.
    rate = (1 + len(executed)) / (4 + len(executed | closed))
    return max(0, (2 if rate >= .20 else 1 if rate >= .10 else 0) - len(seen))


def revised(game, hero, memory):
    state = game.state
    rival = state.colors[state.current_turn_index]
    hand = tuple(get_player_freqdeck(state, hero))
    desired = state.current_trade[5:10]
    payments = [x for x in bundles(hand, 1) if any(a*b for a,b in zip(x, desired))]
    if not payments:
        return
    blocked = {tuple(state.current_trade[:10])}
    for record in reversed(state.action_records):
        a = record.action
        if a.action_type == T.END_TURN:
            break
        if a.action_type in (T.COUNTER_TRADE, T.OFFER_TRADE) and a.color in (hero, rival):
            blocked.add(tuple(a.value[:10]))
    samples = Counter(map(tuple, posterior(game, hero, memory).get(rival, ())))
    if not samples:
        return
    mine, other = valuation(state, hero), valuation(state, rival)
    points = get_visible_victory_points(state, rival)
    offers = Counter()
    for cards, weight in samples.items():
        for n in (1, 2):
            for ask in bundles(cards, n):
                for give in payments:
                    if ask + give in blocked or any(x*y for x,y in zip(ask, give)):
                        continue
                    gain = mine(exchange(hand, give, ask)) - mine(hand)
                    if gain <= .11 + .09 * max(0, points - 5):
                        continue
                    benefit = other(exchange(cards, ask, give)) - other(cards)
                    if benefit <= .005:
                        continue
                    surplus = gain - (.12 + .12 * max(0, points - 4)) * benefit
                    if surplus > .05:
                        offers[ask + give] += weight * surplus
    for terms, score in offers.most_common():
        if score < .05 * sum(samples.values()):
            break
        move = Action(hero, T.COUNTER_TRADE, terms)
        if added_risk(game, move, memory) < .06:
            return move


class Candidate(Auction):
    def observe_openhex(self, game, events):
        super().observe_openhex(game, events)
        self._messages = events

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type != T.REJECT_TRADE or self.limit == 0:
            return move
        state = game.state
        rival = state.colors[state.current_turn_index]
        if allowance(getattr(self, '_messages', ()), self.color, rival):
            counter = revised(game, self.color, getattr(self, '_hand_memory', None))
            if counter and is_valid_action(playable_actions, state, counter):
                return counter
        return move
