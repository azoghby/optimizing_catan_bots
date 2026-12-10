"""Winter's deterministic policy. All inputs belong to the acting seat."""
from itertools import combinations_with_replacement

from catanatron.models.enums import Action, ActionType as T, RESOURCES

CITY = (0, 0, 0, 2, 3)
SETTLEMENT = (1, 1, 1, 1, 0)
DEVELOPMENT = (0, 0, 1, 1, 1)


def choose(color, hand, board, actions, already_offered):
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
            return utility([h+i-j for h,i,j in zip(hand,v[:5],v[5:10])]) - utility(hand)
        if t == T.MARITIME_TRADE:
            return change([r for r in v[:-1] if r], [v[-1]])
        if t == T.DISCARD_RESOURCE:
            return change([v], [])
        if t == T.PLAY_YEAR_OF_PLENTY:
            return 12 + change([],v)
        if t == T.PLAY_MONOPOLY:
            return 12 + change([],[v])
        return {T.PLAY_KNIGHT_CARD:15, T.PLAY_ROAD_BUILDING:14, T.BUY_DEVELOPMENT_CARD:9,
                T.CONFIRM_TRADE:8, T.ROLL:7}.get(t,0)

    best = max(actions, key=score)
    if not already_offered and any(a.action_type == T.END_TURN for a in actions) and score(best) < 4:
        # Compare small bundles; compensate a partner for giving up extra cards.
        sizes = (1, 2)
        bundles = [b for n in sizes for b in combinations_with_replacement(range(5), n)]
        available = [b for b in bundles if all(b.count(i) <= hand[i] for i in b)]
        best_gain = max(.25, score(best))
        offer = None
        for give in available:
            for want in bundles:
                if set(give).intersection(want) or len(want) > len(give):
                    continue
                gain = change([RESOURCES[i] for i in give], [RESOURCES[i] for i in want])
                # Prefer simpler offers for marginal gains. A sweetener can help
                # when giving from a deep surplus and asking for scarce production.
                surplus = min(hand[i] - goal[i] for i in give)
                sweetener = .65 if len(give) > len(want) and surplus >= 3 else 0
                value = gain + sweetener - .4 * (len(want) - 1)
                if gain > .25 and value > best_gain:
                    best_gain = value
                    offer = tuple(give.count(i) for i in range(5)) + tuple(want.count(i) for i in range(5))
        if offer:
            return Action(color, T.OFFER_TRADE, offer)
    return best
