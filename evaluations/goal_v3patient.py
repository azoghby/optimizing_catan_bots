"""Opening-turn-only pause. Do not count prospective domestic exchanges."""
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from .goal_auctionv22 import Candidate as Frozen
from .goal_v3expand import expand


def opening_roll(state, hero):
    """Require the full own setup prefix. A paid road never resets this window."""
    homes = rolls = 0
    for rec in state.action_records:
        a = rec.action
        if a.color != hero:
            continue
        if a.action_type == T.BUILD_SETTLEMENT:
            homes += 1
        elif a.action_type == T.ROLL:
            rolls += 1
        elif a.action_type in (T.END_TURN, T.BUY_DEVELOPMENT_CARD):
            return False
    return homes == 2 and rolls == 1


def threat(state, hero):
    """Use public totals only. Four plausible points is a conservative veto."""
    road, army = sf.get_longest_road_color(state), sf.get_largest_army(state)[0]
    return any(c in (road, army) or sf.get_longest_road_length(state, c) >= 4
               or sf.get_played_dev_cards(state, c, "KNIGHT") >= 2
               or sf.get_visible_victory_points(state, c) + sf.player_num_dev_cards(state, c) >= 4
               for c in state.colors if c != hero)


def pause(state, hero, actions, deadline):
    if (monotonic() >= deadline or state.is_initial_build_phase or state.current_color() != hero
            or not sf.player_has_rolled(state, hero) or not opening_roll(state, hero)
            or threat(state, hero)):
        return
    choice = expand(state, hero, actions, deadline, purchase=1, trade_weight=0.)
    if choice and choice.action.action_type == T.END_TURN and monotonic() < deadline:
        return choice


class Candidate(Frozen):
    LABEL = "Auction V3 opening patience"

    def decide(self, game, playable_actions):
        base = super().decide(game, playable_actions)
        if (base.action_type == T.BUY_DEVELOPMENT_CARD and len(game.state.colors) == 4
                and game.vps_to_win == 10):
            change = pause(game.state, self.color, playable_actions, monotonic() + .04)
            if change:
                return change.action
        return base


def audit(rows):
    from collections import Counter
    from catanatron.models.actions import generate_playable_actions
    from catanatron.models.enums import ActionPrompt

    totals, times = Counter(), []
    for purchase, idx, game, hero, history in rows:
        if purchase != 1:
            continue
        s = game.state
        s.current_prompt = ActionPrompt.PLAY_TURN
        game.playable_actions = actions = generate_playable_actions(s)
        totals['first draws'] += 1
        totals['first turn'] += opening_roll(s, hero)
        started = monotonic()
        choice = pause(s, hero, actions, float('inf'))
        times.append(1000 * (monotonic() - started))
        full = expand(s, hero, actions, float('inf'), trade_weight=0.)
        if full:
            totals['zero credit before guards'] += 1
            if not opening_roll(s, hero):
                totals['later turn'] += 1
            elif threat(s, hero):
                totals['rival threat'] += 1
        if choice:
            baseline = Frozen(hero)
            baseline.budget = 0
            baseline.observe_openhex(game, history)
            draw = baseline.decide(game, actions)
            if draw.action_type != T.BUY_DEVELOPMENT_CARD or choice.action not in actions:
                raise ValueError('unreproduced or illegal choice')
            print(idx, round(choice.saving, 3), round(choice.drawing, 3))
            totals['confirmed pause'] += 1
    print(totals)
    if times:
        print('ms p50/p95/p99/max', [round(sorted(times)[int(q*(len(times)-1))], 3)
                                     for q in (.5, .95, .99, 1.)])


if __name__ == '__main__':
    from .goal_v3expand_audit import ranked, stress
    audit(ranked())
    audit(stress(200))
