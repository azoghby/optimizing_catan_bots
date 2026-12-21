"""Budgeted paired Monte Carlo planning from the acting seat's information."""
from hashlib import blake2b
from math import log, sqrt
from random import Random
from time import monotonic

from catanatron.models.enums import ActionRecord, ActionType as T
from catanatron.state_functions import (get_actual_victory_points, get_player_freqdeck,
                                         get_dev_cards_in_hand, get_played_dev_cards, get_longest_road_length)
from experiments.midgame_world import sampled_game
from .midgame_policy import options
from .player import BotPlayer as Rollout
from .v19 import Combined
from .v20_trade import MODELS, probabilities


class Fast(Combined):
    infer_knights = True
    LABEL = "Fast"
    model_path = MODELS / "fast.json"
    predict = staticmethod(probabilities)


def candidates(game, base):
    state = game.state
    color = base.color
    points = get_actual_victory_points(state, color)
    if (state.is_initial_build_phase or state.is_resolving_trade or not 4 <= points <= 8
            or game.vps_to_win != 10 or len(state.colors) != 4
            or base.action_type not in (T.BUILD_ROAD, T.BUY_DEVELOPMENT_CARD, T.END_TURN,
                                        T.OFFER_TRADE, T.MARITIME_TRADE)):
        return []
    # One strategic fork per turn. Do not break a payment or a winning road line.
    if points == 8 and base.action_type in (T.BUILD_ROAD, T.MARITIME_TRADE, T.OFFER_TRADE):
        return []
    for record in reversed(state.action_records):
        if record.action.action_type == T.ROLL:
            break
        if record.action.color == color:
            return []
    choices = options(game, base)
    if not choices:
        return []
    # Prefer concrete opportunities over branches that simply defer the move.
    priority = (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUY_DEVELOPMENT_CARD,
                T.BUILD_ROAD, T.MARITIME_TRADE, T.OFFER_TRADE, T.END_TURN)
    alternatives = sorted(choices[1:], key=lambda pair: priority.index(pair[0].action_type))
    return [choices[0], *alternatives[:2]]


def evaluate(game, hero):
    """Leaf scores in point units, including the most dangerous rival."""
    s = game.state
    values = {}
    for color in s.colors:
        income = sum(sum(s.board.map.node_production[n].values()) * (1 + (kind == "CITY"))
                     for n, (owner, kind) in s.board.buildings.items() if owner == color)
        cards = sum(get_player_freqdeck(s, color))
        points = get_actual_victory_points(s, color)
        unused = get_dev_cards_in_hand(s, color) - get_dev_cards_in_hand(s, color, "VICTORY_POINT")
        values[color] = (points + .18 * unused + .32 * income + .085 * min(cards, 7)
                         + .12 * min(2, get_played_dev_cards(s, color, "KNIGHT"))
                         + .04 * min(5, get_longest_road_length(s, color)))
    return values.pop(hero) - max(values.values())


def followup(game, tree, path):
    """Open-loop UCT at subsequent hero forks, restricted to currently legal moves."""
    actions = game.playable_actions
    player = game.state.current_player()
    if game.state.is_resolving_trade:
        return player.decide(game, actions)
    if len(actions) == 1:
        return actions[0]
    # Avoid running the full offer generator on every empty simulated turn.
    if any(a.action_type == T.END_TURN for a in actions):
        builds = [a for a in actions if a.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT)]
        if builds:
            return max(builds, key=lambda a: sum(game.state.board.map.node_production[a.value].values()))
    # Approximate routine moves inside the search only. Retain full decisions
    # for trades, tactical cards, robber placement and potential finishes.
    kinds = {a.action_type for a in actions}
    if (get_actual_victory_points(game.state, player.color) < 8
            and not any(t.name.startswith("PLAY_") for t in kinds)
            and T.END_TURN in kinds and T.MARITIME_TRADE not in kinds):
        draw = next((a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD), None)
        roads = [a for a in actions if a.action_type == T.BUILD_ROAD]
        if draw:
            move = draw
        elif roads:
            board = game.state.board
            move = max(roads, key=lambda a: sum(sum(board.map.node_production[n].values())
                                                for n in a.value if n in board.board_buildable_ids))
        else:
            move = next(a for a in actions if a.action_type == T.END_TURN)
    else:
        move = player.decide(game, actions)
    if tree is None or move.action_type not in (T.BUILD_ROAD, T.BUY_DEVELOPMENT_CARD,
                                                 T.OFFER_TRADE, T.MARITIME_TRADE):
        return move
    choices = options(game, move)
    if not choices:
        return move
    node = tree.setdefault(tuple(path), {})
    total = sum(len(v) for v in node.values())

    def bound(action):
        scores = node.get(action)
        if not scores:
            return float("inf")
        return sum(scores)/len(scores) + sqrt(2*log(total+1)/len(scores))

    move = max((a for a, _ in choices), key=bound)
    path.append(move)
    return move


