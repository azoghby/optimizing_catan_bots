"""Replay visible actions into plausible allocations of the four resource hands."""
from random import Random

from catanatron.models.enums import ActionType as T, RESOURCES

from .knight_inference import KnightEvidence

COST = {T.BUILD_SETTLEMENT: (1, 1, 1, 1, 0), T.BUILD_CITY: (0, 0, 0, 2, 3),
        T.BUY_DEVELOPMENT_CARD: (0, 0, 1, 1, 1), T.BUILD_ROAD: (1, 1, 0, 0, 0)}
WORLD_COUNT = 12


def copy_hands(world):
    return {color: hand.copy() for color, hand in world.items()}


def public_size_hand(hand, size, prior):
    if sum(hand) == size:
        return tuple(hand)
    source = hand if sum(hand) else prior
    if not sum(source):
        source = (1,) * 5
    scale = size / sum(source)
    exact = [n * scale for n in source]
    amounts = [int(n) for n in exact]
    order = sorted(range(5), key=lambda i: exact[i] - amounts[i], reverse=True)
    for i in order[:size - sum(amounts)]:
        amounts[i] += 1
    return tuple(amounts)


def project_world(world, observer, own, sizes, means):
    # Some particles can drift after an unseen shortage or discard. Restore
    # all visible hand sizes and the public base stock before sampling tactics.
    others = {c: public_size_hand(world[c], n, means[c]) for c, n in sizes.items()
              if c != observer}
    totals = [sum(hand[i] for hand in others.values()) for i in range(5)]
    for i in range(5):
        while totals[i] > 19 - own[i]:
            giver = max(others, key=lambda c: others[c][i] - means[c][i] if others[c][i] else -100)
            available = [j for j in range(5) if totals[j] < 19 - own[j]]
            if not available:
                break
            j = max(available, key=lambda j: means[giver][j] - others[giver][j])
            cards = list(others[giver])
            cards[i] -= 1
            cards[j] += 1
            others[giver] = tuple(cards)
            totals[i] -= 1
            totals[j] += 1
    return others, tuple(totals)


class TradePreferences:
    """Per-seat resource demand from public bids, independent of card counts."""

    def __init__(self):
        self.demand = [0.] * 5

    def fade(self, factor):
        self.demand = [factor * x for x in self.demand]

    def bid(self, receive, pay, weight=1.):
        # A request says what they want. Offering a card also suggests
        # willingness to part with it. Repeated requests have bounded influence.
        for i, (want, offer) in enumerate(zip(receive, pay)):
            if want or offer:
                delta = weight * (bool(want) - bool(offer))
                self.demand[i] = max(-2., min(2., self.demand[i] + delta))

    def factor(self, receive, pay):
        """Modest adjustment to the learned acceptance estimate for this seat."""
        signal = sum(d * n for d, n in zip(self.demand, receive)) / sum(receive)
        signal -= sum(d * n for d, n in zip(self.demand, pay)) / sum(pay)
        return 1 + max(-.2, min(.2, .08 * signal))

    def filled(self, receive, pay):
        for i, (got, spent) in enumerate(zip(receive, pay)):
            if got or spent:
                self.demand[i] *= .25


