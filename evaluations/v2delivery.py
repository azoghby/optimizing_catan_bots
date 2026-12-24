"""Evaluation-only composition of Sites and the local OpenHex adapter trials."""

from .goal_v2unique import Candidate as Unique
from .hexbridge.agent import Seat
from .v2departures import departure_win
from .v2memory import CachedSites, _Observer
from .v2menu import MenuSeat


class _ObservedUnique(_Observer, Unique):
    """Replace only the observation hook. Unique still checks every counter."""


class _CachedUnique(CachedSites):
    actor = _ObservedUnique
    reference = Unique


def needs_menu(d, hero, allow_offers):
    """Keep Sites' original action order when the bridge already has every price."""
    if hero != d["currentPlayer"] or not d["trades"] or d.get("pendingAction"):
        return False
    originals = [t for t in d["trades"] if t["counterTo"] is None]
    if not allow_offers or d.get("leftPlayers") or len(originals) != 1:
        return True
    original = originals[0]
    partners = set(original["accepting"])
    for trade in d["trades"]:
        if trade["counterTo"] is None:
            continue
        if trade["counterTo"] != original["tradeId"] or trade["proposer"] in partners:
            return True
        partners.add(trade["proposer"])
    return False


class LocalV2Seat(MenuSeat):
    """One sequential local game per seat. No registration or network behavior."""

    def __init__(self, board, *, cached=False, limit=None):
        super().__init__(board)
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError("Use a nonnegative integer bid limit or None")
        self.limit = limit
        self.actors = _CachedUnique() if cached else Unique
        self.policy = self._actor

    def _actor(self, color):
        bot = self.actors(color)
        bot.limit = self.limit
        return bot

    def decide(self, d, hero, events, *, allow_offers=True):
        if hero in (d.get("leftPlayers") or ()):
            return None
        win = departure_win(self.geometry, d, hero)
        if win:
            return win
        allowed = allow_offers and self.limit != 0
        if needs_menu(d, hero, allowed):
            return super().decide(d, hero, events, allow_offers=allowed)
        return Seat.decide(self, d, hero, events, allow_offers=allowed)
