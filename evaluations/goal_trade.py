"""Try one even exchange that funds a purchase before passing or asking a premium."""

from dataclasses import replace

from catanatron.game import is_valid_action
from catanatron.models.decks import starting_resource_bank
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck

from bots.bot import choose
from bots.endgame import rates
from bots.land_strategy import ROAD
from bots.practice import Expert
from bots.trade_policy import _partner_estimates
from bots.v20_5 import PlanningBoard
from bots.v23 import reviewer, routes, shortage


SINGLES = tuple(tuple(int(i == j) for j in range(5)) for i in range(5))


def reconcile_supply(hero, hand, table):
    """Fit public hand sizes and resource totals while retaining relative evidence."""
    stock = tuple(t - b - h for t, b, h in zip(starting_resource_bank(), table.bank, hand))
    rivals = [s for s in table.seats if s.color != hero and s.hand_size]
    total = sum(s.hand_size for s in rivals)
    if (not total or len(stock) != 5 or sum(stock) != total or min(stock) < 0
            or any(len(s.holdings) != 5 for s in rivals)):
        return table
    # A weak prior keeps the estimate recoverable after an unobserved discard.
    rows = {s.color: [.95 * n + .05 * s.hand_size * t / total
                      for n, t in zip(s.holdings, stock)] for s in rivals}
    for _ in range(6):
        for i, target in enumerate(stock):
            factor = target / sum(row[i] for row in rows.values()) if target else 0.
            for row in rows.values():
                row[i] *= factor
        for seat in rivals:
            row = rows[seat.color]
            factor = seat.hand_size / sum(row)
            rows[seat.color] = [x * factor for x in row]
    return replace(table, seats=tuple(
        replace(s, holdings=tuple(rows[s.color])) if s.color in rows else s
        for s in table.seats
    ))


def targeted_offer(board, hero, hand, table, deck, memory, previous):
    """Compare legal projects, then check if we would actually confirm the swap."""
    if sum(hand) < 2 or table.confirmed_offer or table.followup_offer:
        return None
    own = next(s for s in table.seats if s.color == hero)
    prices = rates(board, hero)
    projects = [
        (cost, value, score)
        for cost, value, score, _ in routes(board, own, deck, table.target_points)
        if cost != ROAD and sum(cost) <= sum(hand) + 1
    ]
    if not projects:
        return None

    def ready(cards):
        return max(
            ((points, value) for cost, value, points in projects
             if shortage(cards, cost, prices, table.bank) == 0),
            default=(0, 0.),
        )

    before = ready(hand)
    if before[0]:
        return None
    remaining = table.target_points - table.own_points
    if previous.action_type == T.OFFER_TRADE:
        # A more ambitious ask may be the only way to win this turn.
        original = tuple(h - p + r for h, p, r in zip(hand, previous.value[:5], previous.value[5:]))
        if ready(original)[0] >= remaining:
            return None

    partners = _partner_estimates(board, hero, reconcile_supply(hero, hand, table), hand)
    if not partners:
        return None
    review = reviewer(board, table, hero, hand, deck, memory)
    offers = []
    for give, pay in enumerate(SINGLES):
        if not hand[give]:
            continue
        for want, receive in enumerate(SINGLES):
            terms = pay + receive
            if give == want or terms in table.recently_declined:
                continue
            after = tuple(h - p + r for h, p, r in zip(hand, pay, receive))
            points, value = ready(after)
            if (points, value) <= before:
                continue
            # Model the likely supplier. A known request is evidence for
            # accepting a swap, while financing a leader cuts its value.
            for partner in partners:
                seat = partner.seat
                supply = min(1., partner.holdings[want])
                if supply <= 0:
                    continue
                willing, unwilling = seat.trade_responses
                interest = (3 + willing) / (6 + willing + unwilling)
                if memory:
                    interest *= memory.preferences[seat.color].factor(pay, receive)
                balance = partner.balance((give,), (want,))
                chance = supply * min(1., interest * balance)
                if points >= remaining:
                    gain = 3.
                else:
                    gain = value - before[1] - review(seat.color, pay, receive)
                    gain -= table.trade_risk(seat.color, pay, receive)
                rating = chance * gain
                if rating >= .1:
                    offers.append((points, rating, terms, seat.color))

    cancel = Action(hero, T.CANCEL_TRADE, None)
    for _, _, terms, partner in sorted(offers, key=lambda item: item[:2], reverse=True)[:5]:
        confirm = Action(hero, T.CONFIRM_TRADE, terms + (partner,))
        if choose(hero, hand, board, [cancel, confirm], True, table) == confirm:
            return Action(hero, T.OFFER_TRADE, terms)
    return None


class Candidate(Expert):
    """Leave incoming offers, executable deals and all build moves unchanged."""

    def select_move(self, color, hand, board, actions, offered, table):
        if not offered and any(a.action_type == T.END_TURN for a in actions):
            self._offer_context = table
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        self._offer_context = None
        move = super().decide(game, playable_actions)
        table, self._offer_context = self._offer_context, None
        if table is None or len(table.seats) != 4 or table.target_points != 10:
            return move
        if move.action_type != T.END_TURN and not (
            move.action_type == T.OFFER_TRADE and sum(move.value[5:]) > sum(move.value[:5])
        ):
            return move

        state = game.state
        hand = tuple(get_player_freqdeck(state, self.color))
        if sum(hand) < 2:
            return move
        memory = getattr(self, "_hand_memory", None)
        if memory is not None and not memory.matches(game):
            memory = None
        if memory is not None:
            # Match the public-hand estimates used at confirmation.
            sizes = {s.color: s.hand_size for s in table.seats}
            worlds = memory.posterior(hand, sizes, True)[2]
            table = replace(table, seats=tuple(
                replace(s, hand_worlds=worlds.get(s.color, ())) for s in table.seats
            ))
        offer = targeted_offer(PlanningBoard.snapshot(state.board), self.color, hand, table,
                               bool(state.development_listdeck), memory, move)
        return offer if offer and is_valid_action(playable_actions, state, offer) else move
