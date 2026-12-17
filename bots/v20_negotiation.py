"""Fast trade negotiation and alternative self-play policies."""
from itertools import combinations_with_replacement

from catanatron.game import is_valid_action
from catanatron.models.decks import starting_resource_bank
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import (get_actual_victory_points, get_player_freqdeck,
    get_visible_victory_points, player_num_resource_cards)

from .land_strategy import CITY, SETTLEMENT
from .v20_7 import Fast27


def possible(state, color, hand, ask):
    if any(n > total - bank - own for n, total, bank, own in
           zip(ask, starting_resource_bank(), state.resource_freqdeck, hand, strict=True)):
        return False
    return any(player_num_resource_cards(state, c) >= sum(ask) for c in state.colors if c != color)


def revised_terms(hand, cost, prior, rates):
    missing = tuple(max(0, n-h) for h, n in zip(hand, cost))
    if sum(missing) != 1:
        return
    spare = [i for i, n in enumerate(hand) if n > cost[i]]
    for size in (1, 2):
        for bundle in combinations_with_replacement(spare, size):
            pay = tuple(bundle.count(i) for i in range(5))
            if any(h-p < n for p,h,n in zip(pay, hand, cost) if p):
                continue
            if any(n >= rate for n,rate in zip(pay, rates)):
                continue
            terms = pay + missing
            if terms != prior:
                yield terms


