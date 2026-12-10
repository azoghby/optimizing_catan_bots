"""Winter's deterministic policy. All inputs belong to the acting seat."""
from trade_policy import PublicSeat, TradeTable, hand_evaluator, propose, counteroffer

from catanatron.models.enums import Action, ActionType as T, RESOURCES

CITY = (0, 0, 0, 2, 3)
SETTLEMENT = (1, 1, 1, 1, 0)
DEVELOPMENT = (0, 0, 1, 1, 1)


def choose(color, hand, board, actions, already_offered, trade_table=None):
    production = dict.fromkeys(RESOURCES, 0.)
    for node, (owner, building) in board.buildings.items():
        if owner == color:
            for resource, probability in board.map.node_production[node].items():
                production[resource] += probability * (2 if building == "CITY" else 1)

    own = {node: building for node, (owner, building) in board.buildings.items() if owner == color}
    network = set(own).union(*board.find_connected_components(color))
    settlements = sum(b == "SETTLEMENT" for b in own.values())
    cities = len(own) - settlements
    resource_weight = dict(zip(RESOURCES, (1., 1., .85, 1.35, 1.23)))

    def site(node):
        return sum(resource_weight[r] * p / (1 + 6 * production[r]) for r, p in board.map.node_production[node].items())

    sites = board.buildable_node_ids(color)
    goals = [(DEVELOPMENT, 1.0)]
    if settlements and cities < 4:
        goals.append((CITY, 2.4))
    if sites and settlements < 5:
        goals.append((SETTLEMENT, 2.1))
    elif settlements < 5 and board.board_buildable_ids and board.buildable_edges(color):
        goals.append(((2, 2, 1, 1, 0), 1.8))

    def time_per_value(option):
        cost, benefit = option
        return sum(max(0, n-h) / (.08 + production[r])
                   for n,h,r in zip(cost,hand,RESOURCES)) / benefit
    goal, _ = min(goals, key=time_per_value)

    def road_value(edge):
        # Only count land newly reached by this road. Look one more empty
        # edge ahead, stopping at occupied intersections and existing roads.
        value = 0.
        for end in set(edge) - network - board.buildings.keys():
            if end in board.board_buildable_ids:
                value = max(value, site(end))
            for node in board.buildable_subgraph[end]:
                if (node not in network and node in board.board_buildable_ids
                        and board.get_edge_color((end, node)) is None):
                    value = max(value, .55 * site(node))
        return value

    def utility(cards):
        return sum((2 * min(n, need) + sum(1 / k for k in range(1, n+1))) /
                   (1 + 3 * production[r]) for n,need,r in zip(cards,goal,RESOURCES))

    def change(give, receive):
        after = hand.copy()
        for r in give:
            after[RESOURCES.index(r)] -= 1
        for r in receive:
            after[RESOURCES.index(r)] += 1
        return utility(after) - utility(hand)

    if trade_table is None:
        # Standalone policy callers may supply only the board. Use the public
        # buildings as a conservative prior when hand counts aren't available.
        owners = sorted({owner for owner, _ in board.buildings.values()}, key=lambda c: c.name)
        trade_table = TradeTable(tuple(PublicSeat(c, 0, 3) for c in owners), None)

    ports = board.get_player_port_resources(color)
    trade_value = hand_evaluator(production, goals, ports)

    winning_costs = []
    if trade_table.own_points >= trade_table.target_points - 1:
        if settlements and cities < 4:
            winning_costs.append(CITY)
        if sites and settlements < 5:
            winning_costs.append(SETTLEMENT)

    def bank_equivalent(pay, get):
        exchanges = sum(n // (2 if r in ports else 3 if None in ports else 4)
                        for n, r in zip(pay, RESOURCES))
        return (exchanges >= sum(get) and trade_table.bank
                and all(n <= stock for n, stock in zip(get, trade_table.bank)))

    def response_gain(terms):
        receive, pay = terms[:5], terms[5:10]
        threat = trade_table.points(trade_table.turn_color)
        if threat >= trade_table.target_points - 1 or bank_equivalent(pay, receive):
            return -1
        after = tuple(h+n-p for h,n,p in zip(hand, receive, pay))
        return trade_value(after) - trade_value(tuple(hand)) - (
            .8 if threat >= trade_table.target_points - 2 else .12)

    def confirmation_gain(terms):
        pay, receive, partner = terms[:5], terms[5:10], terms[-1]
        threat = trade_table.points(partner)
        after = tuple(h-p+n for h,p,n in zip(hand, pay, receive))
        wins_now = any(all(n >= need for n,need in zip(after,cost)) for cost in winning_costs)
        if wins_now:
            return 100 - .02 * threat
        if threat >= trade_table.target_points - 1 or bank_equivalent(pay, receive):
            return -1
        gain = trade_value(after) - trade_value(tuple(hand))
        return gain - .02 * threat - .1

    def score(a):
        t, v = a.action_type, a.value
        if t in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
            return (22 if t == T.BUILD_CITY else 21) + site(v)
        if t == T.BUILD_ROAD:
            expansion = road_value(v)
            if sites or not expansion or settlements >= 5:
                return expansion - 1
            return 3 + expansion
        if t == T.MOVE_ROBBER:
            tile = board.map.land_tiles[v[0]]
            pressure = sum((2 if board.buildings[n][1] == "CITY" else 1)
                           * (-2 if board.buildings[n][0] == color else 1)
                           for n in tile.nodes.values() if n in board.buildings)
            return (6 - abs(7 - tile.number) if tile.number else 0) * pressure + 2 * bool(v[1])
        if t == T.ACCEPT_TRADE:
            return response_gain(v)
        if t == T.CONFIRM_TRADE:
            return confirmation_gain(v)
        if t == T.MARITIME_TRADE:
            return change([r for r in v[:-1] if r], [v[-1]])
        if t == T.DISCARD_RESOURCE:
            return change([v], [])
        if t == T.PLAY_YEAR_OF_PLENTY:
            return 12 + change([],v)
        if t == T.PLAY_MONOPOLY:
            return 12 + change([],[v])
        return {T.PLAY_KNIGHT_CARD:15, T.PLAY_ROAD_BUILDING:14, T.BUY_DEVELOPMENT_CARD:9,
                T.ROLL:7}.get(t,0)

    best = max(actions, key=score)
    if best.action_type == T.REJECT_TRADE:
        terms = counteroffer(best.value, hand, response_gain, board, color, trade_table)
        if terms:
            return Action(color, T.COUNTER_TRADE, terms)
    if not already_offered and any(a.action_type == T.END_TURN for a in actions) and score(best) < 4:
        # If the bank already offers a profitable exchange, the domestic deal
        # has to improve on it. Building and card play retain their priorities.
        bank_gain = 0.
        if best.action_type == T.MARITIME_TRADE:
            cards = hand.copy()
            for resource in best.value[:-1]:
                if resource:
                    cards[RESOURCES.index(resource)] -= 1
            cards[RESOURCES.index(best.value[-1])] += 1
            bank_gain = max(0., trade_value(tuple(cards)) - trade_value(tuple(hand)))
        offer = propose(hand, trade_value, board, color, trade_table, bank_gain, winning_costs)
        if offer:
            return Action(color, T.OFFER_TRADE, offer)
    return best
