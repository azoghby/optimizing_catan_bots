"""Domestic trade decisions using own cards and the public table."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations_with_replacement
from math import comb

from catanatron.models.enums import RESOURCES
from .race_search import scoring_routes
from .card_memory import TradePreferences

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
    knight_odds: float = 1.
    preferences: TradePreferences | None = None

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
    can_play_plenty: bool = False
    confirmed_offer: tuple = ()
    followup_offer: bool = False
    compare_port_city: bool = False
    card_port_builds: bool = False
    learned_counter: bool = False
    plan_type: type | None = None
    check_partner_hands: bool = False
    defend_road_trades: bool = False
    endgame: bool = False
    playable_hidden: int | None = None
    market: object = None
    plan_blocks: bool = False

    def threat(self, color):
        return next((seat.threat for seat in self.seats if seat.color == color), 0.)

    def leader_pressure(self, partner):
        """Scale speculative trade costs by stage, lead and other threats."""
        threat = self.threat(partner)
        stage = min(1., max(0., (threat - (self.target_points - 5)) / 3))
        lead = min(1., max(0., (threat - self.own_points) / 2))
        gap = max((s.threat - threat for s in self.seats), default=0.)
        return stage * lead / (1 + max(0., gap))

    def trade_risk(self, partner, gets, pays):
        seat = next((s for s in self.seats if s.color == partner), None)
        if not seat or not seat.forecast or seat.threat < self.target_points - 4:
            return 0.
        danger = max(0., seat.threat - (self.target_points - 5))
        risk = danger * seat.forecast.trade_acceleration(gets, pays)
        if self.defend_road_trades and seat.hand_worlds and seat.forecast.routes:
            # A fractional hand can hide an immediately payable build. Use
            # the larger warning rather than charging twice for the same point.
            pressure = self.leader_pressure(partner)
            if pressure:
                risk = max(risk, 3 * pressure * funded_points(seat, gets, pays, self.bank))
        return risk

    def points(self, color):
        return next((seat.points for seat in self.seats if seat.color == color), 0)


def funded_points(seat, gets, pays, bank):
    """Expected extra points affordable after the exchange on compatible hands."""
    def best(hand):
        points = 0
        for cost, reward in seat.forecast.routes:
            if reward <= points:
                continue
            imports = exports = 0
            for i, (h, need, ratio) in enumerate(zip(hand, cost, seat.forecast.ratios)):
                if h < need:
                    if bank and need - h > bank[i]:
                        break
                    imports += need - h
                else:
                    exports += (h - need) // ratio
            else:
                if exports >= imports:
                    points = reward
        return points

    extra = compatible = 0
    for cards, count in Counter(seat.hand_worlds).items():
        if any(n > h for h, n in zip(cards, pays)):
            continue
        after = tuple(h - n + g for h, n, g in zip(cards, pays, gets))
        extra += count * max(0, best(after) - best(cards))
        compatible += count
    return extra / max(1, compatible)


def trade_defense(board, table):
    """Price a deal from the responder's seat, conditional on the public offer."""
    seat = next((s for s in table.seats if s.color == table.turn_color), None)
    if not seat or not seat.forecast or seat.points + seat.dev_count < table.target_points - 3:
        return None
    routes = tuple(scoring_routes(board, seat))
    road = None
    # A second road can complete a winning capture even when no single
    # edge scores. Verify the connection, blockers and available pieces.
    if (table.defend_road_trades and seat.hand_worlds and not seat.has_road
            and seat.points + seat.dev_count >= table.target_points - 2):
        from .land_strategy import LandPlan, ROAD
        if (ROAD, 2) in routes:
            road = ROAD
        elif seat.hand_size >= 3:
            plan = LandPlan(seat.color, seat.holdings, board, table, dict.fromkeys(RESOURCES, 0.))
            road = plan.award_cost
            if road:
                routes += ((road, 2),)
    combined = 0.
    if table.endgame and not seat.has_road and seat.points >= table.target_points - 4:
        from .endgame import capture_distance, road_finish_chance
        combined = road_finish_chance(seat, table)
        if combined and not road:
            distance = capture_distance(board, seat.color, 3)
            if distance:
                road = (distance, distance, 0, 0, 0)
                if (road, 2) not in routes:
                    routes += ((road, 2),)
    ratios = seat.forecast.ratios
    cards = table.unseen_development or (14, 5, 2, 2, 2)
    unseen, vp = sum(cards), cards[1]
    held = min(seat.dev_count, unseen)
    # Exclude hidden VP allocations in which this game would already be over.
    hidden = [(n, comb(vp, n) * comb(unseen - vp, held - n))
              for n in range(min(held, vp, table.target_points - seat.points - 1) + 1)
              if held - n <= unseen - vp]
    if table.defend_road_trades and seat.knight_odds != 1.:
        # A skipped Knight under robber pressure shifts probability toward
        # hands without Knights. Count each such hand once, including VP.
        other = unseen - vp - cards[0]
        hidden = [(n, seat.knight_odds * weight
                   + (1 - seat.knight_odds) * comb(vp, n) * comb(other, held - n))
                  for n, weight in hidden]
    total = sum(weight for _, weight in hidden)
    chance = {points: sum(weight for n, weight in hidden if seat.points + n + points >= table.target_points)
              / max(1, total) for _, points in routes}

    def win_chance(cost, points):
        return max(chance[points], combined) if cost == road else chance[points]

    def shortfall(hand, cost):
        diff = tuple(h - need for h, need in zip(hand, cost))
        return sum(max(0, -v) for v in diff) - sum(max(0, v) // ratio for v, ratio in zip(diff, ratios))

    # With no action cards held, a road award still needs at least one
    # paid edge. Use the most favorable possible remaining hand for this
    # upper bound, including the option of drawing a VP from the deck.
    occupied_edges = sum(c == seat.color for c in board.roads.values()) // 2
    award_target = max(5, board.road_length + 1)
    safety_costs = [cost for cost, _ in routes]
    if not seat.has_road and occupied_edges < 15:
        distance = max(1, award_target - occupied_edges)
        safety_costs.append((distance, distance, 0, 0, 0))
    if vp:
        safety_costs.append((0, 0, 1, 1, 1))
    # Include even a hypothetical neighboring settlement for the safe bound.
    safety_costs.append((1, 1, 1, 1, 0))

    worlds = Counter(seat.hand_worlds)

    @lru_cache(maxsize=None)
    def evaluate(give, get):
        # Proposer gives 'give' and receives 'get'. What they publicly offer
        # is evidence. A counter is conditional on their ability to pay it.
        unknown = seat.hand_size - sum(give)
        safe = (unknown >= 0 and not held and sum(give) > sum(get)
                and all(shortfall(get, cost) > unknown for cost in safety_costs))
        if not seat.hand_worlds or not (road or any(chance.values())):
            return safe, 0., 0.
        gain, captures, consistent = 0., 0, 0
        for world, frequency in worlds.items():
            if any(h < n for h, n in zip(world, give)):
                continue
            after = tuple(h - n + v for h, n, v in zip(world, give, get))
            before_win = max((win_chance(cost, p) for cost, p in routes if shortfall(world, cost) <= 0), default=0.)
            after_win = max((win_chance(cost, p) for cost, p in routes if shortfall(after, cost) <= 0), default=0.)
            gain += frequency * max(0., after_win - before_win)
            if road and shortfall(world, road) > 0 and shortfall(after, road) <= 0:
                captures += frequency
            consistent += frequency
        return safe, gain / max(1, consistent), captures / max(1, consistent)

    return evaluate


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


@dataclass(frozen=True)
class _Partner:
    seat: PublicSeat
    holdings: tuple
    intake: tuple
    payout: tuple
    next_intake: tuple
    next_payout: tuple
    ports: set

    def balance(self, give, want):
        def price(bundle, first, second):
            if len(bundle) == 2 and bundle[0] == bundle[1]:
                return first[bundle[0]] + second[bundle[1]]
            return sum(first[i] for i in bundle)
        return price(give, self.intake, self.next_intake) / price(want, self.payout, self.next_payout)


def _partner_estimates(board, own_color, table, own_hand=None):
    # Expected holdings are estimates from visible buildings, never card identities.
    rates = {s.color: [.04] * 5 for s in table.seats if s.color != own_color}
    for node, (owner, building) in board.buildings.items():
        if owner not in rates:
            continue
        for resource, p in board.map.node_production[node].items():
            rates[owner][RESOURCES.index(resource)] += p * (2 if building == "CITY" else 1)
    # Card types in a rival's hand are hidden. The base bank plus our own
    # hand give exact totals across all rivals; sometimes these force a type
    # into a particular seat. Fall back to the ordinary prior for partial views.
    rivals_total = sum(s.hand_size for s in table.seats if s.color != own_color)
    stock = tuple(19 - b - h for b, h in zip(table.bank, own_hand or ()))
    bounded = len(stock) == 5 and min(stock) >= 0 and sum(stock) == rivals_total
    estimates = []
    for seat in table.seats:
        if seat.color == own_color or not seat.hand_size:
            continue
        rate = rates[seat.color]
        # Neutral prior for unknown cards. Public pickups and spending give a
        # much stronger signal than terrain alone in the turns after a roll.
        holdings = seat.holdings or expected_hand(seat.recent_cards, seat.hand_size, rate)
        if bounded and (seat.hand_size == rivals_total or sum(bool(n) for n in stock) == 1):
            other_size = rivals_total - seat.hand_size
            holdings = tuple(max(total - other_size, min(held, total, seat.hand_size))
                             for held, total in zip(holdings, stock))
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
        def prices(change, reserve):
            # Each successive card changes the recipient's inventory. Spending
            # both copies can consume the one needed for their next build.
            held = [max(0., h + change) for h in holdings]
            return tuple(demand / (.35 + r + .45 * h) *
                         (1 + .7 * min(1., max(0., need + reserve - h)))
                         for demand, r, h, need in zip(BASE_DEMAND, rate, held, target))

        visible_supply = holdings
        if bounded:
            other_size = rivals_total - seat.hand_size
            visible_supply = tuple(max(total - other_size, min(held, total, seat.hand_size))
                                   for held, total in zip(holdings, stock))
        estimates.append(_Partner(seat, visible_supply, prices(0, 0), prices(0, 1),
                                  prices(1, 0), prices(-1, 1), board.get_player_port_resources(seat.color)))
    return estimates


def propose(hand, value, board, color, table, alternative_gain, finishing=None, own_hand=None, single=False):
    partners = _partner_estimates(board, color, table, hand if own_hand is None else own_hand)
    start = value(tuple(hand))
    best = None
    best_score = .78
    bundles = BUNDLES[:5] if single else BUNDLES
    for give in bundles:
        if any(hand[i] < give.count(i) for i in give):
            continue
        for want in bundles:
            if any(i in give for i in want):
                continue
            after = list(hand)
            for i in give:
                after[i] -= 1
            for i in want:
                after[i] += 1
            wins_now = finishing is not None
            if wins_now and not finishing(after):
                continue
            gain = 100. if wins_now else value(tuple(after)) - start
            if gain <= max(.15, alternative_gain):
                continue
            terms = tuple(give.count(i) for i in range(5)) + tuple(want.count(i) for i in range(5))
            if terms in table.recently_declined or terms == table.confirmed_offer:
                continue
            likelihood = adjusted = 0.
            for partner in partners:
                seat = partner.seat
                if seat.hand_size < len(want):
                    continue
                if not table.defend_road_trades and not wins_now and seat.threat >= table.target_points - 1:
                    continue
                # A hard-to-source requested bundle, or a deal lopsided in our
                # favor, is unlikely to clear. Prefer an attainable next build.
                supply = min(1., *(partner.holdings[i] / want.count(i) for i in want))
                if (len(give) == 1 and len(want) == 2 and want[0] == want[1]
                        and RESOURCES[want[0]] in partner.ports
                        and (not table.bank or table.bank[give[0]] > 0)):
                    # The recipient can make this exact exchange on their own
                    # turn without funding the active player.
                    continue
                balance = partner.balance(give, want)
                # A recipient giving up a net card also finances the active
                # seat's next move. Require a clearer surplus on their side.
                if len(want) > len(give):
                    balance /= 1.35
                willingness = min(1., max(0., (balance - .5) / .8))
                race = .65 if seat.threat >= table.target_points - 2 and not wins_now else 1.
                if len(give) <= len(want):
                    # Prior of three willing and three unwilling replies.
                    # This adjustment applies to ordinary terms, not premiums.
                    willing, unwilling = seat.trade_responses
                    receptivity = min(1.25, 2 * (3 + willing) / (6 + willing + unwilling))
                    willingness = min(1., willingness * receptivity)
                chance = supply * willingness * race
                likelihood = max(likelihood, chance)
                factor = seat.preferences.factor(terms[:5], terms[5:]) if seat.preferences else 1.
                adjusted = max(adjusted, min(1., chance * factor))
            score = (gain - alternative_gain) * likelihood / (1 + .24 * (len(want) - 1))
            # Only rank offers that already pass the base policy's floor.
            # An inferred preference alone cannot justify a weaker deal.
            if likelihood < .55 or score <= .78:
                continue
            score *= adjusted / likelihood
            if score > best_score:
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
                     if entry.seat.color == table.turn_color), None)
    if not proposer:
        return None
    seat = proposer.seat
    if not table.defend_road_trades and seat.threat >= table.target_points - 1:
        return None

    # Their initial offer is direct evidence: they hold the offered cards and
    # have expressed a preference for the requested resources. A replacement
    # should still be attractive to someone on their side of this exchange.
    ask_prices = [price * (1.5 if n else 1.) for price,n in zip(proposer.intake, asked)]
    give_prices = [price * (.7 if n else 1.) for price,n in zip(proposer.payout, offered)]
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
        if any(n > old and proposer.holdings[i] < .35 * n
               for i,(n,old) in enumerate(zip(give,offered))):
            continue
        terms = give + get
        if table.learned_counter:
            required = [max(n, m) for n, m in zip(give, offered)]
            if sum(required) > seat.hand_size or any(
                    n > 19-stock-h for n,stock,h in zip(required, table.bank, hand)):
                continue
        gain = response_gain(terms)
        if gain <= .15:
            continue
        partner_gets = sum(n*p for n,p in zip(get,ask_prices))
        partner_pays = sum(n*p for n,p in zip(give,give_prices))
        balance = partner_gets / partner_pays
        if balance < .85:
            continue
        rank = min(gain, 4.) * min(balance, 1.4)
        if table.learned_counter:
            from .counter_value import confirmation
            chance = confirmation(original, terms)
            if table.market:
                chance *= table.market.fill_factor(terms)
                if chance < .12:
                    continue
            rank *= chance / .26
        if rank > best_score:
            best, best_score = terms, rank
    return best