def revise(game, base):
    state, color = game.state, base.color
    if base.action_type not in (T.END_TURN, T.BUILD_ROAD, T.BUY_DEVELOPMENT_CARD, T.MARITIME_TRADE):
        return base
    if len(state.colors) != 4 or game.vps_to_win != 10 or state.is_initial_build_phase:
        return base
    recent = []
    for r in reversed(state.action_records):
        if r.action.action_type == T.END_TURN:
            break
        recent.append(r.action)
    if len(recent) < 4 or any(a.action_type != T.REJECT_TRADE for a in recent[:3]):
        return base
    offers = [a for a in recent if a.action_type == T.OFFER_TRADE]
    if len(offers) != 1 or recent[3] != offers[0] or offers[0].color != color:
        return base
    points = get_actual_victory_points(state, color)
    if points >= 8 or any(get_visible_victory_points(state,c) >= 8 for c in state.colors if c != color):
        return base
    board = state.board
    own = [kind for c, kind in board.buildings.values() if c == color]
    costs = []
    if "SETTLEMENT" in own and own.count("CITY") < 4:
        costs.append(CITY)
    if own.count("SETTLEMENT") < 5 and board.buildable_node_ids(color):
        costs.append(SETTLEMENT)
    hand = get_player_freqdeck(state, color)
    ports = board.get_player_port_resources(color)
    rates = [2 if r in ports else 3 if None in ports else 4 for r in RESOURCES]
    for cost in costs:
        if sum(max(0,h-n)//k for h,n,k in zip(hand,cost,rates)) >= sum(max(0,n-h) for h,n in zip(hand,cost)):
            return base
    from evaluations.v18_trades import offer_features
    terms = list(dict.fromkeys(t for cost in costs
                               for t in revised_terms(hand, cost, tuple(offers[0].value), rates)
                               if possible(state, color, hand, t[5:])))
    if not terms:
        return base
    history = [(a.color.name, a.action_type.name, list(a.value) if a.action_type == T.OFFER_TRADE else None)
               for a in (r.action for r in state.action_records)]
    others = [c.name for c in state.colors if c != color]
    rows = [x for t in terms for x in offer_features(history, color.name, t, others)]
    chances = Fast27.predict(rows)[:, 2].reshape(-1, 3).max(axis=1)
    scores = [p / sum(t[:5]) for p,t in zip(chances, terms)]
    i = max(range(len(scores)), key=scores.__getitem__)
    move = Action(color, T.OFFER_TRADE, terms[i])
    return move if scores[i] >= .1 and is_valid_action(game.playable_actions, state, move) else base


class Retry(Fast27):
    def decide(self, game, playable_actions):
        return revise(game, super().decide(game, playable_actions))


class Credible(Fast27):
    """Remove unaffordable counteroffers and retain the price actually agreed."""
    remember_terms = True

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type != T.COUNTER_TRADE:
            return move
        state = game.state
        hand = get_player_freqdeck(state, self.color)
        # The proposer must have both the originally advertised cards and
        # the requested counter price in the same hand before execution.
        required = tuple(max(a,b) for a,b in zip(state.current_trade[:5], move.value[:5]))
        proposer = state.colors[state.current_turn_index]
        if (sum(required) > player_num_resource_cards(state, proposer)
                or not possible(state, self.color, hand, required)):
            return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move


class Selective(Credible):
    """Skip offers with no plausible buyer in the public replay."""
    def decide(self, game, playable_actions):
        self.skip_offer = False
        move = super().decide(game, playable_actions)
        if move.action_type != T.OFFER_TRADE:
            return move
        state = game.state
        ask = move.value[5:10]
        hand = get_player_freqdeck(state, self.color)
        if possible(state, self.color, hand, ask):
            memory = getattr(self, "_hand_memory", None)
            if not memory or not memory.matches(game) or get_actual_victory_points(state, self.color) >= 8:
                return move
            sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
            _, _, worlds = memory.posterior(hand, sizes, True)
            if any(all(h >= n for h,n in zip(cards, ask)) for samples in worlds.values() for cards in samples):
                return move
        from .player import BotPlayer
        self.skip_offer = True
        try:
            return BotPlayer.decide(self, game, playable_actions)
        finally:
            self.skip_offer = False

    def select_move(self, color, hand, board, actions, offered, table):
        if self.skip_offer:
            from dataclasses import replace
            offered = True
            table = replace(table, confirmed_offer=())
        return super().select_move(color, hand, board, actions, offered, table)


class Bargain(Credible):
    learned_counter = True


class Focused(Bargain):
    """Require credible terms before asking the proposer to decide again."""
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type == T.COUNTER_TRADE:
            from .counter_value import confirmation
            original = game.state.current_trade[:10]
            if confirmation(original, move.value) < .18:
                return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move


class Firm(Credible):
    """Keep purchase plans intact and prefer the less dangerous trading partner."""
    preserve = True

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type != T.CONFIRM_TRADE:
            return move
        same = [a for a in playable_actions if a.action_type == T.CONFIRM_TRADE
                and a.value[:10] == move.value[:10]]
        if len(same) < 2:
            return move
        from .v20_7 import pressure
        state = game.state
        # Only consider a partner the existing late-game defense would also
        # approve. Test each price in isolation against cancellation.
        cancel = next(a for a in playable_actions if a.action_type == T.CANCEL_TRADE)
        risk = pressure(state, self.color)
        for a in sorted(same, key=lambda x: risk[x.value[10]]):
            if risk[a.value[10]] + .15 >= risk[move.value[10]]:
                break
            if super().decide(game, [cancel, a]) == a:
                return a
        return move


class Consistent(Credible):
    """Before broadcasting, check that at least one direct yes would work."""
    preserve = True

    def select_move(self, color, hand, board, actions, offered, table):
        self._offer_table = table
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        self._offer_table = None
        move = super().decide(game, playable_actions)
        context, self._offer_table = self._offer_table, None
        if context is None or move.action_type != T.OFFER_TRADE:
            return move
        from dataclasses import replace
        from .bot import choose
        state, hero = game.state, self.color
        hand = get_player_freqdeck(state, hero)
        ask = move.value[5:10]
        if possible(state, hero, hand, ask):
            cancel = Action(hero, T.CANCEL_TRADE, None)
            options = [cancel] + [Action(hero, T.CONFIRM_TRADE, (*move.value, c))
                                  for c in state.colors if c != hero and player_num_resource_cards(state, c) >= sum(ask)]
            table = replace(context, followup_offer=bool(context.confirmed_offer), confirmed_offer=())
            if choose(hero, hand, state.board, options, True, table) != cancel:
                return move
        return choose(hero, hand, state.board, playable_actions, True, replace(context, confirmed_offer=()))


class Fast211(Consistent):
    """Negotiate viable prices, retaining the existing defensive checks."""
    learned_counter = True

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type == T.COUNTER_TRADE:
            from .counter_value import confirmation
            if confirmation(game.state.current_trade, move.value) < .12:
                return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move
