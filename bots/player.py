from dataclasses import replace

from catanatron.models.player import Player
from catanatron.models.enums import ActionType, RESOURCES
from catanatron.state_functions import (
    get_dev_cards_in_hand, get_longest_road_length, get_played_dev_cards, player_key, player_can_play_dev,
    get_actual_victory_points, get_player_freqdeck, get_visible_victory_points, player_num_resource_cards,
)
from .bot import choose
from .card_memory import HandMemory
from .intelligence import expected_hidden_points, build_forecast, production_rates, race_bonus, reconcile_points
from .trade_policy import PublicSeat, TradeTable, expected_hand


def public_pickups(board, colors, recent_actions, from_setup=False):
    """Soft evidence from recent rounds. Never consult a private action result.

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

    setup_houses = {c: 0 for c in colors}
    setup_roads = 0
    free_roads = 0
    for a in reversed(recent_actions):
        cards = holdings[a.color]
        t, v = a.action_type, a.value
        if t == ActionType.PLAY_ROAD_BUILDING:
            free_roads = 2
        elif t == ActionType.BUILD_ROAD and (free_roads or from_setup):
            if from_setup:
                setup_roads += 1
                from_setup = setup_roads < 2 * len(colors)
            else:
                free_roads -= 1
            continue
        else:
            free_roads = 0
        if from_setup and t == ActionType.BUILD_SETTLEMENT:
            buildings[v] = (a.color, "SETTLEMENT")
            setup_houses[a.color] += 1
            if setup_houses[a.color] == 2:
                for tile in board.map.adjacent_tiles[v]:
                    if tile.resource:
                        cards[RESOURCES.index(tile.resource)] += 1
            continue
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


def unseen_development(state, observer):
    """Only public plays and the observer's own cards leave the pool."""
    composition = (("KNIGHT", 14), ("VICTORY_POINT", 5), ("ROAD_BUILDING", 2),
                   ("MONOPOLY", 2), ("YEAR_OF_PLENTY", 2))
    unseen = []
    for card, initial in composition:
        count = initial - get_dev_cards_in_hand(state, observer, card)
        if card != "VICTORY_POINT":
            count -= sum(get_played_dev_cards(state, c, card) for c in state.colors)
        unseen.append(count)
    return tuple(unseen)


