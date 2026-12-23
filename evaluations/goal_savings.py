"""Compare an intended bank purchase against a public offer for the same card."""
from dataclasses import replace

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import get_player_freqdeck

from bots.bot import choose
from bots.v20_negotiation import possible
from .goal_fastsearch import Candidate as Search


def before_bank(game, move, table, memory, predict):
    """Try one exchange before spending a large stack. Keep the bank as fallback."""
    state, hero = game.state, move.color
    if (move.action_type != T.MARITIME_TRADE or not memory or not memory.matches(game)
            or table.turn_color != hero or table.free_roads or table.followup_offer
            or table.confirmed_offer or table.target_points != 10 or len(table.seats) != 4
            or table.own_points >= 7):
        return
    payment = [r for r in move.value[:-1] if r is not None]
    if len(payment) < 3 or len(set(payment)) != 1:
        return
    for record in reversed(state.action_records):
        a = record.action
        if a.action_type in (T.ROLL, T.END_TURN):
            break
        if a.color == hero and a.action_type == T.OFFER_TRADE:
            return
    hand = tuple(get_player_freqdeck(state, hero))
    want = RESOURCES.index(move.value[-1])
    give = RESOURCES.index(payment[0])
    ask = tuple(int(i == want) for i in range(5))
    if not possible(state, hero, hand, ask):
        return
    worlds = memory.posterior(hand, {s.color:s.hand_size for s in table.seats}, True)[2]
    seats = tuple(replace(s, hand_worlds=worlds.get(s.color, ())) for s in table.seats)
    table = replace(table, seats=seats)
    cancel = Action(hero, T.CANCEL_TRADE, None)
    offers = []
    for n in range(1, len(payment)-1):
        pay = tuple(n * int(i == give) for i in range(5))
        terms = pay + ask
        if terms in table.recently_declined:
            continue
        candidates = []
        for seat in seats:
            samples = seat.hand_worlds
            if seat.color == hero or seat.threat >= 7 or not samples:
                continue
            supply = sum(w[want] >= 1 for w in samples) / len(samples)
            if supply >= .5:
                candidates.append(Action(hero,T.CONFIRM_TRADE,terms+(seat.color,)))
        if not candidates:
            continue
        decision = choose(hero, hand, state.board, [cancel]+candidates, True, table)
        if decision == cancel:
            continue
        # A premium must justify the extra payment through improved fill probability.
        value = predict(state, hero, terms) * (len(payment) - n)
        if value >= .2:
            offers.append((value, -n, terms))
    if offers:
        return Action(hero,T.OFFER_TRADE,max(offers)[2])


class Candidate(Search):
    def select_move(self, color, hand, board, actions, offered, table):
        if any(a.action_type == T.MARITIME_TRADE for a in actions):
            self._bank_table = table
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        self._bank_table = None
        move = super().decide(game, playable_actions)
        if move.action_type != T.MARITIME_TRADE or not self._bank_table:
            return move
        from .goal_response import score
        bid = before_bank(game, move, self._bank_table, getattr(self, "_hand_memory", None), score)
        return bid if bid and is_valid_action(playable_actions, game.state, bid) else move
