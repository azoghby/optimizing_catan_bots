"""Winter's deterministic policy. All inputs belong to the acting seat."""
from race_search import finish_risk
from turn_search import tactical_action
from development import development_scores
from intelligence import robber_scores
from land_strategy import CITY, SETTLEMENT, LandPlan
from trade_policy import PublicSeat, TradeTable, build_premium, hand_evaluator, propose, counteroffer

from catanatron.models.enums import Action, ActionType as T, RESOURCES


def choose(color, hand, board, actions, already_offered, trade_table=None):
    production = dict.fromkeys(RESOURCES, 0.)
    for node, (owner, building) in board.buildings.items():
        if owner == color:
            for resource, probability in board.map.node_production[node].items():
                production[resource] += probability * (2 if building == "CITY" else 1)

    if trade_table is None:
        # Standalone policy callers may supply only the board. Use the public
        # buildings as a conservative prior when hand counts aren't available.
        owners = sorted({owner for owner, _ in board.buildings.values()}, key=lambda c: c.name)
        trade_table = TradeTable(tuple(PublicSeat(c, 0, 3) for c in owners), None)

    land = LandPlan(color, hand, board, trade_table, production)
    goal, goals = land.goal, land.goals
    cards = development_scores(color, hand, board, actions, trade_table, production,
                               goals, land.road_value, land.road_distance)
    robber = (robber_scores(board, color, trade_table, goal, hand, actions)
              if actions[0].action_type == T.MOVE_ROBBER else {})

    if robber:
        for move, risk in finish_risk(board, color, trade_table, robber).items():
            robber[move] -= 28 * risk

    free_road = not trade_table.initial and all(a.action_type == T.BUILD_ROAD for a in actions)

    ports = board.get_player_port_resources(color)
    reserve_value = hand_evaluator(production, goals, ports)
    ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)

    def trade_value(cards):
        return reserve_value(cards) + build_premium(cards, goals, ratios)

    winning_costs = []
    if trade_table.own_points >= trade_table.target_points - 1:
        if land.settlements and land.cities < 4:
            winning_costs.append(CITY)
        if land.sites and land.settlements < 5:
            winning_costs.append(SETTLEMENT)

    def bank_gain(terms):
        after = hand.copy()
        for resource in terms[:-1]:
            if resource:
                after[RESOURCES.index(resource)] -= 1
        after[RESOURCES.index(terms[-1])] += 1
        value = trade_value(tuple(after)) - trade_value(tuple(hand))
        for cost in winning_costs:
            if all(h >= n for h, n in zip(after, cost)):
                return 99.
        # We can make the same exchange next turn. Preserve options for a
        # domestic deal or a different build after the dice, unless an exchange
        # is spendable now or brings an exposed hand under the discard limit.
        if sum(hand) <= trade_table.discard_limit and not any(
            all(h >= n for h, n in zip(after, cost)) and any(cost)
            for cost, _ in goals
        ):
            return min(value, -.1)
        return value

    def bank_equivalent(pay, get):
        exchanges = sum(n // (2 if r in ports else 3 if None in ports else 4)
                        for n, r in zip(pay, RESOURCES))
        return (exchanges >= sum(get) and trade_table.bank
                and all(n <= stock for n, stock in zip(get, trade_table.bank)))

    def response_gain(terms):
        receive, pay = terms[:5], terms[5:10]
        threat = trade_table.threat(trade_table.turn_color)
        if threat >= trade_table.target_points - 1 or bank_equivalent(pay, receive):
            return -1
        after = tuple(h+n-p for h,n,p in zip(hand, receive, pay))
        return trade_value(after) - trade_value(tuple(hand)) - (
            .8 if threat >= trade_table.target_points - 2 else .12) - trade_table.trade_risk(trade_table.turn_color, pay, receive)

    def confirmation_gain(terms):
        pay, receive, partner = terms[:5], terms[5:10], terms[-1]
        threat = trade_table.threat(partner)
        after = tuple(h-p+n for h,p,n in zip(hand, pay, receive))
        wins_now = any(all(n >= need for n,need in zip(after,cost)) for cost in winning_costs)
        if wins_now:
            return 100 - .02 * threat
        if threat >= trade_table.target_points - 1 or bank_equivalent(pay, receive):
            return -1
        gain = trade_value(after) - trade_value(tuple(hand))
        return gain - .02 * threat - .1 - trade_table.trade_risk(partner, pay, receive)

    def score(a):
        t, v = a.action_type, a.value
        if t == T.BUILD_ROAD:
            return land.score(a, free_road=free_road)
        if t in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
            return land.score(a)
        if t == T.MOVE_ROBBER:
            return robber[a]
        if a in cards:
            return cards[a]
        if t == T.ACCEPT_TRADE:
            return response_gain(v)
        if t == T.CONFIRM_TRADE:
            return confirmation_gain(v)
        if t == T.MARITIME_TRADE:
            return bank_gain(v)
        if t == T.DISCARD_RESOURCE:
            i = RESOURCES.index(v)
            marginal = (2 if hand[i] <= goal[i] else 0) + 1 / hand[i]
            return -marginal / (1 + 3 * production[v])
        return 7 if t == T.ROLL else 0

    best = max(actions, key=score)
    if best.action_type == T.REJECT_TRADE:
        terms = counteroffer(best.value, hand, response_gain, board, color, trade_table)
        if terms:
            return Action(color, T.COUNTER_TRADE, terms)
    if not already_offered and any(a.action_type == T.END_TURN for a in actions) and score(best) < 4:
        # If the bank already offers a profitable exchange, the domestic deal
        # has to improve on it. Building and card play retain their priorities.
        alternative = max(0., score(best)) if best.action_type == T.MARITIME_TRADE else 0.
        offer = propose(hand, trade_value, board, color, trade_table, alternative, winning_costs)
        if offer:
            best = Action(color, T.OFFER_TRADE, offer)
    return tactical_action(land, actions, best)
