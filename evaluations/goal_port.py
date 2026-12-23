"""Compare a single accepted price with a self-funded settlement and port swap."""

from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck, player_key

from bots.endgame import rates
from bots.land_strategy import CITY, SETTLEMENT
from bots.practice import Expert
from bots.turn_search import fund


def independent_line(game, move):
    """Witness for declining an exact one-resource exchange on our own turn."""
    state, hero = game.state, move.color
    if (move.action_type != T.CONFIRM_TRADE or state.colors[state.current_turn_index] != hero
            or get_actual_victory_points(state, hero) >= game.vps_to_win - 2):
        return
    pay, receive = move.value[:5], move.value[5:10]
    if sum(receive) != 1 or not 2 <= sum(pay) <= 4 or max(pay) != sum(pay):
        return
    give, want = pay.index(max(pay)), receive.index(1)
    hand = get_player_freqdeck(state, hero)
    bank, board = state.resource_freqdeck, state.board
    if hand[give] < pay[give] or not bank[want] or give == want:
        return
    prices = rates(board, hero)
    swap = Action(hero, T.MARITIME_TRADE, (RESOURCES[give],) * pay[give]
                  + (None,) * (4 - pay[give]) + (RESOURCES[want],))
    if pay[give] == prices[give]:
        return (swap,)

    # Compare only a sole legal project, with no new roads or other deals.
    if pay[give] != 2 or not state.player_state[player_key(state, hero) + "_SETTLEMENTS_AVAILABLE"]:
        return
    sites = board.buildable_node_ids(hero)
    if len(sites) != 1 or sites[0] not in board.map.port_nodes.get(RESOURCES[give], ()):
        return
    spare = tuple(h - p for h, p in zip(hand, pay))
    if spare[want] < SETTLEMENT[want]:
        return  # The trade itself would save one of the settlement payments.
    after = tuple(h + n for h, n in zip(spare, receive))
    if fund(CITY, after, bank, prices, (0,) * 5):
        return  # Preserve the option of a city instead.
    if sum(max(0, n - h) for n, h in zip(SETTLEMENT, spare)) > 1:
        return
    project = fund(SETTLEMENT, spare, bank, prices, (0,) * 5)
    if not project or not project[1][want]:
        return
    steps = (Action(hero, T.BUILD_SETTLEMENT, sites[0]), swap)
    if project[2]:
        return (Action(hero, T.MARITIME_TRADE, project[2]),) + steps
    return steps


class Candidate(Expert):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type != T.CONFIRM_TRADE or len(playable_actions) != 2:
            return move
        cancel = next((a for a in playable_actions if a.action_type == T.CANCEL_TRADE), None)
        # Replan after cancellation. A newly acquired port can retain the
        # option of either resource until the next purchase is chosen.
        return cancel if cancel and independent_line(game, move) else move
