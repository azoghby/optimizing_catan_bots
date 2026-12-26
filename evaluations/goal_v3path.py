"""Paired economic paths to ten. Research-only challenger to Auction V2.2."""
from dataclasses import dataclass
from functools import cached_property
from math import sqrt
from random import Random
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD, ROAD_SETTLEMENT, SETTLEMENT
from bots.player import unseen_development
from bots.turn_search import fund
from bots.v20_5 import PlanningBoard
from .goal_auctionv22 import Candidate as Frozen
from .hexbridge.agent import connected

COST = {T.BUILD_CITY: CITY, T.BUILD_SETTLEMENT: SETTLEMENT, T.BUY_DEVELOPMENT_CARD: DEVELOPMENT}
ROUNDS = 12
WORLDS = 16


@dataclass(frozen=True)
class Future:
    dice: tuple
    deck: tuple


def futures(state, hero, n, seed):
    """Sample from public composition minus our own cards and public plays."""
    pool = unseen_development(state, hero)
    count = len(state.development_listdeck)
    if min(pool) < 0 or count > sum(pool):
        return
    cards = [i for i, k in enumerate(pool) for _ in range(k)]
    rng = Random(seed)
    for _ in range(n):
        dice = tuple(rng.randint(1, 6) + rng.randint(1, 6) for _ in range(4 * ROUNDS))
        yield Future(dice, tuple(rng.sample(cards, count)))


class Layout:
    """Decision-local tree of legal construction sequences, shared across worlds."""

    def __init__(self, board, hero):
        self.board, self.hero = board, hero
        self.prices = rates(board, hero)
        self.houses = []
        self.cities = 0
        self.payout = [[] for _ in range(13)]
        self.income = [0] * 5
        self.next = {}
        blocked = board.map.land_tiles[board.robber_coordinate]
        for node, (owner, kind) in board.buildings.items():
            if owner != hero:
                continue
            if kind == 'CITY':
                self.cities += 1
            else:
                self.houses.append(node)
            for t in board.map.adjacent_tiles[node]:
                if t.resource and t != blocked:
                    i = RESOURCES.index(t.resource)
                    amount = 1 + int(kind == 'CITY')
                    self.payout[t.number].extend([i] * amount)
                    self.income[i] += amount * (6 - abs(7 - t.number))

    def payment(self, cost, hand, bank):
        """Return the post-build hand and bank, including staged road imports."""
        if cost == ROAD_SETTLEMENT and (hand[0] + bank[0] < 2 or hand[1] + bank[1] < 2):
            # Hold the settlement inputs we already have beyond the road cost.
            # The road must be payable before its wood or brick can return.
            reserve = tuple(min(s, max(0, h - r)) for h, r, s in zip(hand, ROAD, SETTLEMENT))
            spendable = tuple(h - n for h, n in zip(hand, reserve))
            paid = fund(ROAD, spendable, bank, self.prices, self.income)
            if not paid:
                return None
            left, bank, _ = paid
            hand = tuple(h + n for h, n in zip(left, reserve))
            cost = SETTLEMENT
        paid = fund(cost, hand, bank, self.prices, self.income)
        return paid[:2] if paid else None

    def build(self, cost, node, edge=None):
        key = cost, node, edge
        if key not in self.next:
            board = self.board.copy()
            if cost == CITY:
                board.build_city(self.hero, node)
            else:
                if edge is not None:
                    board.build_road(self.hero, edge)
                board.build_settlement(self.hero, node)
            self.next[key] = Layout(board, self.hero)
        return self.next[key]

    def quality(self, node):
        return sum(p / (1 + self.income[RESOURCES.index(r)] / 12)
                   for r, p in self.board.map.node_production[node].items())

    @cached_property
    def options(self):
        """One productive upgrade and one site at each reachable payment level."""
        board, hero = self.board, self.hero
        choices = []
        if self.houses and self.cities < 4:
            choices.append((CITY, max(sorted(self.houses), key=self.quality), None))
        if len(self.houses) < 5:
            direct = set(board.buildable_node_ids(hero))
            if direct:
                choices.append((SETTLEMENT, max(sorted(direct), key=self.quality), None))
            if sum(c == hero for c in board.roads.values()) < 30:
                links = [(node, edge) for edge in board.buildable_edges(hero) if connected(board, hero, edge)
                         for node in edge if node in board.board_buildable_ids and node not in direct]
                if links:
                    node, edge = max(sorted(links), key=lambda pair: self.quality(pair[0]))
                    choices.append((ROAD_SETTLEMENT, node, edge))
        return sorted(choices, key=lambda item: -self.quality(item[1]))