class BotPlayer(Player):
    LABEL = "v_17"
    compare_port_city = False
    card_port_builds = False
    remember_terms = False
    learned_counter = False
    infer_knights = False

    defend_road_trades = False
    rank_by_preferences = False
    endgame_checks = False

    def decide(self, game, playable_actions):
        if len(playable_actions) == 1 and playable_actions[0].action_type not in (
                ActionType.END_TURN, ActionType.REJECT_TRADE):
            return playable_actions[0]
        state = game.state
        offers_this_turn = []
        confirmed_this_turn = ()
        declined = []
        recent_actions = []
        turns_back = 0
        accepted = False
        for record in reversed(state.action_records):
            action = record.action
            if action.action_type == ActionType.END_TURN:
                turns_back += 1
                if turns_back > 2 * len(state.colors):
                    break
            elif action.action_type == ActionType.CONFIRM_TRADE and not turns_back and action.color == self.color:
                confirmed_this_turn = tuple(action.value[:10])
            elif action.action_type == ActionType.ACCEPT_TRADE:
                accepted = True
            elif action.action_type == ActionType.OFFER_TRADE:
                if action.color == self.color:
                    if turns_back == 0:
                        offers_this_turn.append(tuple(action.value))
                    elif turns_back <= len(state.colors) and not accepted:
                        declined.append(tuple(action.value))
                accepted = False
            if action.action_type in (ActionType.DISCARD_RESOURCE, ActionType.BUY_DEVELOPMENT_CARD):
                action = action._replace(value=None)
            recent_actions.append(action)
        from_setup = (len(recent_actions) == len(state.action_records) and recent_actions
                      and recent_actions[-1].action_type == ActionType.BUILD_SETTLEMENT)
        pickups = public_pickups(state.board, state.colors, recent_actions, from_setup)
        own_hand = get_player_freqdeck(state, self.color)
        sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
        knight_odds = {}
        responses = {}
        preferences = {}
        means = {}
        worlds = ()
        seat_worlds = {}
        if state.action_records and state.action_records[0].action.action_type == ActionType.BUILD_SETTLEMENT:
            memory = getattr(self, "_hand_memory", None)
            if memory is None or not memory.matches(game):
                memory = self._hand_memory = HandMemory(game, self.color)
            memory.read(game)
            responses = memory.trade_responses
            if self.rank_by_preferences:
                preferences = memory.preferences
            if self.infer_knights:
                knight_odds = memory.knights.odds
            tactical_hands = any(a.action_type in (ActionType.MOVE_ROBBER, ActionType.PLAY_MONOPOLY)
                                 for a in playable_actions)
            if any(a.action_type == ActionType.REJECT_TRADE for a in playable_actions):
                proposer = state.colors[state.current_turn_index]
                gap = game.vps_to_win - get_visible_victory_points(state, proposer)
                held = get_dev_cards_in_hand(state, proposer)
                tactical_hands |= gap <= (4 + held if self.defend_road_trades else 2 + min(1, held))
            if self.defend_road_trades or getattr(self, "check_partner_hands", False):
                tactical_hands |= any(a.action_type == ActionType.CONFIRM_TRADE for a in playable_actions)
            means, worlds, seat_worlds = memory.posterior(own_hand, sizes, tactical_hands)
        rates = production_rates(state.board, state.colors)
        seats = []
        for color in state.colors:
            key = player_key(state, color)
            size = sizes[color]
            evidence = tuple(pickups[color])
            holdings = expected_hand(evidence, size, [r + .04 for r in rates[color]])
            if color in means and sum(means[color]) > 0:
                total = sum(means[color])
                holdings = tuple(.97 * n * size / total + .03 * prior
                                 for n, prior in zip(means[color], holdings))
            seats.append(PublicSeat(color, get_visible_victory_points(state, color), size, evidence,
                                    holdings, get_played_dev_cards(state, color, "KNIGHT"),
                                    get_longest_road_length(state, color),
                                    state.player_state[f"{key}_HAS_ARMY"],
                                    state.player_state[f"{key}_HAS_ROAD"],
                                    get_dev_cards_in_hand(state, color),
                                    knight_odds=knight_odds.get(color, 1.) if color != self.color else 1.,
                                    hand_worlds=seat_worlds.get(color, ()),
                                    preferences=preferences.get(color),
                                    trade_responses=tuple(responses.get(color, (0., 0.)))))
        army_target = next((s.knights + 1 for s in seats if s.has_army), 3)
        road_target = next((s.road_length + 1 for s in seats if s.has_road), 5)
        recent_buyers = {a.color for a in recent_actions if a.action_type == ActionType.BUY_DEVELOPMENT_CARD}
        unseen = unseen_development(state, self.color)
        rivals = [s for s in seats if s.color != self.color and s.dev_count]
        hidden_points = {
            s.color: expected_hidden_points(s, s.color in recent_buyers,
                                            get_played_dev_cards(state, s.color), game.vps_to_win,
                                            unseen if self.infer_knights else ())
            for s in rivals
        }
        if rivals and self.infer_knights:
            hidden_points = reconcile_points(hidden_points, rivals, unseen, game.vps_to_win)
        evaluated = []
        consider_block = playable_actions[0].action_type == ActionType.MOVE_ROBBER
        for s in seats:
            rate = rates[s.color]
            hidden = hidden_points.get(s.color)
            bonus = race_bonus(s, rate, army_target, road_target,
                               bool(state.board.buildable_node_ids(s.color)), hidden)
            forecast = None
            if consider_block or s.points + bonus >= game.vps_to_win - 4:
                forecast = build_forecast(state.board, s, rate, road_target)
                # Replace generic credit for an unseen hand / near-road with
                # credit for what its mix can actually buy on this board.
                bonus += .70 * (forecast.readiness - min(.65, .08 * s.hand_size))
            evaluated.append(replace(s, race_bonus=bonus, forecast=forecast))
        seats = tuple(evaluated)
        confirmed = ()
        if confirmed_this_turn and len(offers_this_turn) == 1:
            confirmed = confirmed_this_turn if self.remember_terms else offers_this_turn[0]
            if confirmed != offers_this_turn[0]:
                declined.append(offers_this_turn[0])
        playable_hidden = None
        if self.endgame_checks and any(a.action_type == ActionType.REJECT_TRADE for a in playable_actions):
            proposer = state.colors[state.current_turn_index]
            playable_hidden = get_dev_cards_in_hand(state, proposer)
            for prior in recent_actions:
                if prior.action_type == ActionType.END_TURN:
                    break
                if prior.color == proposer:
                    if prior.action_type.name.startswith("PLAY_"):
                        playable_hidden = 0
                        break
                    if prior.action_type == ActionType.BUY_DEVELOPMENT_CARD:
                        playable_hidden = max(0, playable_hidden - 1)
        table = TradeTable(seats, state.colors[state.current_turn_index], tuple(declined),
                           get_actual_victory_points(state, self.color), game.vps_to_win,
                           tuple(state.resource_freqdeck), get_dev_cards_in_hand(state, self.color, "KNIGHT"),
                           state.is_initial_build_phase, unseen, worlds, state.discard_limit,
                           state.discard_counts[state.color_to_index[self.color]], state.free_roads_available,
                           player_can_play_dev(state, self.color, "YEAR_OF_PLENTY"),
                           confirmed,
                           len(offers_this_turn) >= 2, self.compare_port_city, self.card_port_builds, self.learned_counter,
                           defend_road_trades=self.defend_road_trades, endgame=self.endgame_checks,
                           playable_hidden=playable_hidden, plan_blocks=getattr(self, "plan_blocks", False))
        return self.select_move(self.color, own_hand, state.board,
                                playable_actions, bool(offers_this_turn), table)

    @staticmethod
    def select_move(color, hand, board, actions, offered, table):
        return choose(color, hand, board, actions, offered, table)
