from catanatron.models.player import Player
from catanatron.models.enums import ActionType, RESOURCES
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, get_visible_victory_points, player_num_resource_cards,
)
from bot import choose
from trade_policy import PublicSeat, TradeTable


def public_pickups(board, colors, recent_actions):
    """Soft evidence from up to one round. Never consult a private action result.

    A roll may have exhausted a supply, so projected payouts are estimates.
    Rewind public buildings to use the settlement/city actually there on the
    roll. Unknown losses can erase evidence, never reveal their resource.
    """
    holdings = {c: [0] * 5 for c in colors}
    buildings = board.buildings.copy()
    for a in recent_actions:
        if a.action_type == ActionType.BUILD_CITY:
            buildings[a.value] = (a.color, "SETTLEMENT")
        elif a.action_type == ActionType.BUILD_SETTLEMENT:
            buildings.pop(a.value, None)
    robber = board.robber_coordinate
    # The tile before the first move is unknown when that move predates this
    # short window. Skip those rolls instead of counting a blocked payout.
    if any(a.action_type == ActionType.MOVE_ROBBER for a in recent_actions):
        robber = None

    for a in reversed(recent_actions):
        cards = holdings[a.color]
        t, v = a.action_type, a.value
        if t == ActionType.ROLL and robber is not None:
            for coord, tile in board.map.land_tiles.items():
                if coord == robber or tile.number != sum(v):
                    continue
                i = RESOURCES.index(tile.resource)
                for n in tile.nodes.values():
                    if n in buildings:
                        owner, kind = buildings[n]
                        holdings[owner][i] += 2 if kind == "CITY" else 1
        elif t == ActionType.MOVE_ROBBER:
            robber, victim = v
            if victim:
                holdings[victim] = [max(0, n-1) for n in holdings[victim]]
        elif t == ActionType.DISCARD_RESOURCE:
            holdings[a.color] = [max(0, n-1) for n in cards]
        elif t in (ActionType.BUILD_SETTLEMENT, ActionType.BUILD_CITY,
                   ActionType.BUY_DEVELOPMENT_CARD, ActionType.BUILD_ROAD):
            costs = {ActionType.BUILD_SETTLEMENT: (1,1,1,1,0), ActionType.BUILD_CITY: (0,0,0,2,3),
                     ActionType.BUY_DEVELOPMENT_CARD: (0,0,1,1,1), ActionType.BUILD_ROAD: (1,1,0,0,0)}
            holdings[a.color] = [max(0, n-cost) for n,cost in zip(cards,costs[t])]
            if t in (ActionType.BUILD_SETTLEMENT, ActionType.BUILD_CITY):
                buildings[v] = (a.color, "CITY" if t == ActionType.BUILD_CITY else "SETTLEMENT")
        elif t == ActionType.PLAY_MONOPOLY:
            i = RESOURCES.index(v)
            for c in colors:
                if c != a.color:
                    cards[i] += holdings[c][i]
                    holdings[c][i] = 0
        elif t == ActionType.PLAY_YEAR_OF_PLENTY:
            for r in v:
                cards[RESOURCES.index(r)] += 1
        elif t == ActionType.MARITIME_TRADE:
            for r in v[:-1]:
                if r:
                    i = RESOURCES.index(r)
                    cards[i] = max(0, cards[i]-1)
            cards[RESOURCES.index(v[-1])] += 1
        elif t == ActionType.CONFIRM_TRADE:
            other = holdings[v[-1]]
            for i in range(5):
                change = v[i+5] - v[i]
                cards[i] = max(0, cards[i]+change)
                other[i] = max(0, other[i]-change)
    return holdings


class WinterPlayer(Player):
    LABEL = "Winter"

    def decide(self, game, playable_actions):
        state = game.state
        offered = False
        declined = []
        recent_actions = []
        turns_back = 0
        accepted = False
        for record in reversed(state.action_records):
            action = record.action
            if action.action_type == ActionType.END_TURN:
                turns_back += 1
                if turns_back > len(state.colors):
                    break
            elif action.action_type == ActionType.ACCEPT_TRADE:
                accepted = True
            elif action.action_type == ActionType.OFFER_TRADE:
                if action.color == self.color:
                    if turns_back == 0:
                        offered = True
                    elif not accepted:
                        declined.append(tuple(action.value))
                accepted = False
            if action.action_type in (ActionType.DISCARD_RESOURCE, ActionType.BUY_DEVELOPMENT_CARD):
                action = action._replace(value=None)
            recent_actions.append(action)
        proposing = not offered and any(a.action_type == ActionType.END_TURN for a in playable_actions)
        pickups = public_pickups(state.board, state.colors, recent_actions) if proposing else {}
        seats = tuple(PublicSeat(c, get_visible_victory_points(state, c),
                                 player_num_resource_cards(state, c), tuple(pickups.get(c, ()))) for c in state.colors)
        table = TradeTable(seats, state.colors[state.current_turn_index], tuple(declined),
                           get_actual_victory_points(state, self.color), game.vps_to_win,
                           tuple(state.resource_freqdeck))
        return choose(self.color, get_player_freqdeck(state, self.color), state.board,
                      playable_actions, offered, table)
