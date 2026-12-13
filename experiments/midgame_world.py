"""Paired full-game continuations from the midgame acting seat's information."""
from collections import Counter
from random import Random

from catanatron.game import TURNS_LIMIT, is_valid_action
from catanatron.models.actions import generate_playable_actions
from catanatron.models.decks import starting_devcard_bank, starting_resource_bank
from catanatron.models.enums import ActionRecord, ActionType as T, DEVELOPMENT_CARDS, RESOURCES
from catanatron.state_functions import (
    get_dev_cards_in_hand, get_played_dev_cards, get_player_freqdeck,
    get_visible_victory_points, player_key, player_num_resource_cards,
)
from bots.card_memory import HandMemory
from evaluations.eval_trade_styles import STYLES, styled_decision


def _resource_sample(game, hero, rivals, rng):
    state = game.state
    own = get_player_freqdeck(state, hero)
    sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
    stock = [total - bank - held for total, bank, held
             in zip(starting_resource_bank(), state.resource_freqdeck, own)]
    if min(stock) < 0 or sum(stock) != sum(sizes[c] for c in rivals):
        raise ValueError("Public stock and hand sizes disagree")
    if state.action_records and state.action_records[0].action.action_type == T.BUILD_SETTLEMENT:
        memory = HandMemory(game, hero)
        memory.read(game)
        means, _, worlds = memory.posterior(own, sizes, True)
        distances = [sum(abs(available - sum(worlds[c][k][i] for c in rivals))
                         for i, available in enumerate(stock))
                     for k in range(len(worlds[rivals[0]]))]
        index = rng.choices(range(len(distances)), [2 ** (min(distances) - d) for d in distances])[0]
        sampled = {c: list(worlds[c][index]) for c in rivals}
    else:
        # Resumed games can have a checkpoint without opening placements.
        cards = [i for i, n in enumerate(stock) for _ in range(n)]
        rng.shuffle(cards)
        sampled = {}
        for c in rivals:
            hand, cards = cards[:sizes[c]], cards[sizes[c]:]
            sampled[c] = [hand.count(i) for i in range(5)]
        return sampled

    # Preserve the chosen particle's correlations, changing the minimum number
    # of resource identities necessary to match the publicly visible bank.
    delta = [n - sum(sampled[c][i] for c in rivals) for i, n in enumerate(stock)]
    while max(delta) > 0:
        add = delta.index(max(delta))
        remove = delta.index(min(delta))
        candidates = [c for c in rivals if sampled[c][remove]]
        weights = [(.2 + max(0., sampled[c][remove] - means[c][remove])) *
                   (.2 + max(0., means[c][add] - sampled[c][add])) for c in candidates]
        recipient = rng.choices(candidates, weights)[0]
        sampled[recipient][remove] -= 1
        sampled[recipient][add] += 1
        delta[remove] += 1
        delta[add] -= 1
    return sampled


def _redact(record, hero):
    action = record.action
    if action.color != hero and action.action_type in (T.BUY_DEVELOPMENT_CARD, T.DISCARD_RESOURCE):
        return ActionRecord(action._replace(value=None), None)
    if action.color != hero and action.action_type == T.MOVE_ROBBER and action.value[1] != hero:
        return ActionRecord(action, None)
    return record


def sampled_game(game, seed):
    """Replace hidden hands and deck; legal root actions and public stock are fixed."""
    state = game.state
    hero = state.current_color()
    if hero != state.colors[state.current_turn_index] or state.is_resolving_trade:
        raise ValueError("Sample own-turn choices before an offer or after negotiation")
    rivals = [c for c in state.colors if c != hero]
    rng = Random(seed)
    hands = _resource_sample(game, hero, rivals, rng)
    branch = game.copy()
    sim = branch.state
    sim.action_records = [_redact(r, hero) for r in state.action_records]
    unseen = Counter(starting_devcard_bank())
    for card in DEVELOPMENT_CARDS:
        unseen[card] -= get_dev_cards_in_hand(state, hero, card)
        unseen[card] -= sum(get_played_dev_cards(state, c, card) for c in state.colors)
    if any(n < 0 for n in unseen.values()):
        raise ValueError("Public development supply is inconsistent")
    deck = list(unseen.elements())
    counts = [get_dev_cards_in_hand(state, c) for c in rivals]
    # Condition the joint draw on the public fact that nobody has won yet.
    for _ in range(10000):
        rng.shuffle(deck)
        offset = 0
        dealt = []
        for c, n in zip(rivals, counts):
            cards = Counter(deck[offset:offset + n])
            if cards["VICTORY_POINT"] + get_visible_victory_points(state, c) >= game.vps_to_win:
                break
            dealt.append(cards)
            offset += n
        if len(dealt) == len(rivals):
            break
    else:
        raise ValueError("Could not draw a nonterminal development-card allocation")
    sim.development_listdeck = deck[offset:]
    for color, cards in zip(rivals, dealt):
        key = player_key(sim, color)
        for resource, n in zip(RESOURCES, hands[color]):
            sim.player_state[f"{key}_{resource}_IN_HAND"] = n
        for card in DEVELOPMENT_CARDS:
            sim.player_state[f"{key}_{card}_IN_HAND"] = cards[card]
            if card != "VICTORY_POINT":
                sim.player_state[f"{key}_{card}_OWNED_AT_START"] = cards[card] > 0
        sim.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] = (
            get_visible_victory_points(sim, color) + cards["VICTORY_POINT"])
    branch.random = sim.random = Random(seed ^ 0x8644)
    branch.playable_actions = generate_playable_actions(sim)
    return branch


def branch_wins(game, actions, seed, *, policy_cls=None, on_finish=None):
    """Play each first move through to a winner in the same sampled world."""
    if policy_cls is None:
        from bots.player import BotPlayer as policy_cls
    root = sampled_game(game, seed)
    hero = root.state.current_color()
    rng = Random(seed ^ 0x9156)
    styles = {c: rng.choice(STYLES) if c != hero else "normal" for c in root.state.colors}
    results = []
    for first in actions:
        branch = root.copy()
        state = branch.state
        if first.color != hero or not is_valid_action(branch.playable_actions, state, first):
            raise ValueError(f"Invalid simulated root action {first}")
        state.players = [policy_cls(c) for c in state.colors]
        branch.random = state.random = Random(seed ^ 0x8644)
        dice = Random(seed ^ 0x1753)
        move = first
        while state.num_turns < TURNS_LIMIT:
            record = ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6))) if move.action_type == T.ROLL else None
            branch.execute(move, action_record=record)
            winner = branch.winning_color()
            if winner is not None:
                if on_finish is not None:
                    on_finish(first, branch)
                results.append(int(winner == hero))
                break
            actor = state.current_player()
            move = styled_decision(styles[actor.color], actor, branch, branch.playable_actions)
        else:
            raise RuntimeError("Unfinished midgame continuation")
    return results
