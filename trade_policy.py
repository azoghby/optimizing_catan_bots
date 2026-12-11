"""Domestic trade decisions using own cards and the public table."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations_with_replacement

from catanatron.models.enums import RESOURCES

# Request and offer up to two cards each. A one-for-two can be fair when the
# single card is hard for the other seat to produce.
BUNDLES = tuple(bundle for size in (1, 2)
                for bundle in combinations_with_replacement(range(5), size))
BASE_DEMAND = (1., .95, .9, 1.35, 1.2)


@dataclass(frozen=True)
class PublicSeat:
    color: object
    points: int
    hand_size: int
    recent_cards: tuple = ()
    holdings: tuple = ()
    knights: int = 0
    road_length: int = 0
    has_army: bool = False
    has_road: bool = False
    dev_count: int = 0
    race_bonus: float = 0.
    forecast: object = None
    hand_worlds: tuple = ()
    trade_responses: tuple = (0., 0.)

    @property
    def threat(self):
        return self.points + self.race_bonus


@dataclass(frozen=True)
class TradeTable:
    seats: tuple
    turn_color: object
    recently_declined: tuple = ()
    own_points: int = 0
    target_points: int = 10
    bank: tuple = ()
    own_knights_in_hand: int = 0
    initial: bool = False
    unseen_development: tuple = ()
    monopoly_worlds: tuple = ()
    discard_limit: int = 7
    discards_owed: int = 0
    free_roads: int = 0

    def threat(self, color):
        return next((seat.threat for seat in self.seats if seat.color == color), 0.)

    def trade_risk(self, partner, gets, pays):
        seat = next((s for s in self.seats if s.color == partner), None)
        if not seat or not seat.forecast or seat.threat < self.target_points - 4:
            return 0.
        danger = max(0., seat.threat - (self.target_points - 5))
        return danger * seat.forecast.trade_acceleration(gets, pays)

    def points(self, color):
        return next((seat.points for seat in self.seats if seat.color == color), 0)


def hand_evaluator(production, goals, ports):
    """Value the best reachable build plus the hand's future flexibility."""
    rates = [production[r] for r in RESOURCES]
    scarcity = [1 / (.45 + 3 * p) for p in rates]
    exchange = [2 if r in ports else 3 if None in ports else 4 for r in RESOURCES]

    @lru_cache(maxsize=None)
    def value(hand):
        # Utility stays defined after a trade changes which build is best.
        progress = max(2.8 * benefit - sum(
            scarcity[i] * max(0, need - hand[i]) for i, need in enumerate(cost)
        ) for cost, benefit in goals)
        reserve = 0.
        for i, count in enumerate(hand):
            reserve += BASE_DEMAND[i] * scarcity[i] * sum(
                1 / (1 + n) for n in range(count)
            )
            reserve += .5 * (count // exchange[i])
        return progress + reserve

    return value


def expected_hand(observed, size, production_prior):
    """Reserve probability mass for unobserved cards and interrupted payouts."""
    observed = observed or (0,) * 5
    confidence = .9 * min(1., size / max(sum(observed), 1))
    unseen = size - confidence * sum(observed)
    total_rate = sum(production_prior)
    return tuple(confidence * n + unseen * r / total_rate
                 for n, r in zip(observed, production_prior))


def _partner_estimates(board, own_color, table):
    # Expected holdings are estimates from visible buildings, never card identities.
    rates = {s.color: [.04] * 5 for s in table.seats if s.color != own_color}
    for node, (owner, building) in board.buildings.items():
        if owner not in rates:
            continue
        for resource, p in board.map.node_production[node].items():
            rates[owner][RESOURCES.index(resource)] += p * (2 if building == "CITY" else 1)
    estimates = []
    for seat in table.seats:
        if seat.color == own_color or not seat.hand_size:
            continue
        rate = rates[seat.color]
        # Neutral prior for unknown cards. Public pickups and spending give a
        # much stronger signal than terrain alone in the turns after a roll.
        holdings = seat.holdings or expected_hand(seat.recent_cards, seat.hand_size, rate)
        prices = [demand / (.35 + r + .45 * h) for demand,r,h in zip(BASE_DEMAND,rate,holdings)]
        # Estimate reservation prices with a possible build in mind. Use the
        # fractional public estimate directly and soften the effect because an
        # opponent can have another plan or a different mix of cards.
        houses = sum(owner == seat.color and building == "SETTLEMENT"
                     for owner, building in board.buildings.values())
        costs = [(0, 0, 1, 1, 1)]
        if houses:
            costs.append((0, 0, 0, 2, 3))
        if board.buildable_node_ids(seat.color):
            costs.append((1, 1, 1, 1, 0))
        target = min(costs, key=lambda cost: sum(
            max(0, n - h) / (.12 + p) for n, h, p in zip(cost, holdings, rate)))
        payout = [price * (1 + .7 * min(1., max(0., need + 1 - h)))
                  for price, need, h in zip(prices, target, holdings)]
        intake = [price * (1 + .7 * min(1., max(0., need - h)))
                  for price, need, h in zip(prices, target, holdings)]
        estimates.append((seat, holdings, intake, payout))
    return estimates


def propose(hand, value, board, color, table, alternative_gain, winning_costs=()):
    partners = _partner_estimates(board, color, table)
    start = value(tuple(hand))
    best = None
    best_score = .78
    for give in BUNDLES:
        if any(hand[i] < give.count(i) for i in give):
            continue
        for want in BUNDLES:
            if any(i in give for i in want):
                continue
            after = list(hand)
            for i in give:
                after[i] -= 1
            for i in want:
                after[i] += 1
            gain = value(tuple(after)) - start
            if gain <= max(.15, alternative_gain):
                continue
            terms = tuple(give.count(i) for i in range(5)) + tuple(want.count(i) for i in range(5))
            if terms in table.recently_declined:
                continue
            wins_now = any(all(n >= needed for n, needed in zip(after, cost)) for cost in winning_costs)
            likelihood = 0.
            for seat, holdings, intake, payout in partners:
                if (seat.threat >= table.target_points - 1 and not wins_now) or seat.hand_size < len(want):
                    continue
                # A hard-to-source requested bundle, or a deal lopsided in our
                # favor, is unlikely to clear. Prefer an attainable next build.
                supply = min(1., *(holdings[i] / want.count(i) for i in want))
                balance = sum(intake[i] for i in give) / sum(payout[i] for i in want)
                willingness = min(1., max(0., (balance - .5) / .8))
                race = .65 if seat.threat >= table.target_points - 2 and not wins_now else 1.
                if len(give) <= len(want):
                    # Prior of three willing and three unwilling replies.
                    # This adjustment applies to ordinary terms, not premiums.
                    willing, unwilling = seat.trade_responses
                    receptivity = min(1.25, 2 * (3 + willing) / (6 + willing + unwilling))
                    willingness = min(1., willingness * receptivity)
                likelihood = max(likelihood, supply * willingness * race)
            score = (gain - alternative_gain) * likelihood / (1 + .24 * (len(want) - 1))
            if likelihood >= .55 and score > best_score:
                best, best_score = terms, score
    return best


def _single_edits(bundle):
    """Distinct bundles made by adding, removing, or substituting one card."""
    for old in range(6):  # 5 means adding a card without removing another.
        if old < 5 and not bundle[old]:
            continue
        for new in range(6):  # 5 means removing a card without a replacement.
            if new == old:
                continue
            edited = list(bundle)
            if old < 5:
                edited[old] -= 1
            if new < 5:
                edited[new] += 1
            if any(edited):
                yield tuple(edited)


def counteroffer(original, hand, response_gain, board, color, table):
    """Repair one side of a rejected offer. Terms always use the proposer's view."""
    offered = tuple(original[:5])
    asked = tuple(original[5:10])
    proposer = next((entry for entry in _partner_estimates(board, color, table)
                     if entry[0].color == table.turn_color), None)
    if not proposer:
        return None
    seat, holdings, intake, payout = proposer
    if seat.threat >= table.target_points - 1:
        return None

    # Their initial offer is direct evidence: they hold the offered cards and
    # have expressed a preference for the requested resources. A replacement
    # should still be attractive to someone on their side of this exchange.
    ask_prices = [price * (1.5 if n else 1.) for price,n in zip(intake, asked)]
    give_prices = [price * (.7 if n else 1.) for price,n in zip(payout, offered)]
    variants = [(edit, asked) for edit in _single_edits(offered)]
    variants.extend((offered, edit) for edit in _single_edits(asked))
    best, best_score = None, .15
    for give, get in variants:
        if sum(give) > seat.hand_size or any(a and b for a,b in zip(give,get)):
            continue
        if any(n > h for n,h in zip(get,hand)):
            continue
        if sum(give) > max(sum(offered), sum(get) + 1):
            continue
        # Only ask for extra payment when the proposer could plausibly supply it.
        if any(n > old and holdings[i] < .35 * n
               for i,(n,old) in enumerate(zip(give,offered))):
            continue
        terms = give + get
        gain = response_gain(terms)
        if gain <= .15:
            continue
        partner_gets = sum(n*p for n,p in zip(get,ask_prices))
        partner_pays = sum(n*p for n,p in zip(give,give_prices))
        balance = partner_gets / partner_pays
        if balance < .85:
            continue
        rank = min(gain, 4.) * min(balance, 1.4)
        if rank > best_score:
            best, best_score = terms, rank
    return best


def build_premium(hand, goals, ratios):
    """Extra value for a funded point plan, allowing whole bank/port exchanges."""
    best = 0.
    for cost, benefit in goals:
        if benefit <= 1:
            continue
        imports = exports = 0
        for held, need, ratio in zip(hand, cost, ratios):
            extra = held - need
            if extra < 0:
                imports -= extra
            else:
                exports += extra // ratio
        if exports >= imports:
            best = max(best, benefit - .3 * imports)
    return best



def trade_evaluator(production, goals, ports):
    reserve = hand_evaluator(production, goals, ports)
    ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)

    def value(cards):
        return reserve(cards) + build_premium(cards, goals, ratios)
    return value