def build_premium(hand, goals, ratios, bank=()):
    """Extra value for a funded point plan, allowing whole bank/port exchanges."""
    best = 0.
    for cost, benefit in goals:
        if benefit <= 1:
            continue
        imports = exports = 0
        for index, (held, need, ratio) in enumerate(zip(hand, cost, ratios)):
            extra = held - need
            if extra < 0:
                if bank and -extra > bank[index]:
                    break
                imports -= extra
            else:
                exports += extra // ratio
        else:
            if exports >= imports:
                best = max(best, benefit - .3 * imports)
    return best



def trade_evaluator(production, goals, ports, bank=()):
    reserve = hand_evaluator(production, goals, ports)
    ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)

    def value(cards):
        return reserve(cards) + build_premium(cards, goals, ratios, bank)
    return value


def contested_trade_cost(board, observer, table):
    """Cost of financing the active player's settlement before our next turn."""
    partner = next((s for s in table.seats if s.color == table.turn_color), None)
    if not partner or partner.color == observer or not partner.holdings:
        return lambda gets, pays: 0.

    def sites(color):
        if sum(owner == color and kind == "SETTLEMENT"
               for owner, kind in board.buildings.values()) >= 5:
            return {}
        lengths = {}
        if sum(owner == color for owner in board.roads.values()) < 30:
            for edge in board.buildable_edges(color):
                for node in edge:
                    if node in board.board_buildable_ids:
                        lengths[node] = 1
        lengths.update(dict.fromkeys(board.buildable_node_ids(color), 0))
        return lengths

    own = sites(observer)
    rival = sites(partner.color)
    income = {r: 0. for r in RESOURCES}
    for node, (owner, kind) in board.buildings.items():
        if owner == observer:
            for r, p in board.map.node_production[node].items():
                income[r] += p * (2 if kind == "CITY" else 1)
    # Value the best site the observer loses relative to what remains. The
    # rival can take it directly or settle next door under the distance rule.
    values = {n: sum(p / (1 + 5 * income[r]) for r, p in board.map.node_production[n].items())
              / (1 + .45 * roads) for n, roads in own.items()}
    rival_values = {n: sum(board.map.node_production[n].values()) / (1 + .45 * roads)
                    for n, roads in rival.items()}
    best_rival = max(rival_values.values(), default=0.)
    penalties = {}
    for node, roads in rival.items():
        blocked = {node, *board.buildable_subgraph[node]}
        lost = max((v for n, v in values.items() if n in blocked), default=0.)
        remains = max((v for n, v in values.items() if n not in blocked), default=0.)
        penalty = 12 * max(0., lost - .65 * remains)
        # Strong alternatives make a deliberate cutoff less likely.
        if best_rival > 0:
            penalty *= min(1., rival_values[node] / best_rival)
        if penalty > 0:
            penalties[roads] = max(penalties.get(roads, 0.), penalty)
    if not penalties:
        return lambda gets, pays: 0.
    ports = board.get_player_port_resources(partner.color)
    ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)

    def penalty(gets, pays):
        # Condition the public mean on the active player being able to supply
        # the terms. Preserve its public hand size while doing so.
        rest = [max(0., n - offer) for n, offer in zip(partner.holdings, pays)]
        amount = sum(rest)
        free = partner.hand_size - sum(pays)
        if free < 0:
            return 0.
        before = [offer + free * n / amount if amount else offer
                  for n, offer in zip(rest, pays)]
        after = [n + take - give for n, take, give in zip(before, gets, pays)]

        def readiness(hand, roads):
            recipe = (1 + roads, 1 + roads, 1, 1, 0)
            if sum(hand) + 1e-6 < sum(recipe):
                return 0.
            balance = [held - need for held, need in zip(hand, recipe)]
            shortage = sum(max(0., -n) for n in balance)
            exports = sum(int((max(0., n) + 1e-6) / ratio) for n, ratio in zip(balance, ratios))
            return max(0., 1 - max(0., shortage - exports))

        return max((cost * max(0., readiness(after, roads) - readiness(before, roads))
                    for roads, cost in penalties.items()), default=0.)
    return penalty
