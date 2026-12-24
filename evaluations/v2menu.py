"""Opt-in OpenHex seat for comparing simultaneous prices with Auction V2 Core."""
from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionPrompt as P, ActionType as T

from .goal_v2core import Candidate as Core
from .hexbridge.agent import Seat, connected
from .hexbridge.position import color, terms


def menu(game, trades, left=()):
    """Map each distinct executable price and partner to its live wire action.

    The server checks the supplier's cards at offer or acceptance. Use the
    current snapshot for their commitment and only our own hand for payment.
    Identical prices from one seat are interchangeable because execution
    closes every offer. Prefer direct execution for those ties.
    """
    s = game.state
    hero = s.current_color()
    hand = sf.get_player_freqdeck(s, hero)
    originals = [t for t in trades if t["counterTo"] is None]
    if originals:
        decline = dict(type="cancelTrade", tradeId=originals[0]["tradeId"])
    else:
        decline = dict(type="rejectTrade", tradeId=trades[0]["tradeId"])
    choices = {Action(hero, T.CANCEL_TRADE, None): decline}

    def add(price, partner, wire):
        if partner in left or any(n > h for n, h in zip(price[:5], hand)):
            return
        action = Action(hero, T.CONFIRM_TRADE, price + (color(partner),))
        choices.setdefault(action, wire)

    for trade in originals:
        for seat in s.colors:
            name = seat.name.lower()
            if name in trade["accepting"]:
                add(terms(trade), name, dict(type="confirmTrade", tradeId=trade["tradeId"], partner=name))
    for trade in trades:
        if trade["counterTo"] is not None:
            price = terms(trade)
            add(price[5:] + price[:5], trade["proposer"], dict(type="confirmTrade", tradeId=trade["tradeId"]))
    return choices


class MenuSeat(Seat):
    """Only the active player's confirmation prompt needs the wider action list."""

    def __init__(self, board):
        super().__init__(board, "expert")
        self.policy = Core

    def decide(self, d, hero, events, *, allow_offers=True):
        if hero != d["currentPlayer"] or not d["trades"] or d.get("pendingAction"):
            return super().decide(d, hero, events, allow_offers=allow_offers)
        game = self.geometry.project(d, hero, events)
        s = game.state
        owner = color(hero)
        s.is_resolving_trade = True
        s.current_prompt = P.DECIDE_ACCEPTEES
        # Mirror Seat's blocked-junction correction. Core uses these edges
        # when checking whether a trade immediately funds a winning road.
        board = s.board
        board.buildable_edges_cache[owner] = [
            e for e in board.buildable_edges(owner) if connected(board, owner, e)
        ]
        choices = menu(game, d["trades"], d.get("leftPlayers", ()))
        # The practice engine stores only one counter per seat. Send Core
        # the full list directly, never execute a synthetic trade locally.
        game.playable_actions = list(choices)
        selected = game.playable_actions[0]
        if len(choices) > 1:
            bot = self.policy(owner)
            if not allow_offers:
                bot.limit = 0
            bot.observe_openhex(game, events)
            selected = bot.decide(game, game.playable_actions)
        if not allow_offers and selected.action_type == T.CANCEL_TRADE:
            # Trading never refreshes the deadline. A regular action closes
            # all standing trades in one request. Retain all public evidence.
            return super().decide(dict(d, trades=[]), hero, events, allow_offers=False)
        return choices[selected]
