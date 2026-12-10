"""Winter's deterministic policy. All inputs belong to the acting seat."""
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

    def site(node):
        return sum(p / (1 + 4 * production[r]) for r, p in board.map.node_production[node].items())

    sites = board.buildable_node_ids(color)
    goals = [CITY, DEVELOPMENT]
    if sites:
        goals.insert(0, SETTLEMENT)
    def distance(cost):
        return sum(max(0, n-h) / (.12 + production[r]) for n,h,r in zip(cost,hand,RESOURCES))
    goal = min(goals, key=distance)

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
            nearby = {n for end in v if end not in board.buildings for n in board.buildable_subgraph[end]}
            return (1 if sites else 4) + max((site(n) for n in (nearby | set(v)) & board.board_buildable_ids), default=0)
        if t == T.MOVE_ROBBER:
            tile = board.map.land_tiles[v[0]]
            owners = [board.buildings[n][0] for n in tile.nodes.values() if n in board.buildings]
            return (6-abs(7-(tile.number or 7))) * (len(owners)-4*owners.count(color)) + bool(v[1])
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
        choices = [(change([give],[want]), i,j) for i,give in enumerate(RESOURCES) if hand[i]
                   for j,want in enumerate(RESOURCES) if i != j]
        if choices:
            gain,i,j = max(choices)
            if gain > .25 and gain > score(best):
                terms = [0]*10
                terms[i] = terms[5+j] = 1
                return Action(color,T.OFFER_TRADE,tuple(terms))
    return best
