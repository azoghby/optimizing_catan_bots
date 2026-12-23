"""Auction challenger. Finance an early income upgrade and a bounded Army race."""
from dataclasses import dataclass
from math import comb

from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.endgame import rates
from bots.intelligence import production_rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, SETTLEMENT
from bots.player import unseen_development
from bots.turn_search import fund
from bots.v20_5 import PlanningBoard
from bots.v23 import exchange, shortage
from .goal_auction import Candidate as Auction
from .goal_opposition import bundles, history


@dataclass(frozen=True)
class Race:
    income: tuple
    established: bool
    target: int
    missing: int
    remaining: int
    chance: float


def enough(knights, total, draws, need):
    """Hypergeometric tail for a single unknown subset of the live pool."""
    if need <= 0:
        return 1.
    return sum(comb(knights, k) * comb(total - knights, draws - k)
               for k in range(need, min(draws, knights) + 1)) / comb(total, draws)


def race(state, hero):
    """Estimate Knight supply, discounting a rival's possible first claim."""
    holder, record = sf.get_largest_army(state)
    if holder == hero or sf.get_actual_victory_points(state, hero) >= 7:
        return None
    leader = max(sf.get_visible_victory_points(state, c) for c in state.colors if c != hero)
    if leader >= 8:
        return None
    played = sf.get_played_dev_cards(state, hero, "KNIGHT")
    held = sf.get_dev_cards_in_hand(state, hero, "KNIGHT")
    target = max(3, (record or 0) + 1)
    # Even a perfect draw cannot bypass the one-play-per-turn restriction.
    if target - played > 10 - leader:
        return None
    bought = sf.get_dev_cards_in_hand(state, hero) + sf.get_played_dev_cards(state, hero)
    income = tuple(production_rates(state.board, state.colors)[hero])
    buildings = [kind for owner, kind in state.board.buildings.values() if owner == hero]
    established = len(buildings) >= 3 or "CITY" in buildings
    # Extend the commitment where sheep, wheat and ore are a large part of
    # production. A weak engine needs a specific head start in the race.
    pips = round(36 * sum(income[2:]))
    budget = 5 if pips >= 11 or played + held >= 2 else 3
    missing = max(0, target - played - held)
    pool = unseen_development(state, hero)
    remaining = min(max(0, budget - bought), len(state.development_listdeck), sum(pool))
    if missing > min(pool[0], remaining):
        return None
    # A rival who can get to the target before our next eligible plays
    # raises the price by at least one. Use the most likely such rival,
    # avoiding double-counting highly dependent unseen-card assignments.
    opportunities = target - played - int(sf.player_can_play_dev(state, hero, "KNIGHT"))
    pressure = 0.
    for c in state.colors:
        if c == hero:
            continue
        required = target - sf.get_played_dev_cards(state, c, "KNIGHT")
        if 0 < required <= opportunities:
            cards = min(sf.get_dev_cards_in_hand(state, c), sum(pool))
            pressure = max(pressure, enough(pool[0], sum(pool), cards, required))
    ordinary = enough(pool[0], sum(pool), remaining, missing)
    contested = enough(pool[0], sum(pool), remaining, missing + 1)
    chance = ordinary * (1 - pressure) + contested * pressure
    if chance < .20:
        return None
    return Race(income, established, target, missing, remaining, chance)


def knight_now(state, hero, plan, actions):
    """Start the clock before rolling. Do not displace large economic cards."""
    knight = next((a for a in actions if a.action_type == T.PLAY_KNIGHT_CARD), None)
    if not knight or not any(a.action_type == T.ROLL for a in actions):
        return None
    if sf.get_played_dev_cards(state, hero, "KNIGHT") + 1 >= plan.target:
        return knight
    if any(a.action_type == T.PLAY_YEAR_OF_PLENTY for a in actions):
        return None
    if any(a.action_type == T.PLAY_MONOPOLY for a in actions):
        hand = sf.get_player_freqdeck(state, hero)
        if max(19 - b - h for b, h in zip(state.resource_freqdeck, hand)) >= 4:
            return None
    if any(a.action_type == T.PLAY_ROAD_BUILDING for a in actions):
        return None
    if any(sf.player_num_resource_cards(state, c) for c in state.colors if c != hero):
        return knight
    return None