def simulate(root, first, seed, rounds, deadline, tree, evaluator=evaluate, rollout=None):
    game = root.copy()
    s = game.state
    game.random = s.random = Random(seed)
    dice = Random(seed ^ 0xC20)
    policy_rng = Random(seed ^ 0xD20) if rollout else None
    s.players = [Rollout(c) for c in s.colors]
    action = first
    path = [first]
    stop = s.num_turns + 4 * rounds + 1
    for _ in range(120):
        if monotonic() >= deadline:
            return None
        roll = ActionRecord(action, (dice.randint(1, 6), dice.randint(1, 6))) if action.action_type == T.ROLL else None
        game.execute(action, action_record=roll)
        winner = game.winning_color()
        if winner is not None:
            result = 10. if winner == first.color else -10.
            break
        if s.num_turns >= stop:
            result = evaluator(game, first.color)
            break
        active = tree if s.current_color() == first.color else None
        action = rollout(game, active, path, policy_rng) if rollout else followup(game, active, path)
    else:
        return None
    for i in range(1, len(path)):
        tree[tuple(path[:i])].setdefault(path[i], []).append(result)
    return result


def search(game, choices, worlds, rounds, deadline, evaluator=evaluate, rollout=None, sample=None):
    """Successive elimination with a paired baseline in every sampled world."""
    moves = [a for a, _ in choices]
    samples = [[] for _ in moves]
    active = list(range(len(moves)))
    tree = {}
    for i in range(worlds):
        if monotonic() >= deadline:
            break
        key = f"v20/{len(game.state.action_records)}/{moves[0].color.name}/{i}"
        seed = int.from_bytes(blake2b(key.encode(), digest_size=8).digest(), "big")
        root = (sample or sampled_game)(game, seed)
        scores = {}
        for j in active:
            scores[j] = simulate(root, moves[j], seed, rounds, deadline, tree, evaluator, rollout)
            if scores[j] is None:
                return samples
        for j in active:
            samples[j].append(scores[j] - scores[0])
        if i == 1 and len(active) > 2:
            active = [0, max(active[1:], key=lambda j: sum(samples[j]))]
    return samples


def select(samples, margin=.18):
    best, gain = 0, margin
    for j, deltas in enumerate(samples[1:], 1):
        n = len(deltas)
        if n < 2 or n != len(samples[0]):
            continue
        mean = sum(deltas) / n
        error = sqrt(sum((v-mean)**2 for v in deltas) / (n*(n-1)))
        if mean - error > gain and sum(v > 0 for v in deltas) > n / 2:
            best, gain = j, mean - error
    return best


class Advanced(Fast):
    defend_road_trades = True

    LABEL = "Advanced"
    evaluator = staticmethod(evaluate)
    rollout = None
    margin = .18
    budget = .25
    worlds = 4
    rounds = 1

    def decide(self, game, playable_actions):
        self.last_search = None
        deadline = monotonic() + self.budget
        base = super().decide(game, playable_actions)
        choices = candidates(game, base)
        if not choices:
            return base
        if self.rounds == 1:
            choices = choices[:2]
        samples = search(game, choices, self.worlds, self.rounds, deadline, self.evaluator, self.rollout)
        best = select(samples, self.margin)
        self.last_search = (len(samples[0]), best)
        return choices[best][0]


class Expert(Advanced):
    LABEL = "Expert"
    budget = 1.25
    worlds = 10
    rounds = 2
