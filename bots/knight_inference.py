"""Public evidence for whether a rival holds at least one Knight."""
from math import comb

from catanatron.models.enums import ActionType as T

PLAYS = (T.PLAY_KNIGHT_CARD, T.PLAY_MONOPOLY, T.PLAY_YEAR_OF_PLENTY, T.PLAY_ROAD_BUILDING)


class KnightEvidence:
    """Track only completed, uninterrupted opportunities with an unchanged hand."""

    def __init__(self, colors):
        self.odds = dict.fromkeys(colors, 1.)
        self.shown = set()
        self.held = dict.fromkeys(colors, 0)
        self.interrupted = False
        self.blocked = 0

    def observe(self, color, kind, tile, buildings):
        if kind == T.BUY_DEVELOPMENT_CARD or kind in PLAYS:
            if kind == T.PLAY_KNIGHT_CARD:
                self.shown.add(color)
            self.held[color] += 1 if kind == T.BUY_DEVELOPMENT_CARD else -1
            # The new card cannot be used this turn. After a play, we cannot
            # identify which of the previous cards are still held either.
            self.odds[color] = 1.
            self.interrupted = True
        elif kind == T.MOVE_ROBBER:
            self.interrupted = True
        elif kind == T.ROLL and self.held[color] > 0 and tile.number:
            units = sum(buildings[n][1] for n in tile.nodes.values()
                        if n in buildings and buildings[n][0] == color)
            self.blocked = units * (6 - abs(7 - tile.number))
        elif kind == T.END_TURN:
            # With no demonstrated willingness to spend a Knight, a patient
            # player can look exactly like someone holding only points.
            if self.blocked and not self.interrupted and color in self.shown:
                # Temper self-play evidence: humans can deliberately hold a
                # Knight. Repeated skips on the same hand are correlated.
                factor = .35 if self.blocked >= 4 else .75
                self.odds[color] = max(.20, self.odds[color] * factor)
            self.blocked = 0
            self.interrupted = False


def knight_chance(knights, total, held, odds=1.):
    """Reweight the hypergeometric probability without ruling out legal hands."""
    held = min(held, total)
    absent = comb(total - knights, held)
    present = (comb(total, held) - absent) * odds
    return present / (absent + present)