class Economy:
    """Price bank payments, bids and confirmations against one project list."""
    def __init__(self, state, hero, plan):
        self.state, self.hero, self.plan = state, hero, plan
        self.hand = tuple(sf.get_player_freqdeck(state, hero))
        self.prices = rates(state.board, hero)
        self.bank = tuple(state.resource_freqdeck)
        self.projects = []
        pieces = [kind for c, kind in state.board.buildings.values() if c == hero]
        if "SETTLEMENT" in pieces and pieces.count("CITY") < 4:
            self.projects.append((CITY, 1.75, T.BUILD_CITY))
        self.exits = {}
        self.expanded = len(pieces) >= 3
        if pieces.count("SETTLEMENT") < 5 and state.board.buildable_node_ids(hero):
            self.projects.append((SETTLEMENT, 1.38 if self.expanded else 1.85, T.BUILD_SETTLEMENT))
        elif not self.expanded and sum(c == hero for c in state.board.roads.values()) < 30:
            # An existing city does not replace a third site. Price the full
            # expansion even when the last road has not been laid yet.
            for edge in state.board.buildable_edges(hero):
                for node in edge:
                    if node in state.board.board_buildable_ids:
                        self.exits[edge] = node
            if self.exits:
                self.projects.append((ROAD_SETTLEMENT, 1.80, T.BUILD_ROAD))
        self.projects.append((DEVELOPMENT, 1.22 + .42 * plan.chance, T.BUY_DEVELOPMENT_CARD))
        self.projects.sort(key=lambda p: p[1], reverse=True)
        self._values = {}

    def value(self, hand):
        if hand in self._values:
            return self._values[hand]
        scores = [weight / (1 + shortage(hand, cost, self.prices, self.bank)) ** 2
                  for cost, weight, _ in self.projects]
        # A second draw or upgrade matters when choosing what to give away.
        reserve = sum(min(n, 2) / (1 + 5 * p) for n, p in zip(hand[2:], self.plan.income[2:]))
        value = max(scores) + .25 * sum(scores) + .10 * sum(hand) + .07 * reserve
        self._values[hand] = value
        return value

    def rank(self, state, hero, choices):
        def score(pair):
            base, terms = pair
            after = exchange(self.hand, terms[:5], terms[5:])
            return .42 * base + self.value(after), terms
        return max(map(score, choices))[1]

    def close(self, actions):
        """Choose a partner without changing Auction's public leader penalty."""
        before = self.value(self.hand)
        best, margin = None, .005
        for action in actions:
            if action.action_type not in (T.ACCEPT_TRADE, T.CONFIRM_TRADE):
                continue
            pay, take = action.value[:5], action.value[5:10]
            if action.action_type == T.ACCEPT_TRADE:
                pay, take = take, pay
                other = self.state.colors[self.state.current_turn_index]
            else:
                other = action.value[-1]
            vp = sf.get_visible_victory_points(self.state, other)
            gain = self.value(exchange(self.hand, pay, take)) - before - .005 * vp - .14 * max(0, vp - 6)
            if gain > margin:
                best, margin = action, gain
        return best or next(a for a in actions if a.action_type in (T.REJECT_TRADE, T.CANCEL_TRADE))

    def build(self, actions):
        for cost, _, kind in self.projects:
            payment = fund(cost, self.hand, self.bank, self.prices, self.plan.income)
            if not payment:
                continue
            if kind == T.BUY_DEVELOPMENT_CARD and not self.plan.established:
                # Keep the ingredients of the first nearly funded productive
                # asset. The next roll or a domestic exchange can unlock it.
                if any(k != kind and shortage(self.hand, c, self.prices, self.bank) == 1
                       for c, _, k in self.projects):
                    return None
            if payment[2]:
                return next((a for a in actions if a.action_type == T.MARITIME_TRADE
                             and a.value == payment[2]), None)
            options = [a for a in actions if a.action_type == kind]
            if kind == T.BUY_DEVELOPMENT_CARD:
                return next(iter(options), None)
            # The city adds one copy of each adjacent production number.
            if kind == T.BUILD_ROAD:
                options = [a for a in options if a.value in self.exits]

            def output(move):
                node = self.exits[move.value] if kind == T.BUILD_ROAD else move.value
                return sum(p * (1.3 if resource in RESOURCES[2:] else 1.)
                           for resource, p in self.state.board.map.node_production[node].items())
            return max(options, key=output, default=None)
        return None

    def missing_bid(self, actions, limit, target=None):
        """Try at most two direct prices, respecting known public availability."""
        seen = history(self.state, self.hero)
        if len(seen) >= min(2, limit if limit is not None else 2):
            return None
        for cost, _, _ in self.projects:
            missing = tuple(max(0, n - h) for n, h in zip(cost, self.hand))
            if sum(missing) != 1:
                continue
            index = missing.index(1)
            if target is not None and RESOURCES[index] != target:
                continue
            if self.bank[index] + self.hand[index] >= 19:
                continue
            surplus = tuple(max(0, h - n) for h, n in zip(self.hand, cost))
            prices = []
            for n in (1, 2):
                for pay in bundles(surplus, n):
                    terms = pay + missing
                    if terms in seen:
                        continue
                    after = exchange(self.hand, pay, missing)
                    prices.append((self.value(after) - .15 * n, terms))
            if prices:
                move = Action(self.hero, T.OFFER_TRADE, max(prices)[1])
                if is_valid_action(actions, self.state, move):
                    return move
        return None