def collect(layout, cards, bank, roll):
    """Other seats' net stock changes are held fixed. Only our own income is added."""
    if roll == 7 and sum(cards) > 7:
        for _ in range(sum(cards) // 2):
            i = max(range(5), key=lambda j: (cards[j], layout.income[j]))
            cards[i] -= 1
            bank[i] += 1
    else:
        for i in layout.payout[roll]:
            if bank[i]:
                cards[i] += 1
                bank[i] -= 1


@dataclass(frozen=True)
class Outcome:
    points: int
    rounds: int
    upgrades: int
    sites: int
    bought: int

    @property
    def score(self):
        # Earlier finishes survive more possible rival deadlines. Censored
        # paths score zero even if they have nine points at the horizon.
        return 1 - self.rounds / (ROUNDS + 1) if self.points >= 10 else 0.


class Planner:
    def __init__(self, state, hero):
        self.hero = hero
        self.layout = Layout(PlanningBoard.snapshot(state.board), hero)
        self.cards = tuple(sf.get_player_freqdeck(state, hero))
        self.bank = tuple(state.resource_freqdeck)
        self.points = sf.get_actual_victory_points(state, hero)
        self.played = sf.get_played_dev_cards(state, hero, 'KNIGHT')
        self.held = sf.get_dev_cards_in_hand(state, hero, 'KNIGHT')
        owner, record = sf.get_largest_army(state)
        self.threshold = 99 if owner == hero else max(3, (record or 0) + 1)

    def run(self, first, world, deadline):
        layout = self.layout
        hand, bank = self.cards, self.bank
        points, played, held = self.points, self.played, self.held
        bought = cities = sites = 0
        for turn in range(ROUNDS + 1):
            if monotonic() >= deadline:
                return None
            if turn:
                if held:
                    held -= 1
                    played += 1
                    if played == self.threshold:
                        points += 2
                if points >= 10:
                    break
                cards, stock = list(hand), list(bank)
                for roll in world.dice[4 * turn - 4:4 * turn]:
                    collect(layout, cards, stock, roll)
                hand, bank = tuple(cards), tuple(stock)
            drew = False
            for step in range(4):
                if sum(hand) < 3 or points >= 10:
                    break
                if turn == 0 and step == 0:
                    menu = [(COST[first.action_type], first.value, None)]
                else:
                    menu = layout.options
                    if not drew and bought < len(world.deck):
                        menu = menu + [(DEVELOPMENT, None, None)]
                for cost, node, edge in menu:
                    payment = layout.payment(cost, hand, bank)
                    if payment:
                        break
                else:
                    break
                hand, bank = payment
                if cost == DEVELOPMENT:
                    face = world.deck[bought]
                    bought += 1
                    held += int(face == 0)
                    points += int(face == 1)
                    drew = True
                else:
                    before = layout.board.road_color
                    layout = layout.build(cost, node, edge)
                    cities += int(cost == CITY)
                    sites += int(cost != CITY)
                    points += 1 + 2 * (int(layout.board.road_color == self.hero)
                                       - int(before == self.hero))
            if points >= 10:
                break
        return Outcome(points, turn, cities, sites, bought)


@dataclass(frozen=True)
class Contrast:
    move: Action
    gain: float
    se: float
    favorable: int
    adverse: int

    def convincing(self):
        return self.gain > max(.04, 1.5 * self.se) and self.favorable >= self.adverse + 3


def contrast(move, baseline, trial):
    delta = [b.score - a.score for a,b in zip(baseline, trial, strict=True)]
    n = len(delta)
    mean = sum(delta) / n
    se = sqrt(sum((d - mean)**2 for d in delta) / (n * (n-1)))
    return Contrast(move, mean, se, sum(d > 0 for d in delta), sum(d < 0 for d in delta))


def compare(state, hero, choices, deadline, seed=93371, worlds=WORLDS):
    """Return only complete matched batches. No scenario sees an actual future."""
    if len(choices) < 2 or worlds < 2 or monotonic() >= deadline:
        return
    plan = Planner(state, hero)
    samples = [[] for _ in choices]
    for world in futures(state, hero, worlds, seed):
        for move, column in zip(choices, samples, strict=True):
            outcome = plan.run(move, world, deadline)
            if outcome is None:
                return
            column.append(outcome)
    if len(samples[0]) != worlds or monotonic() >= deadline:
        return
    return samples


def candidates(state, hero, actions, base):
    if (base.action_type not in COST or base not in actions or state.is_initial_build_phase
            or state.is_resolving_trade or state.is_road_building or state.discard_limit != 7
            or state.colors[state.current_turn_index] != hero or state.current_color() != hero
            or sf.get_actual_victory_points(state, hero) > 5
            or not any(a.action_type == T.END_TURN for a in actions)):
        return []
    # The frozen proof search owns every position within four points.
    # A playable effect or enough cash for a longer tactical line also defers.
    if (sum(sf.get_player_freqdeck(state, hero)) >= 10 or any(a.action_type in (
            T.PLAY_YEAR_OF_PLENTY, T.PLAY_MONOPOLY, T.PLAY_ROAD_BUILDING,
            T.PLAY_KNIGHT_CARD) for a in actions)):
        return []
    choices = [base]
    for kind in COST:
        legal = [a for a in actions if a.action_type == kind and a != base]
        if legal:
            if kind == T.BUY_DEVELOPMENT_CARD:
                choices.append(legal[0])
            else:
                choices.append(max(legal, key=lambda a: sum(
                    state.board.map.node_production[a.value].values())))
    return choices


def choose(choices, samples):
    if samples is None:
        return choices[0]
    rows = [contrast(a, samples[0], col) for a, col in zip(choices[1:], samples[1:], strict=True)]
    eligible = [r for r in rows if r.convincing()]
    return max(eligible, key=lambda r: r.gain - 1.5 * r.se).move if eligible else choices[0]


def confirm(state, hero, base, proposed, deadline):
    """Repeat only the selected contrast on new random streams before switching."""
    if proposed == base:
        return base
    rows = compare(state, hero, (base, proposed), deadline, seed=506497, worlds=32)
    if rows is None:
        return base
    result = contrast(proposed, *rows)
    if result.gain > result.se and monotonic() < deadline:
        return proposed
    return base


class Candidate(Frozen):
    LABEL = 'Auction V3 economic paths'

    def decide(self, game, playable_actions):
        base = super().decide(game, playable_actions)
        if game.vps_to_win != 10 or len(game.state.colors) != 4:
            return base
        choices = candidates(game.state, self.color, playable_actions, base)
        if len(choices) < 2:
            return base
        deadline = monotonic() + .09
        samples = compare(game.state, self.color, choices, deadline)
        return confirm(game.state, self.color, base, choose(choices, samples), deadline)
