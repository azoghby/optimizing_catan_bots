"""Keep a coherent build through a multi-card discard."""
from functools import lru_cache

from catanatron.models.enums import RESOURCES


def choose_discard(land, actions, owed):
    hand = tuple(land.hand)
    rates = tuple(2 if r in land.ports else 3 if None in land.ports else 4 for r in RESOURCES)
    scarcity = tuple(1 / (.18 + land.production[r]) for r in RESOURCES)
    # Compress each layer by retained hand, not by the order of the discards.
    # Bound unusually large hands while keeping several different build plans alive.
    frontier = {hand}
    @lru_cache(maxsize=None)
    def value(cards):
        best = 0.
        for cost, benefit in land.goals:
            if not any(cost):
                continue
            gaps = [max(0, n-h) for h,n in zip(cards,cost)]
            surplus = sum(max(0,h-n)//r for h,n,r in zip(cards,cost,rates))
            missing = sorted((weight for gap,weight in zip(gaps,scarcity) for _ in range(gap)),
                             reverse=True)
            delay = sum(missing[surplus:])
            best = max(best, benefit / (1 + .42 * delay))
        reserve = sum(w * sum(1/k for k in range(1,h+1)) for h,w in zip(cards,scarcity))
        return best + .035 * reserve

    for _ in range(owed):
        next_hands = set()
        for cards in frontier:
            for i,h in enumerate(cards):
                if h:
                    next_hands.add(cards[:i] + (h-1,) + cards[i+1:])
        frontier = sorted(next_hands, key=lambda h: (value(h), h), reverse=True)[:12]
    kept = frontier[0]
    return next(a for a in actions if kept[RESOURCES.index(a.value)] < hand[RESOURCES.index(a.value)])