class HandMemory:
    def __init__(self, game, observer):
        state = game.state
        self.observer = observer
        self.game_id = game.id
        self.records_id = id(state.action_records)
        self.index = 0
        self.last_record_id = None
        self.worlds = [{color: [0] * 5 for color in state.colors}]
        # A reproducible belief sampler, independent of the game's private RNG.
        self.rng = Random(257 + state.colors.index(observer))
        self.trade_responses = {color: [0., 0.] for color in state.colors}
        self.preferences = {color: TradePreferences() for color in state.colors}
        self.offered_terms = None
        self.knights = KnightEvidence(state.colors)
        self.buildings = {}
        self.initial_houses = dict.fromkeys(state.colors, 0)
        self.initial_roads = 2 * len(state.colors)
        self.free_roads = 0
        self.tiles = state.board.map.land_tiles
        self.by_number = {}
        for coord, tile in self.tiles.items():
            if tile.resource:
                self.by_number.setdefault(tile.number, []).append(
                    (coord, RESOURCES.index(tile.resource), tuple(tile.nodes.values())))
            else:
                self.robber = coord

    def matches(self, game):
        records = game.state.action_records
        return (game.id == self.game_id and id(records) == self.records_id and
                self.index <= len(records) and
                (not self.index or id(records[self.index - 1]) == self.last_record_id))

    def read(self, game):
        records = game.state.action_records
        for record in records[self.index:]:
            action = record.action
            if action.color != self.observer and action.action_type in (T.DISCARD_RESOURCE, T.BUY_DEVELOPMENT_CARD):
                action = action._replace(value=None)
            personal_steal = (record.result if action.color == self.observer
                              and action.action_type == T.MOVE_ROBBER else None)
            self.update(action, personal_steal)
        self.index = len(records)
        self.last_record_id = id(records[-1]) if records else None

    def condition(self, requirements):
        # A public offer, purchase or payment rules out worlds in which the
        # payer couldn't afford it. Resample those hands from feasible worlds.
        good, bad = [], []
        for index, world in enumerate(self.worlds):
            feasible = all(all(h >= n for h, n in zip(world[c], minimum))
                           for c, minimum in requirements)
            (good if feasible else bad).append(index)
        for index in bad:
            if good:
                self.worlds[index] = copy_hands(self.worlds[self.rng.choice(good)])
            else:
                # The finite sample missed an observed payment. Change the
                # fewest cards consistent with it, preserving the hand size
                # when enough cards are present. Favor changing surplus cards.
                for color, minimum in requirements:
                    hand = self.worlds[index][color]
                    for i, n in enumerate(minimum):
                        while hand[i] < n:
                            surplus = [max(0, h - m) for h, m in zip(hand, minimum)]
                            if sum(surplus):
                                j = self.rng.choices(range(5), weights=surplus)[0]
                                hand[j] -= 1
                            hand[i] += 1

    def spend(self, color, cost):
        self.condition([(color, cost)])
        for world in self.worlds:
            for i, n in enumerate(cost):
                world[color][i] -= n

    def take_unknown(self, color, recipient=None):
        # A theft samples uniformly from the victim's cards. Discards favor
        # duplicates while retaining positive probability for each singleton.
        if len(self.worlds) == 1:
            self.worlds.extend(copy_hands(self.worlds[0]) for _ in range(WORLD_COUNT - 1))
        for world in self.worlds:
            hand = world[color]
            if sum(hand):
                weights = hand if recipient is not None else [n * (1 + .4 * n) for n in hand]
                i = self.rng.choices(range(5), weights=weights)[0]
                hand[i] -= 1
                if recipient is not None:
                    world[recipient][i] += 1

    def roll(self, number):
        payouts = {}
        for coord, i, nodes in self.by_number.get(number, ()):
            if coord != self.robber:
                for n in nodes:
                    if n in self.buildings:
                        payouts.setdefault(i, []).append(self.buildings[n])
        for i, recipients in payouts.items():
            demand = sum(count for _, count in recipients)
            for world in self.worlds:
                # A shortage suppresses production of this resource. Infer
                # the possible supply from that world's hands and base stock.
                if sum(h[i] for h in world.values()) + demand <= 19:
                    for owner, count in recipients:
                        world[owner][i] += count

    def update(self, action, personal_steal=None):
        c, kind, value = action.color, action.action_type, action.value
        self.knights.observe(c, kind, self.tiles[self.robber], self.buildings)
        preference = self.preferences[c]
        if kind == T.END_TURN:
            preference.fade(.6)
            self.offered_terms = None
        elif kind in COST:
            preference.fade(.5)
        elif kind == T.CONFIRM_TRADE:
            preference.filled(value[5:10], value[:5])
            self.preferences[value[-1]].filled(value[:5], value[5:10])
            self.offered_terms = None
        elif kind == T.OFFER_TRADE:
            preference.bid(value[5:10], value[:5])
            self.offered_terms = value[:10]
        elif kind in (T.ACCEPT_TRADE, T.COUNTER_TRADE, T.REJECT_TRADE) and self.offered_terms:
            # A refusal is evidence about willingness only when the responder
            # plausibly held what was asked. Use this observer's pre-reply worlds.
            give, ask = self.offered_terms[:5], self.offered_terms[5:]
            if kind in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
                # Counter terms are stored in the original proposer's direction.
                preference.bid(value[:5], value[5:10], .75)
            if sum(give) <= sum(ask):
                success, failure = self.trade_responses[c]
                if kind == T.ACCEPT_TRADE:
                    success += 1
                else:
                    credit = .35 if kind == T.COUNTER_TRADE else 0.
                    affordable = sum(all(h >= n for h, n in zip(w[c], ask))
                                     for w in self.worlds) / len(self.worlds)
                    if kind == T.REJECT_TRADE and sum(give) == sum(ask):
                        preference.bid(ask, give, .35 * affordable)
                    success += credit
                    failure += (1 - credit) * affordable
                self.trade_responses[c] = [success, failure]
        if kind == T.PLAY_ROAD_BUILDING:
            self.free_roads = 2
        elif kind == T.END_TURN:
            self.free_roads = 0
        elif kind == T.BUILD_ROAD and self.initial_roads:
            self.initial_roads -= 1
        elif kind == T.BUILD_ROAD and self.free_roads:
            self.free_roads -= 1
        elif kind == T.BUILD_SETTLEMENT and self.initial_roads:
            self.initial_houses[c] += 1
            self.buildings[value] = (c, 1)
            if self.initial_houses[c] == 2:
                for tile in self.tiles.values():
                    if tile.resource and value in tile.nodes.values():
                        for world in self.worlds:
                            world[c][RESOURCES.index(tile.resource)] += 1
        elif kind in COST:
            self.spend(c, COST[kind])
            if kind in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
                self.buildings[value] = (c, 2 if kind == T.BUILD_CITY else 1)
        elif kind == T.ROLL:
            self.roll(sum(value))
        elif kind == T.MOVE_ROBBER:
            self.robber, victim = value
            if personal_steal in RESOURCES:
                self.spend(victim, tuple(int(r == personal_steal) for r in RESOURCES))
                for world in self.worlds:
                    world[c][RESOURCES.index(personal_steal)] += 1
            elif victim is not None:
                self.take_unknown(victim, c)
        elif kind == T.DISCARD_RESOURCE:
            if c == self.observer:
                self.spend(c, tuple(int(r == value) for r in RESOURCES))
            else:
                self.take_unknown(c)
        elif kind == T.PLAY_YEAR_OF_PLENTY:
            for r in value:
                for world in self.worlds:
                    world[c][RESOURCES.index(r)] += 1
        elif kind == T.PLAY_MONOPOLY:
            i = RESOURCES.index(value)
            for world in self.worlds:
                for owner, hand in world.items():
                    if owner != c:
                        world[c][i] += hand[i]
                        hand[i] = 0
        elif kind == T.MARITIME_TRADE:
            self.spend(c, tuple(value[:-1].count(r) for r in RESOURCES))
            for world in self.worlds:
                world[c][RESOURCES.index(value[-1])] += 1
        elif kind == T.OFFER_TRADE:
            self.condition([(c, value[:5])])
        elif kind in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
            self.condition([(c, value[5:10])])
        elif kind == T.CONFIRM_TRADE:
            other = value[-1]
            self.condition([(c, value[:5]), (other, value[5:10])])
            for world in self.worlds:
                for i in range(5):
                    change = value[i+5] - value[i]
                    world[c][i] += change
                    world[other][i] -= change

    def posterior(self, own_hand, sizes, sample_worlds):
        # Condition on what is visible NOW without modifying the persistent
        # particles. The same log yields the same posterior after a reload.
        errors = [sum(abs(a - b) for a, b in zip(w[self.observer], own_hand))
                  + sum(abs(sum(w[c]) - n) for c, n in sizes.items() if c != self.observer)
                  for w in self.worlds]
        weights = [2. ** (min(errors) - error) for error in errors]
        weight_sum = sum(weights)
        means = {c: tuple(sum(w[c][i] * t for w, t in zip(self.worlds, weights)) / weight_sum
                          for i in range(5)) for c in sizes}
        # Deterministic stratified resampling preserves correlations between
        # rivals' hands when scoring Monopoly windfalls.
        if not sample_worlds:
            return means, (), {}
        totals = []
        seat_worlds = {c: [] for c in sizes if c != self.observer}
        projected = {}
        index, cumulative = 0, weights[0]
        for step in range(len(weights)):
            quantile = (step + .5) * weight_sum / len(weights)
            while cumulative < quantile and index < len(weights) - 1:
                index += 1
                cumulative += weights[index]
            if index not in projected:
                projected[index] = project_world(self.worlds[index], self.observer, own_hand, sizes, means)
            others, haul = projected[index]
            totals.append(haul)
            for color, cards in others.items():
                seat_worlds[color].append(cards)
        return means, tuple(totals), {c: tuple(worlds) for c, worlds in seat_worlds.items()}
