"""Evaluation-only trading partners. Every style observes public terms and board data."""
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import get_visible_victory_points, player_num_resource_cards

STYLES = ("normal", "premium", "cautious", "reluctant")


def styled_decision(style, player, game, actions):
    """Run the seated policy; vary only its willingness to accept or counter an offer."""
    action = player.decide(game, actions)
    if style == "normal" or action.action_type not in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
        return action
    state = game.state
    receive, pay = action.value[:5], action.value[5:10]
    if style == "reluctant":
        decline = sum(receive) <= sum(pay)
    elif style == "cautious":
        proposer = state.colors[state.current_turn_index]
        points = get_visible_victory_points(state, proposer)
        decline = points >= game.vps_to_win - 2 and all(
            points >= get_visible_victory_points(state, c) for c in state.colors)
    elif style == "wheat_premium":
        decline = pay[RESOURCES.index("WHEAT")] > 0 and sum(receive) <= sum(pay)
        if decline:
            # Ask for another copy of a card the proposer already advertised.
            # Only public total hand size is used to rule out an impossible bid.
            proposer = state.colors[state.current_turn_index]
            target = sum(pay) + 1
            if sum(receive) and target <= player_num_resource_cards(state, proposer):
                counter = list(receive)
                counter[max(range(5), key=counter.__getitem__)] += target - sum(receive)
                terms = tuple(counter) + tuple(pay)
                if terms != tuple(state.current_trade[:10]):
                    return Action(player.color, T.COUNTER_TRADE, terms)
    elif style == "premium":
        supply = {resource: 0 for resource in RESOURCES}
        for tile in state.board.map.land_tiles.values():
            if tile.resource:
                supply[tile.resource] += 6 - abs(7 - tile.number)
        scarce = min(supply.values())
        decline = sum(receive) <= sum(pay) and any(
            n and supply[r] == scarce for n, r in zip(pay, RESOURCES))
    else:
        raise ValueError(f"Unknown trading style {style}")
    return next(a for a in actions if a.action_type == T.REJECT_TRADE) if decline else action
