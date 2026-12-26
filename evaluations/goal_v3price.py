"""Experimental bank substitution. Keep the resulting project and save two export cards."""
from collections import Counter, defaultdict

from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.endgame import rates
from bots.land_strategy import CITY, SETTLEMENT, DEVELOPMENT
from bots.v23 import exchange
from .goal_auctionv22 import Candidate as Frozen
from .goal_opposition import history
from .goal_rfund import costly
from .goal_v2threat import added_risk
from .hexbridge.position import bundle
from .hexbridge.replay import BUILD_COSTS


def observe(floors, e, quotes):
    """Conservative stock floors shared by both archives. Ignore dice and grants."""
    k, c = e['type'], e.get('player')
    if k == 'tradeProposed':
        floors[c] |= Counter(e['offering'])
    elif k == 'tradeAccepted':
        floors[c] |= Counter(quotes[e['tradeId']]['requesting'])
    elif k in ('bankTradeExecuted', 'tradeExecuted'):
        floors[c] -= Counter(e['offering'])
        floors[c] += Counter(e['requesting'])
        if k == 'tradeExecuted':
            floors[e['partner']] -= Counter(e['requesting'])
            floors[e['partner']] += Counter(e['offering'])
    elif k in BUILD_COSTS:
        floors[c] -= Counter(BUILD_COSTS[k])
    elif k == 'resourcesDiscarded':
        floors[c] -= Counter(e['resources'])
    elif k == 'resourceStolen':
        victim = floors[e['target']]
        victim -= Counter(victim.keys())
    elif k == 'monopolyPlayed':
        for rival, cards in floors.items():
            if rival != c:
                cards.pop(e['resource'], None)
    elif k == 'yearOfPlentyPlayed':
        floors[c] += Counter(e['resources'])


def size(quote):
    return sum(quote[:5]), sum(quote[5:])


def holds(cards, ask):
    return all(a >= b for a,b in zip(bundle(cards), ask))


def replacement(bank):
    """Propose a 1:1 before a 3:1 bank payment or 2:1 before 4:1."""
    paid, got = size(bank)
    if paid not in (3,4) or got != 1 or max(bank[:5]) != paid:
        return None
    return tuple(max(0, n-2) for n in bank[:5]) + bank[5:]


def known(events, target):
    floors, quotes = defaultdict(Counter), {}
    for e in events:
        if e['type'] == 'tradeProposed':
            quotes[e['tradeId']] = e
        observe(floors, e, quotes)
    return {seat for seat, cards in floors.items() if holds(cards, target)}


def purchase(state, hero, hand, offer):
    """Certify that even the more expensive legal bank route funds a new purchase."""
    pay, take = offer[:5], offer[5:]
    if sum(take) != 1 or sum(pay) not in (1, 2) or max(pay) != sum(pay):
        return False
    i, j = pay.index(max(pay)), take.index(1)
    rate = rates(state.board, hero)[i]
    if i == j or rate != pay[i]+2 or hand[i] < rate or state.resource_freqdeck[j] < 1:
        return False
    after = exchange(hand, tuple(rate if k == i else 0 for k in range(5)), take)
    pieces = Counter(kind for owner, kind in state.board.buildings.values() if owner == hero)
    costs = []
    if pieces['SETTLEMENT'] and pieces['CITY'] < 4:
        costs.append(CITY)
    if pieces['SETTLEMENT'] < 5 and state.board.buildable_node_ids(hero):
        costs.append(SETTLEMENT)
    if state.development_listdeck:
        costs.append(DEVELOPMENT)
    return any(cost[j] > hand[j] and all(h >= n for h,n in zip(after,cost)) for cost in costs)


def eligible(state, seat):
    score = sf.get_visible_victory_points(state, seat)
    return score < 6 and score + sf.get_dev_cards_in_hand(state, seat) < 8


class Candidate(Frozen):
    LABEL = 'Auction V3 bank-relative bids'

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        s, hero = game.state, self.color
        if (move.action_type not in (T.MARITIME_TRADE, T.CANCEL_TRADE)
                or game.vps_to_win != 10 or len(s.colors) != 4 or self.limit == 0
                or s.colors[s.current_turn_index] != hero or sf.get_actual_victory_points(s, hero) >= 6
                or sf.player_can_play_dev(s, hero, 'MONOPOLY')):
            return move
        hand = tuple(sf.get_player_freqdeck(s, hero))
        if move.action_type == T.MARITIME_TRADE:
            paid = Counter(x for x in move.value[:-1] if x)
            terms = replacement(tuple(paid[r] for r in RESOURCES) +
                                tuple(int(r == move.value[-1]) for r in RESOURCES))
            tried = history(s, hero)
            cap = self.limit if self.limit is not None else 12
            if (not terms or terms in tried or len(tried) >= cap
                    or not purchase(s, hero, hand, terms)):
                return move
            suppliers = known(getattr(self, '_messages', ()), terms[5:])
            if not any(c != hero and c.name.lower() in suppliers and eligible(s, c) for c in s.colors):
                return move
            offer = Action(hero, T.OFFER_TRADE, terms)
            if (is_valid_action(playable_actions, s, offer)
                    and not costly(s, hero, hand, terms[:5], terms[5:])):
                return offer
        elif s.current_trade:
            # A fresh bot is created at confirmation. Recheck the actual payment,
            # legal import and project. Never approve an unrelated counter.
            terms = tuple(s.current_trade[:10])
            if not purchase(s, hero, hand, terms) or costly(s, hero, hand, terms[:5], terms[5:]):
                return move
            options = [a for a in playable_actions if a.action_type == T.CONFIRM_TRADE
                       and a.value[:10] == terms and s.acceptees[s.colors.index(a.value[-1])]
                       and eligible(s, a.value[-1])
                       and added_risk(game, a, getattr(self, '_hand_memory', None)) < .04]
            if options:
                return min(options, key=lambda a: sf.get_visible_victory_points(s, a.value[-1]))
        return move
