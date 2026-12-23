"""Fixed-width OpenHex trial. Compare every first move through our next turn."""
from hashlib import blake2b
from random import Random
from time import monotonic

from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, get_visible_victory_points, player_key,
)

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD, SETTLEMENT
from bots.v20 import simulate
from bots.v20_5 import PlanningBoard
from bots.v23 import shortage
from experiments.midgame_world import sampled_game
from .goal_inference import Candidate as Observer


ONE = tuple(tuple(int(i == j) for j in range(5)) for i in range(5))


def _projects(state, color):
    board = state.board
    own = [kind for c, kind in board.buildings.values() if c == color]
    if "SETTLEMENT" in own and own.count("CITY") < 4:
        yield CITY, 1.15
    if own.count("SETTLEMENT") < 5 and board.buildable_node_ids(color):
        yield SETTLEMENT, 1.1
    if state.development_listdeck:
        yield DEVELOPMENT, .65
    if sum(c == color for c in board.roads.values()) < 30 and board.buildable_edges(color):
        yield ROAD, .3


def _respond(state, color, hand, actions):
    """Only spend on an exchange that improves our own reachable projects."""
    projects = tuple(_projects(state, color))
    prices = rates(state.board, color)

    def value(cards):
        return sum(.08 * n for n in cards) + max(
            (reward / (1 + shortage(cards, cost, prices, state.resource_freqdeck))
             for cost, reward in projects), default=0.
        )

    before = value(hand)
    best, margin = actions[0], 0.  # Reject or cancel.
    for action in actions[1:]:
        give, take = action.value[:5], action.value[5:10]
        partner = action.value[-1]
        if action.action_type == T.ACCEPT_TRADE:
            give, take = take, give
            partner = state.colors[state.current_turn_index]
        after = [h - g + t for h, g, t in zip(hand, give, take)]
        risk = max(0, get_visible_victory_points(state, partner) - 5) * .10
        gain = value(after) - before - risk
        if gain > margin:
            best, margin = action, gain
    return best


def _payment(state, color, hand, actions):
    # Allow at most one player offer per seat-turn. Use only public bank and
    # own cards to propose, even though this is a sampled world.
    offered = False
    for record in reversed(state.action_records):
        if record.action.action_type == T.END_TURN:
            break
        if record.action.action_type == T.OFFER_TRADE:
            offered = True
            break
    prices = rates(state.board, color)
    for cost, _ in _projects(state, color):
        diff = [h - n for h, n in zip(hand, cost)]
        needs = [i for i, n in enumerate(diff) if n < 0]
        if not needs:
            continue
        if not shortage(hand, cost, prices, state.resource_freqdeck):
            for a in actions:
                if a.action_type == T.MARITIME_TRADE:
                    i = RESOURCES.index(a.value[0])
                    if diff[i] >= prices[i] and RESOURCES.index(a.value[-1]) in needs:
                        return a
        if not offered and sum(min(n, 0) for n in diff) == -1 and max(diff) > 0:
            ask = needs[0]
            if state.resource_freqdeck[ask] + hand[ask] < 19:
                return Action(color, T.OFFER_TRADE, ONE[diff.index(max(diff))] + ONE[ask])


def _road(board, color, moves):
    """Take a reachable award before choosing a productive new site."""
    if board.road_color != color and board.road_lengths.get(color, 0) >= 2:
        for action in moves:
            branch = PlanningBoard.snapshot(board)
            branch.build_road(color, action.value)
            if branch.road_color == color:
                return action, True
    sites = board.buildable_node_ids(color)
    best = max(moves, key=lambda a: sum(sum(board.map.node_production[n].values())
                                       for n in a.value if n in board.board_buildable_ids and n not in sites))
    return best, False


