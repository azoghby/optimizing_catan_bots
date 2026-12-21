"""Deterministic policy. All inputs belong to the acting seat."""
from dataclasses import replace
from .race_search import finish_risk
from .discard import choose_discard
from .turn_search import tactical_action
from .development import development_scores
from .intelligence import robber_scores
from .land_strategy import CITY, ROAD_SETTLEMENT, SETTLEMENT, LandPlan
from .trade_policy import PublicSeat, TradeTable, trade_evaluator, propose, counteroffer, contested_trade_cost, trade_defense

from catanatron.models.enums import Action, ActionType as T, RESOURCES


def choose(color, hand, board, actions, already_offered, trade_table=None, pressure=None):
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

    plan_type = trade_table.plan_type or LandPlan
    land = plan_type(color, hand, board, trade_table, production)
    if actions[0].action_type == T.DISCARD_RESOURCE and trade_table.discards_owed:
        return choose_discard(land, actions, trade_table.discards_owed)
    goal, goals = land.goal, land.goals
    cards = development_scores(color, hand, board, actions, trade_table, production,
                               goals, land.road_value, land.road_distance)
    if trade_table.plan_type:
        land.adjust_purchases(cards)
    robber = (robber_scores(board, color, trade_table, goal, hand, actions, pressure)
              if actions[0].action_type == T.MOVE_ROBBER else {})

    if robber:
        for move, risk in finish_risk(board, color, trade_table, robber).items():
            robber[move] -= 105 * risk

    free_road = not trade_table.initial and all(a.action_type == T.BUILD_ROAD for a in actions)

    ports = board.get_player_port_resources(color)
    trade_value = trade_evaluator(production, goals, ports, trade_table.bank)

    def after_build(build):
        # Reserve the exact cards before evaluating an offer. A new port,
        # extra production or a consumed settlement site changes what to ask for.
        trial = board.copy()
        if build.action_type == T.BUILD_CITY:
            cost = CITY
            trial.build_city(color, build.value)
        else:
            cost = SETTLEMENT
            trial.build_settlement(color, build.value)
        left = tuple(h - n for h, n in zip(hand, cost))
        income = production.copy()
        for r, probability in board.map.node_production[build.value].items():
            income[r] += probability
        plan = plan_type(color, left, trial, trade_table, income)
        stock = tuple(n + paid for n, paid in zip(trade_table.bank, cost))
        return cost, left, trade_evaluator(income, plan.goals, plan.ports, stock)

    # Reconstruct the affordable point build during confirmation. The board
    # and our hand have stayed fixed while the other seats answered the offer.
    reserved = None
    if any(a.action_type == T.CONFIRM_TRADE for a in actions):
        builds = []
        if land.cities < 4 and all(h >= n for h, n in zip(hand, CITY)):
            builds.extend(Action(color, T.BUILD_CITY, n) for n, kind in land.own.items() if kind == "SETTLEMENT")
        if land.settlements < 5 and all(h >= n for h, n in zip(hand, SETTLEMENT)):
            builds.extend(Action(color, T.BUILD_SETTLEMENT, n) for n in land.sites)
        if builds:
            reserved = after_build(max(builds, key=land.score))

    winning_costs = []
    if trade_table.own_points >= trade_table.target_points - 1:
        if land.settlements and land.cities < 4:
            winning_costs.append(CITY)
        if land.sites and land.settlements < 5:
            winning_costs.append(SETTLEMENT)
        elif land.settlements < 5:
            expansion = land.expansion_cost()
            if expansion:
                winning_costs.append(expansion)

    if trade_table.own_points + 2 >= trade_table.target_points and land.award_cost:
        winning_costs.append(land.award_cost)

    ratios = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)

    def payable(cards, cost):
        missing = [max(0, need - held) for need, held in zip(cost, cards)]
        if trade_table.bank and any(n > stock for n, stock in zip(missing, trade_table.bank)):
            return False
        return sum(missing) <= sum(max(0, h - n) // rate for h, n, rate in zip(cards, cost, ratios))

    # Keep a copy of the export if the settlement itself needs it. With four
    # sheep and no brick, one *more* sheep can fund a 4:1 and still leave the
    # sheep for the house. The same calculation handles real 2:1 and 3:1 ports.
    def conversion_targets(followup=False):
        points = [(cost, benefit) for cost, benefit in goals if cost in (SETTLEMENT, CITY)]
        if any(payable(hand, cost) for cost, _ in points):
            return ()
        if followup:
            return points
        return [(cost, benefit) for cost, benefit in points
                if any(h >= n and (h - n + 1) % rate == 0
                       for h, n, rate in zip(hand, cost, ratios))]

    def funded_build(cards, targets):
        return max((3 * benefit - sum(max(0, n - h) for h, n in zip(cards, cost))
                    for cost, benefit in targets if payable(cards, cost)), default=0.)

    def keeps_expansion(cards):
        return payable(cards, ROAD_SETTLEMENT) or (land.settlements and land.cities < 4 and payable(cards, CITY))

    reserve_route = (not land.sites and land.settlements < 5
                     and all(h >= n for h, n in zip(hand, ROAD_SETTLEMENT))
                     and land.expansion_cost() == ROAD_SETTLEMENT)

    def active_trade_value(cards):
        if reserve_route and not keeps_expansion(cards):
            return float("-inf")
        return trade_value(cards)

    def plenty_can_fund(cards, cost):
        missing = tuple(max(0, n - h) for n, h in zip(cost, cards))
        return (sum(missing) <= 2 and
                all(n <= b for n, b in zip(missing, trade_table.bank or (19,) * 5)))

    def plenty_trade_value():
        # Trading can save the card entirely or change which two resources we
        # draw. Protect the best reachable point build through counteroffers.
        cost = max((option for option in goals if option[0] in (CITY, SETTLEMENT)
                    and plenty_can_fund(hand, option[0])),
                   key=lambda option: option[1], default=None)
        if not cost:
            return trade_value
        target = cost[0]
        def value(after):
            if not plenty_can_fund(after, target):
                return float("-inf")
            saves_card = all(h >= n for h, n in zip(after, target))
            return trade_value(after) + 2.5 * saves_card
        return value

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

    site_cost = (contested_trade_cost(board, color, trade_table)
                 if any(a.action_type == T.REJECT_TRADE for a in actions) else None)

    defense = trade_defense(board, trade_table) if site_cost else None

    def race_cost(threat, safe, capture_gain):
        # A small gain for a trailing player is different from financing
        # two points for a leader, especially if we lose the award ourselves.
        pressure = threat - (trade_table.target_points - 2)
        urgency = min(1., max(0., 1 + pressure))
        award_cost = 2 * urgency + 4 * (board.road_color == color)
        return award_cost * capture_gain + (0 if safe else 2 * max(0., pressure))

    def race_gain(partner, after, gain):
        # A scarce card is valuable in reserve, but a front-runner may spend
        # our payment first. Preserve the full value of newly enabled plans.
        if not trade_table.defend_road_trades or gain <= 0:
            return gain
        pressure = trade_table.leader_pressure(partner)
        if not pressure or any(any(cost) and payable(after, cost) and not payable(hand, cost)
                               for cost, _ in goals):
            return gain
        # A net card premium retains value even before it funds a build.
        premium = max(0, sum(after) - sum(hand))
        return gain / (1 + 2 * pressure / (1 + premium))

    def response_gain(terms):
        receive, pay = terms[:5], terms[5:10]
        threat = trade_table.threat(trade_table.turn_color)
        if bank_equivalent(pay, receive):
            return -1
        after = tuple(h+n-p for h,n,p in zip(hand, receive, pay))
        safe, finish_gain, capture_gain = defense(tuple(receive), tuple(pay)) if defense else (False, 0., 0.)
        if not trade_table.defend_road_trades and threat >= trade_table.target_points - 1:
            # A premium that leaves the active seat unable to score may be
            # worth taking when it funds our own point build.
            if not safe or not any(benefit > 1 and payable(after, cost) and not payable(hand, cost)
                                   for cost, benefit in goals):
                return -1
        risk = trade_table.trade_risk(trade_table.turn_color, pay, receive)
        if trade_table.defend_road_trades:
            # Score each price independently. Asking for a brick back can
            # remove the very road line the original offer would enable.
            risk += race_cost(threat, safe, capture_gain)
            # We can only spend on our next turn. Discount a newly funded
            # finish if this deal could cost us the award before then.
            if (winning_costs and not any(payable(hand, cost) for cost in winning_costs)
                    and any(payable(after, cost) for cost in winning_costs)):
                award_loss = capture_gain if board.road_color == color else 0.
                risk -= 3 * (1 - finish_gain) * (1 - award_loss)
        if site_cost:
            risk += site_cost(pay, receive)
        margin = .8 if threat >= trade_table.target_points - 2 else .12
        gain = race_gain(trade_table.turn_color, after, trade_value(after) - trade_value(tuple(hand)))
        if trade_table.playable_hidden and max(receive) >= 3:
            from .endgame import monopoly_loss
            risk += monopoly_loss(board, trade_table, receive, pay, after, trade_value)
        return gain - margin - risk - 20 * finish_gain

    def confirmation_gain(terms):
        pay, receive, partner = terms[:5], terms[5:10], terms[-1]
        threat = trade_table.threat(partner)
        after = tuple(h-p+n for h,p,n in zip(hand, pay, receive))
        wins_now = any(payable(after, cost) for cost in winning_costs)
        if wins_now:
            return 100 - .02 * threat
        if bank_equivalent(pay, receive):
            return -1
        if not trade_table.defend_road_trades and threat >= trade_table.target_points - 1:
            return -1
        risk = trade_table.trade_risk(partner, pay, receive)
        if trade_table.check_partner_hands or trade_table.defend_road_trades:
            # Reverse the price to assess the recipient, after protecting our own finish.
            partner_defense = trade_defense(board, replace(trade_table, turn_color=partner))
            exposure = partner_defense(tuple(receive), tuple(pay)) if partner_defense else (False, 0., 0.)
            safe, finish_gain, capture_gain = exposure
            if trade_table.defend_road_trades:
                risk += race_cost(threat, safe, capture_gain) + 20 * finish_gain
            elif finish_gain >= .15:
                return -1
        if trade_table.followup_offer and not funded_build(after, conversion_targets(followup=True)):
            return -1
        if reserved:
            cost, left, value = reserved
            if any(p > h for p, h in zip(pay, left)):
                return -1
            gain = value(tuple(h - n for h, n in zip(after, cost))) - value(left)
        else:
            value = plenty_trade_value() if trade_table.can_play_plenty else active_trade_value
            gain = value(after) - value(tuple(hand))
            if not trade_table.can_play_plenty:
                gain += funded_build(after, conversion_targets(followup=already_offered))
        return race_gain(partner, after, gain) - .02 * threat - .1 - risk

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
    can_offer = not already_offered and any(a.action_type == T.END_TURN for a in actions)
    if (can_offer and best.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT)
            and trade_table.own_points + 1 < trade_table.target_points):
        cost = CITY if best.action_type == T.BUILD_CITY else SETTLEMENT
        if sum(hand) > sum(cost):
            _, left, value = after_build(best)
            offer = propose(left, value, board, color, trade_table, 0., own_hand=hand)
            if offer:
                best = Action(color, T.OFFER_TRADE, offer)
    elif (can_offer and best.action_type == T.PLAY_YEAR_OF_PLENTY
          and trade_table.own_points + 1 < trade_table.target_points):
        offer = propose(hand, plenty_trade_value(), board, color, trade_table, 0.)
        if offer:
            best = Action(color, T.OFFER_TRADE, offer)
    elif can_offer and score(best) < 4:
        # If the bank already offers a profitable exchange, the domestic deal
        # has to improve on it. Building and card play retain their priorities.
        alternative = max(0., score(best)) if best.action_type == T.MARITIME_TRADE else 0.
        offer = propose(hand, active_trade_value, board, color, trade_table, alternative)
        if offer:
            best = Action(color, T.OFFER_TRADE, offer)
    followup = trade_table.confirmed_offer and any(a.action_type == T.END_TURN for a in actions)
    if (can_offer or followup) and best.action_type in (T.END_TURN, T.BUILD_ROAD, T.MARITIME_TRADE,
                                           T.BUY_DEVELOPMENT_CARD, T.OFFER_TRADE):
        targets = conversion_targets(followup=followup)
        if targets:
            # Negotiate once, before spending the card that makes the line
            # possible. A direct request for the missing card competes with
            # topping up an export. Both must lead to a funded build today.
            def conversion_value(cards):
                funded = funded_build(cards, targets)
                if not funded:
                    return active_trade_value(cards) if tuple(cards) == tuple(hand) else float("-inf")
                return active_trade_value(cards) + funded

            terms = best.value if best.action_type == T.OFFER_TRADE else ()
            # Keep an already fundable premium: the extra card can buy the
            # partner's consent. Revisit complex 2-for-2 terms and deals that
            # leave the build unfunded.
            sufficient = terms and min(sum(terms[:5]), sum(terms[5:])) == 1 and funded_build(
                tuple(h - p + r for h, p, r in zip(hand, terms[:5], terms[5:])), targets)
            if not sufficient:
                offer = propose(hand, conversion_value, board, color, trade_table, 0., single=True)
                if offer:
                    best = Action(color, T.OFFER_TRADE, offer)
    if (can_offer and winning_costs and best.action_type in (T.END_TURN, T.BUY_DEVELOPMENT_CARD,
            T.BUILD_ROAD, T.MARITIME_TRADE, T.OFFER_TRADE)
            and not any(payable(hand, cost) for cost in winning_costs)):
        # Prefer a realistic opening offer that buys the
        # last point over a speculative draw or a merely profitable proposal.
        offer = propose(hand, trade_value, board, color, trade_table, 0.,
                        finishing=lambda cards: any(payable(cards, cost) for cost in winning_costs))
        if offer:
            best = Action(color, T.OFFER_TRADE, offer)
    return tactical_action(land, actions, best)
