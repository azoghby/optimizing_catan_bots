"""Experimental pricing of repeated trades with the same active player."""

from collections import Counter
from functools import lru_cache

from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.practice import Expert
from bots.v20_5 import PlanningBoard
from bots.v23 import ReviewedTable, exchange, routes, shortage


def transfers(records, active, hero):
    """Net cards sent to the active seat since its last non-negotiation action."""
    net = [0] * 5
    for record in reversed(records):
        action = record.action
        if action.action_type == T.CONFIRM_TRADE:
            if action.color != active:
                break
            if action.value[-1] == hero:
                for i in range(5):
                    net[i] += action.value[i + 5] - action.value[i]
        elif action.action_type not in (T.OFFER_TRADE, T.ACCEPT_TRADE, T.COUNTER_TRADE,
                                        T.REJECT_TRADE, T.CANCEL_TRADE):
            break
    return tuple(net)


def purchase(board, seat, table, deck):
    choices = list(routes(board, seat, deck, table.target_points))
    ratios = rates(board, seat.color)

    @lru_cache(None)
    def score(hand):
        return max(
            (value for cost, value, _, _ in choices
             if sum(hand) >= sum(cost) and not shortage(hand, cost, ratios, table.bank)),
            default=0.,
        )

    return score


def sequence_cost(board, hero, hand, table, net, samples, deck, competing):
    """Charge for the incremental unlock, relative to what the whole series bought us."""
    active = table.turn_color
    seats = {s.color: s for s in table.seats}
    ours = purchase(board, seats[hero], table, deck)
    theirs = purchase(board, seats[active], table, deck)
    hand = tuple(hand)
    initial = tuple(h + n for h, n in zip(hand, net))
    worlds = Counter(samples)
    pressure = table.leader_pressure(active)

    @lru_cache(None)
    def review(partner, give, receive):
        if partner != active or not any(n > 0 and g for n, g in zip(net, give)):
            return 0.
        after = exchange(hand, give, receive)
        # Don't discourage a trade which funds our own point or paid route.
        if ours(after) > ours(hand) and ours(after) >= 1:
            return 0.
        own_series = max(0., ours(after) - ours(initial))
        own_gain = max(0., ours(after) - ours(hand))
        weight = risk = 0.
        for cards, n in worlds.items():
            origin = tuple(h - g for h, g in zip(cards, net))
            final = exchange(cards, receive, give)
            if min(origin) < 0 or min(final) < 0:
                continue
            weight += n
            # No penalty for a plan the active seat could already pay for,
            # including by importing the missing card at a port.
            progress = max(0., theirs(final) - max(theirs(cards), theirs(origin)))
            if not progress:
                continue
            total = max(0., theirs(final) - theirs(origin))
            relative = max(0., total - own_series)
            risk += n * max(0., .65 * progress + .45 * relative - own_gain)
        # An existing acceptance can still lead to the same build if we
        # decline. It does not imply that a new counterprice would clear.
        competition = .25 if receive + give == competing else 1.
        return competition * (1.15 + pressure) * risk / max(1, weight)

    return review


class Candidate(Expert):
    def decide(self, game, playable_actions):
        self._negotiation = None
        if any(a.action_type == T.REJECT_TRADE for a in playable_actions):
            state = game.state
            net = transfers(state.action_records, state.colors[state.current_turn_index], self.color)
            if max(net) > 0:
                competing = tuple(state.current_trade[:10]) if any(state.acceptees) else ()
                self._negotiation = net, bool(state.development_listdeck), competing
        try:
            return super().decide(game, playable_actions)
        finally:
            self._negotiation = None

    def select_move(self, color, hand, board, actions, offered, table):
        if self._negotiation:
            net, deck, competing = self._negotiation
            memory = getattr(self, "_hand_memory", None)
            samples = next(s.hand_worlds for s in table.seats if s.color == table.turn_color)
            if not samples and memory:
                sizes = {s.color: s.hand_size for s in table.seats}
                samples = memory.posterior(hand, sizes, True)[2].get(table.turn_color, ())
            if samples:
                review = sequence_cost(PlanningBoard.snapshot(board), color, hand, table,
                                       net, samples, deck, competing)
                table = ReviewedTable(**vars(table), review=review)
        return super().select_move(color, hand, board, actions, offered, table)
