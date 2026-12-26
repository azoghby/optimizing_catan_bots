"""Experimental relaxation of v3trade when a rival can already pay the bank."""
from collections import Counter

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.player import unseen_development
from bots.v23 import exchange, shortage
from . import goal_v3trade as trade


def value(options, hand, after, prices, bank):
    """Best single use, with savings measured after paying for the same project."""
    net = sum(after) - sum(hand)
    # Even without a project, an extra card has the original modest option value.
    best = .06 * max(0, net)
    for option in options:
        cost = option.cost
        end = shortage(after, cost, prices, bank)
        if end > 1:
            continue
        start = shortage(hand, cost, prices, bank)
        if start > end:
            # Keep the original premium for crossing a funding threshold.
            best = max(best, option.weight / (1 + end))
        elif start == end:
            saved = net + trade.toll(hand, cost, prices, start) - trade.toll(after, cost, prices, end)
            # A retained card has the same value whether it followed a road or a city.
            best = max(best, min(3, saved) / (6 * (1 + end)))
    return best


def relax(game, move, memory):
    """Restore a V2.2 trade only when the revised comparison clears the same hurdle."""
    s, hero = game.state, move.color
    active = move.action_type == T.CONFIRM_TRADE
    rival = move.value[-1] if active else s.colors[s.current_turn_index]
    pay, take = move.value[:5], move.value[5:10]
    if not active:
        pay, take = take, pay
    worlds = Counter(tuple(h) for h in trade.posterior(game, hero, memory).get(rival, ())
                     if all(n >= m for n, m in zip(h, take, strict=True)))
    if not worlds:
        return False
    pool = unseen_development(s, hero)
    their = tuple(trade.projects(s, rival, pool))
    prices, bank = rates(s.board, rival), s.resource_freqdeck
    gain = sum(n * value(their, h, exchange(h, take, pay), prices, bank)
               for h, n in worlds.items()) / sum(worlds.values())
    hand = tuple(sf.get_player_freqdeck(s, hero))
    mine = value(trade.projects(s, hero, pool), hand, exchange(hand, pay, take),
                 rates(s.board, hero), bank)
    points = sf.get_visible_victory_points(s, rival)
    return gain * (.6 + .2 * (points - 6) + .2 * (not active)) <= mine + .08


class Candidate(trade.Funded):
    LABEL = 'Auction V3 net access'

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        s = game.state
        if (game.vps_to_win != 10 or len(s.colors) != 4
                or move.action_type not in (T.CONFIRM_TRADE, T.ACCEPT_TRADE, T.COUNTER_TRADE)):
            return move
        memory = getattr(self, '_hand_memory', None)
        if (trade.margin(game, move, memory) or 0.) <= 0 or relax(game, move, memory):
            return move
        active = move.action_type == T.CONFIRM_TRADE
        if active:
            gap = game.vps_to_win - sf.get_actual_victory_points(s, self.color)
            if (sf.player_can_play_dev(s, self.color, 'MONOPOLY') or trade.wins_now(game, move)
                    or (1 <= gap <= 4 and (trade.finish(s, self.color, playable_actions, gap) == move
                                          or trade.secure(self, game, playable_actions) == move))):
                return move
        fallback = T.CANCEL_TRADE if active else T.REJECT_TRADE
        return next((a for a in playable_actions if a.action_type == fallback), move)


def audit():
    """Replay only the verified panel1 first-disagreement prompts."""
    from .v3_restore import Archive, _choose
    from .v3_trade_cases import PANEL, assess
    source = Archive(PANEL)
    totals = Counter()
    for seed, step in source.steps.items():
        root = source.decision(seed, step)
        choice = _choose('v3access', source.lineage['cached'], root.board, root.view, root.hero, root.events)
        if choice not in root.moves:
            raise ValueError('unexpected alternative')
        totals['verified'] += 1
        if choice == root.moves[0]:
            row = assess(root)
            totals[row['channel']] += 1
            totals['restored'] += 1
            totals['no_unlock'] += not row['rival_any']
            totals['likely_build'] += row['rival_build'] >= .5
            totals['likely_draw'] += row['rival_draw'] >= .5
            print(seed, row['channel'], round(row['rival_build'], 3), round(row['rival_draw'], 3))
    return dict(totals)


if __name__ == '__main__':
    print(audit())