class Candidate(Auction):
    def decide(self, game, playable_actions):
        self.rank = self.last_search = None
        state, hero = game.state, self.color
        kinds = {a.action_type for a in playable_actions}
        if (len(state.colors) != 4 or game.vps_to_win != 10 or state.is_initial_build_phase
                or not kinds.intersection((T.PLAY_KNIGHT_CARD, T.END_TURN, T.REJECT_TRADE, T.CANCEL_TRADE))):
            return super().decide(game, playable_actions)
        plan = race(state, hero)
        if plan is None:
            return super().decide(game, playable_actions)
        knight = knight_now(state, hero, plan, playable_actions)
        if knight:
            return knight
        if not plan.missing or T.ROLL in kinds:
            return super().decide(game, playable_actions)
        economy = Economy(state, hero, plan)
        if T.REJECT_TRADE in kinds or T.CANCEL_TRADE in kinds:
            return economy.close(playable_actions)
        self.rank = economy.rank
        try:
            base = super().decide(game, playable_actions)
        finally:
            self.rank = None
        if base.action_type not in (T.END_TURN, T.MARITIME_TRADE, T.OFFER_TRADE,
                                    T.BUILD_ROAD, T.BUY_DEVELOPMENT_CARD):
            return base
        if base.action_type == T.BUILD_ROAD:
            if not economy.expanded or state.board.road_color == hero:
                return base
            trial = PlanningBoard.snapshot(state.board)
            trial.build_road(hero, base.value)
            if trial.road_color == hero:
                return base
        build = economy.build(playable_actions)
        if build:
            if build.action_type == T.MARITIME_TRADE and build.value[2] is not None:
                # Try to replace a 3:1 or 4:1 bank conversion with one or
                # two price checks. The bank line survives a rejection.
                return economy.missing_bid(playable_actions, self.limit, build.value[-1]) or build
            return build
        if base.action_type in (T.END_TURN, T.MARITIME_TRADE, T.OFFER_TRADE, T.BUY_DEVELOPMENT_CARD):
            return economy.missing_bid(playable_actions, self.limit) or base
        return base
