"""Replay Red's completed table without mutating the save or sampling future moves."""
from copy import copy

from catanatron import Color
from catanatron.apply_action import yield_resources
from catanatron.models.enums import RESOURCES, ActionType as T
from catanatron.serialization import action_record_from_json
from catanatron.state_functions import player_num_resource_cards


def weight(number):
    return 6 - abs(7 - number)


def site(board, node):
    # Long-run production potential of one new settlement or one upgrade.
    # Ignore today's robber and bank, which can both move before the next roll.
    tiles = sorted((t.number, t.resource) for t in board.map.adjacent_tiles[node] if t.resource)
    return dict(tiles=tiles, pips=sum(weight(number) for number, _ in tiles))


def decision(game, action, move, turn):
    state = game.state
    kind = action.action_type
    if action.color != Color.RED:
        return
    if kind == T.END_TURN:
        options = {a.action_type for a in game.playable_actions}
        build = "city" if T.BUILD_CITY in options else "settlement" if T.BUILD_SETTLEMENT in options else None
        if build:
            return dict(kind="pass", move=move, turn=turn, build=build,
                        cards=player_num_resource_cards(state, Color.RED), limit=state.discard_limit)
    if kind in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
        chosen = site(state.board, action.value)
        other = alternative(game, action)
        best = max(chosen, site(state.board, other.value), key=lambda s: s["pips"]) if other else chosen
        return dict(kind="site", move=move, turn=turn, chosen=chosen, best=best,
                    can_compare=other is not None,
                    build="city" if kind == T.BUILD_CITY else "settlement")


def blocked_cards(board, bank, rolled):
    """Red's incremental payout if only the robber were removed for this roll."""
    tile = board.map.land_tiles.get(board.robber_coordinate)
    if not tile or tile.number != rolled or not tile.resource:
        return [0]*5
    clear = copy(board)
    clear.robber_coordinate = None
    def payout(position):
        return yield_resources(position, bank, rolled)[0].get(Color.RED, [0]*5)
    return [max(0, a-b) for a, b in zip(payout(clear), payout(board))]


def analyze(game, records):
    expected = [0]*5
    actual = [0]*5
    stolen = [0]*5
    blocked = [0]*5
    turns = 0
    decisions = []
    for move, entry in enumerate(records, 1):
        record = action_record_from_json(entry)
        if record.action.action_type == T.ROLL:
            turns += 1
            rolled = sum(entry[1])
            missed = blocked_cards(game.state.board, game.state.resource_freqdeck, rolled)
            for i, n in enumerate(missed):
                blocked[i] += n
            for number in range(2, 13):
                if number == 7:
                    continue
                paid, _ = yield_resources(game.state.board, game.state.resource_freqdeck, number)
                for i, n in enumerate(paid.get(Color.RED, ())):
                    expected[i] += n * weight(number)
                    if rolled == number:
                        actual[i] += n
        else:
            if (record.action.action_type == T.MOVE_ROBBER
                    and record.action.value[1] == Color.RED and record.result in RESOURCES):
                stolen[RESOURCES.index(record.result)] += 1
            choice = decision(game, record.action, move, turns)
            if choice:
                decisions.append(choice)
        game.execute(record.action, validate_action=False, action_record=record)
    return dict(expected=[n/36 for n in expected], actual=actual, decisions=decisions,
                stolen=stolen, blocked=blocked)


def alternative(game, chosen):
    """Choose a different legal site from the same pre-move position."""
    kind = chosen.action_type
    if kind == T.END_TURN:
        available = {a.action_type for a in game.playable_actions}
        kind = T.BUILD_CITY if T.BUILD_CITY in available else T.BUILD_SETTLEMENT
    if kind not in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
        return None
    candidates = (a for a in game.playable_actions if a.action_type == kind and a != chosen)
    return max(candidates, key=lambda a: (site(game.state.board, a.value)["pips"], -a.value), default=None)


def play_line(root, first, seed, horizon):
    """Play to the end of the horizon's last turn, or an earlier win."""
    from random import Random
    from catanatron.models.enums import ActionRecord
    from catanatron.state_functions import get_actual_victory_points
    from bots.practice import Normal
    game = root.copy()
    state = game.state
    game.random = state.random = Random(seed ^ 0x8644)
    dice = Random(seed ^ 0x1753)
    state.players = [Normal(c) for c in state.colors]
    actor = first.color
    rolls = cards = 0
    action = first
    for _ in range(256):
        record = None
        if action.action_type == T.ROLL:
            rolls += 1
            outcome = dice.randint(1, 6), dice.randint(1, 6)
            record = ActionRecord(action, outcome)
            if sum(outcome) != 7:
                paid, _ = yield_resources(state.board, state.resource_freqdeck, sum(outcome))
                cards += sum(paid.get(actor, ()))
        game.execute(action, action_record=record)
        if game.winning_color() or (rolls == horizon and action.action_type == T.END_TURN):
            return dict(points=get_actual_victory_points(state, actor), cards=cards, rolls=rolls)
        action = state.current_player().decide(game, game.playable_actions)
    raise ValueError("Simulation exceeded action limit")


def compare(game, chosen, samples=8, horizon=8):
    from experiments.midgame_world import sampled_game
    from hashlib import blake2b
    other = alternative(game, chosen)
    if not other or chosen not in game.playable_actions or chosen.color != Color.RED:
        return None
    pairs = []
    for i in range(samples):
        # The seed uses no future dice, secret deck order or opponent cards.
        key = f"review-1/{len(game.state.action_records)}/{i}"
        seed = int.from_bytes(blake2b(key.encode(), digest_size=8).digest(), "big")
        root = sampled_game(game, seed)
        pairs.append([play_line(root, a, seed, horizon) for a in (chosen, other)])
    return dict(pairs=pairs, horizon=horizon, other=site(game.state.board, other.value))