def quick_rollout(game, tree, path, rng):
    """Nonrecursive seat-local policy. No private rival information or live RNG."""
    actions, s = game.playable_actions, game.state
    if len(actions) == 1 and actions[0].action_type != T.END_TURN:
        return actions[0]
    color, board = s.current_color(), s.board
    hand = get_player_freqdeck(s, color)
    if s.is_resolving_trade:
        return _respond(s, color, hand, actions)
    by_kind = {}
    for action in actions:
        by_kind.setdefault(action.action_type, []).append(action)
    if T.MOVE_ROBBER in by_kind:
        threat = {c: get_visible_victory_points(s, c) if c != color else -15 for c in s.colors}

        def block(action):
            coord, victim = action.value
            tile = board.map.land_tiles[coord]
            impact = sum(threat[owner] * (1 + (kind == "CITY"))
                         for n in tile.nodes.values() if n in board.buildings
                         for owner, kind in [board.buildings[n]])
            return (6 - abs(7 - tile.number) if tile.resource else 0) * impact + 2 * threat.get(victim, 0)

        return max(actions, key=block)
    if T.DISCARD_RESOURCE in by_kind:
        target = min(_projects(s, color), key=lambda p: sum(max(0, n-h) for n, h in zip(p[0], hand)),
                     default=((0,) * 5, 0))[0]
        slack = dict(zip(RESOURCES, (h - n for h, n in zip(hand, target))))
        return max(actions, key=lambda a: slack[a.value])
    if T.PLAY_KNIGHT_CARD in by_kind:
        tile = board.map.land_tiles[board.robber_coordinate]
        if any(board.buildings.get(n, (None,))[0] == color for n in tile.nodes.values()):
            return by_kind[T.PLAY_KNIGHT_CARD][0]
    if T.ROLL in by_kind:
        return by_kind[T.ROLL][0]
    roads = by_kind.get(T.BUILD_ROAD)
    if roads:
        road, award = _road(board, color, roads)
        if award or s.is_road_building:
            return road
    builds = by_kind.get(T.BUILD_CITY, []) + by_kind.get(T.BUILD_SETTLEMENT, [])
    if builds:
        return max(builds, key=lambda a: sum(board.map.node_production[a.value].values()))
    if T.PLAY_MONOPOLY in by_kind:
        pool = [19 - b - h for b, h in zip(s.resource_freqdeck, hand)]
        if max(pool) >= 3 or (max(pool) and get_actual_victory_points(s, color) >= 8):
            return max(by_kind[T.PLAY_MONOPOLY], key=lambda a: pool[RESOURCES.index(a.value)])
    if T.PLAY_YEAR_OF_PLENTY in by_kind:
        for cost, _ in _projects(s, color):
            need = [r for r, h, n in zip(RESOURCES, hand, cost) for _ in range(n-h)]
            if 0 < len(need) <= 2:
                for a in by_kind[T.PLAY_YEAR_OF_PLENTY]:
                    if len(a.value) == 2 and all(a.value.count(r) >= need.count(r) for r in need):
                        return a
    for kind in (T.PLAY_KNIGHT_CARD, T.PLAY_ROAD_BUILDING, T.BUY_DEVELOPMENT_CARD):
        if kind in by_kind:
            return by_kind[kind][0]
    payment = _payment(s, color, hand, actions)
    if payment:
        return payment
    if roads and (not board.buildable_node_ids(color) or sum(hand) > 7):
        return road
    return by_kind[T.END_TURN][0]


def sample_root(game, seed, worlds):
    """Retain the generic hidden dev sampler and its history redaction."""
    root = sampled_game(game, seed)
    if worlds:
        hero = game.state.current_color()
        for color, cards in Random(seed ^ 0x42).choice(worlds).items():
            if color != hero:
                key = player_key(root.state, color)
                for r, n in zip(RESOURCES, cards, strict=True):
                    root.state.player_state[f"{key}_{r}_IN_HAND"] = n
    return root


class Candidate(Observer):
    LABEL = "Expert short paired search"
    worlds = 4
    rounds = 1

    def observe_openhex(self, game, events):
        super().observe_openhex(game, events)
        self._observed = self._hand_memory

    def compare(self, game, choices, started):
        # Expert.decide owns candidate generation, selection and last_search.
        # Preserve its seed schedule, point evaluator and 1.25 s safety cap.
        deadline = started + self.budget
        memory = getattr(self, "_observed", None)
        records = game.state.action_records
        worlds = memory.worlds if memory and memory.matches(game) and memory.index == len(records) else ()
        samples = [[] for _ in choices]
        for i in range(self.worlds):
            if monotonic() >= deadline:
                break
            key = f"v20/{len(records)}/{self.color.name}/{i}"
            seed = int.from_bytes(blake2b(key.encode(), digest_size=8).digest(), "big")
            root = sample_root(game, seed, worlds)
            scores = []
            for move, _ in choices:
                result = simulate(root, move, seed, self.rounds, deadline, {}, rollout=quick_rollout)
                if result is None:
                    return samples
                scores.append(result)
            for dest, score in zip(samples, scores):
                dest.append(score - scores[0])
        return samples
