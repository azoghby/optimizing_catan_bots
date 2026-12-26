"""Anonymous response and execution forecasting from completed public turns."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from .hexbridge.position import terms

ACTIONS = ('accept', 'counter', 'reject')


def price(bundle):
    size = sum(bundle[:5]), sum(bundle[5:])
    return size if size in ((1, 1), (1, 2), (2, 1), (3, 2)) else (0, 0)


def bucket(offer, action, quote):
    if action == 'accept':
        return action, price(offer)
    # Counter is from the supplier's perspective. Advancing the exact
    # requested bundle differs from substituting cards or reducing quantity.
    return action, price(quote), quote[:5] == offer[5:]


@dataclass(frozen=True)
class Response:
    actor: str
    supplier: str
    original: tuple
    action: str
    quote: tuple
    closed: bool | None
    tid: int
    explicitly_rejected: bool


def turns(events):
    """Make only already-finished turns available for updates."""
    current = []
    for event in events:
        if event['type'] in ('turnEnded', 'gameWon'):
            if current:
                yield current
            current = []
        else:
            current.append(event)


def responses(turn, seats):
    """First explicit reply per seat and original. No reply is a separate outcome."""
    offers, first, closed, rejected = {}, {}, {}, set()
    for event in turn:
        kind, tid, who = event['type'], event.get('tradeId'), event.get('player')
        if kind == 'tradeProposed':
            parent = event.get('counterTo')
            if parent is None:
                offers[tid] = (who, terms(event))
            elif parent in offers:
                first.setdefault((parent, who), ('counter', terms(event), tid))
        elif kind in ('tradeAccepted', 'tradeRejected'):
            if tid in offers:
                action = 'accept' if kind == 'tradeAccepted' else 'reject'
                first.setdefault((tid, who), (action, (), tid))
            elif kind == 'tradeRejected':
                rejected.add(tid)
        elif kind == 'tradeExecuted':
            closed[tid] = {who, event['partner']}
        elif kind == 'tradeCancelled':
            closed[tid] = set()
    for tid, (actor, original) in offers.items():
        for seat in seats:
            if actor == seat:
                continue
            action, quote, selected = first.get((tid, seat), ('silence', (), tid))
            result = (seat in closed[selected] if selected in closed
                      and action in ('accept', 'counter') else None)
            yield Response(actor, seat, original, action, quote, result, tid, selected in rejected)


class Evidence:
    """A population model or one game's lagged seat-specific counts."""

    def __init__(self, pooled=False):
        self.pooled = pooled
        self.reply = defaultdict(Counter)
        self.close = defaultdict(Counter)

    def observe(self, row):
        if row.action == 'silence':
            return
        self.reply[None if self.pooled else row.supplier, price(row.original)][row.action] += 1
        if row.closed is not None:
            group = bucket(row.original, row.action, row.quote)
            self.close[None if self.pooled else row.actor, group][row.closed] += 1


def forecast(population, history, actor, supplier, original, action=None, quote=()):
    """Predict first reply or a distinct execution conditional on the reply."""
    if action is None:
        group = price(original)
        prior, update, classes = population.reply[None, group], history.reply[supplier, group], ACTIONS
    else:
        group = bucket(original, action, quote)
        prior, update, classes = population.close[None, group], history.close[actor, group], (True, False)
    probabilities = {k: (1 + prior[k]) / (len(classes) + sum(prior.values())) for k in classes}
    return {k: (16 * p + update[k]) / (16 + sum(update.values())) for k, p in probabilities.items()}


def low_yield(population, history, actor, supplier, original, quote):
    """Probe only parity counters. Preserve premium prices and unseen cases."""
    if sum(quote[:5]) != 1 or sum(quote[5:]) != 1:
        return False
    group = bucket(original, 'counter', quote)
    if sum(history.close[actor, group].values()) < 8:
        return False
    return forecast(population, history, actor, supplier, original, 'counter', quote)[True] < .04
