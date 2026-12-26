"""First-offer experiment. Ask a proven supplier for a spare project input."""
from collections import Counter, defaultdict

from catanatron import state_functions as sf

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD, SETTLEMENT
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_opposition import history
from .goal_rfund import costly
from .goal_v3price import eligible, observe, size
from .hexbridge.position import bundle


def update(cards, event, orders):
    """Public lower bounds. Ignore hidden theft receipts and dev identities."""
    k = event['type']
    if k == 'setupResourcesGranted':
        cards[event['player']].update(event['resources'])
    elif k == 'resourcesProduced':
        for c, receipt in event['production'].items():
            cards[c].update(receipt)
    elif k == 'tradeProposed':
        orders[event['tradeId']] = event
    observe(cards, event, orders)


def spare(stock, ask):
    """One seat must supply the whole price and keep a copy of the extra type."""
    if not all(a >= b for a,b in zip(stock,ask)):
        return set()
    return {i for i,n in enumerate(ask) if n and stock[i] > n}


def costs(state, hero):
    pieces = Counter(kind for c,kind in state.board.buildings.values() if c == hero)
    if pieces['SETTLEMENT'] and pieces['CITY'] < 4:
        yield CITY
    if pieces['SETTLEMENT'] < 5 and state.board.buildable_node_ids(hero):
        yield SETTLEMENT
    if state.development_listdeck:
        yield DEVELOPMENT
    if sum(c == hero for c in state.board.roads.values()) < 30 and state.board.buildable_edges(hero):
        yield ROAD


def upgrade(hand, old, new, menu, prices, bank, stocks):
    """Keep one requested card. Its companion must directly complete a purchase."""
    if old[:5] != new[:5] or size(new) != (1,2):
        return False
    ask = new[5:]
    added = [i for i,n in enumerate(ask) if n > old[5+i]]
    if len(added) != 1 or ask[added[0]] != old[5+added[0]] + 1:
        return False
    i = added[0]
    if not any(i in spare(stock, ask) for stock in stocks):
        return False
    before, after = [exchange(hand, price[:5], price[5:]) for price in (old,new)]
    if any(not shortage(before,c,prices,bank) and shortage(after,c,prices,bank) for c in menu):
        return False
    return any(after[i] == c[i] and before[i] < c[i] and hand[i] < c[i]
               and all(h >= n for h,n in zip(after,c)) for c in menu)


class Candidate(Frozen):
    LABEL = 'Auction V3 supplier surplus'

    def rank(self, state, hero, choices):
        old = super().rank(state,hero,choices)
        if (not old or size(old) not in ((1,1),(1,2)) or len(state.colors) != 4
                or history(state,hero) or sf.get_actual_victory_points(state,hero) >= 6
                or any(not eligible(state,c) for c in state.colors if c != hero)):
            return old
        messages = getattr(self,'_messages',())
        if not messages:
            return old
        cards, orders = defaultdict(Counter), {}
        for event in messages:
            update(cards,event,orders)
        stocks = [bundle(cards[c.name.lower()]) for c in state.colors if c != hero]
        if size(old) == (1,2) and any(spare(stock,old[5:]) for stock in stocks):
            return old
        hand = tuple(sf.get_player_freqdeck(state,hero))
        menu = tuple(costs(state,hero))
        prices = rates(state.board,hero)
        cap = self.limit if self.limit is not None else 12
        for _, new in sorted(choices,reverse=True)[:cap]:
            if (upgrade(hand,old,new,menu,prices,state.resource_freqdeck,stocks)
                    and not costly(state,hero,hand,new[:5],new[5:])):
                return new
        return old
