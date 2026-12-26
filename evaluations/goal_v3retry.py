"""Skip strictly worse follow-up prices after unanimous explicit rejection."""
from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import history
from .hexbridge.position import terms


def failures(events, actor, rivals):
    """Closed, rejected originals since the last possible inventory update.

    Any reply indicating willingness, even to an unrelated offer, can reveal
    stock. Reset on those, on every non-negotiation event and at turn boundaries.
    """
    segment = []
    for event in reversed(events):
        kind = event['type']
        if kind == 'tradeProposed':
            if event.get('counterTo') is not None or event['player'] != actor:
                break
        elif kind not in ('tradeCancelled', 'tradeRejected'):
            break
        segment.append(event)
    attempts, closed = {}, set()
    for event in reversed(segment):
        tid, kind = event['tradeId'], event['type']
        if kind == 'tradeProposed':
            attempts[tid] = (terms(event), set())
        elif tid in attempts and tid not in closed:
            price, rejected = attempts[tid]
            if kind == 'tradeRejected':
                rejected.add(event['player'])
            else:
                closed.add(tid)
                if (event['player'] == actor and event.get('reason') == 'allRejected'
                        and rivals and rejected == rivals):
                    yield price


def dominated(new, old):
    """Each supplier gives at least as much and gets at most as much."""
    return (tuple(new) != tuple(old) and all(n <= o for n, o in zip(new[:5], old[:5]))
            and all(n >= o for n, o in zip(new[5:], old[5:])))


class Candidate(Champion):
    LABEL = 'Auction V3 unanimous rejection'

    def rank(self, state, hero, choices):
        seen = history(state, hero)
        if seen and len(state.colors) == 4:
            rivals = {c.name.lower() for c in state.colors if c != hero}
            refused = seen.intersection(failures(getattr(self, '_messages', ()), hero.name.lower(), rivals))
            if refused:
                # Preserve the city guard's original shortlist and remaining cap.
                cap = self.limit if self.limit is not None else 12
                shortlist = sorted(choices, reverse=True)[:max(0, cap - len(seen))]
                choices = [(gain, new) for gain, new in shortlist
                           if not any(dominated(new, old) for old in refused)]
        return super().rank(state, hero, choices)
