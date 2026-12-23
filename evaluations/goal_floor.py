"""Retain Expert's productive pairs and reconsider only distinctly fragile openings."""
from catanatron.models.enums import ActionType as T
from bots.practice import Expert
from .goal_access import Access


def profile(draft, first, second):
    supply = tuple(x+y for x,y in zip(draft.rates[first],draft.rates[second]))
    coverage = sum(6-abs(7-n) for n in draft.numbers[first] | draft.numbers[second])
    return sum(supply), coverage, len(supply)-supply.count(0)


def fragile(pips, coverage, resources):
    return pips < 19 or resources < 4 or coverage < 14


def alternative(draft, a, b):
    original = profile(draft,a,b)
    if not fragile(*original):
        return a,b
    homes = draft.homes or draft.legal
    best = a,b
    score = draft.pair(a,b) + .7
    for first in homes:
        for second in draft.legal - draft.exclude[first]:
            pips, coverage, resources = profile(draft,first,second)
            if (pips < original[0] or resources < original[2] or coverage < original[1]
                    or fragile(pips,coverage,resources)):
                continue
            if not (draft.rates[first][3] or draft.rates[second][3]):
                continue
            value = draft.pair(first,second)
            if value > score:
                best,score = (first,second),value
    return best


class Candidate(Expert):
    def decide(self,game,playable_actions):
        move = super().decide(game,playable_actions)
        s=game.state
        if not s.is_initial_build_phase or move.action_type!=T.BUILD_SETTLEMENT or len(s.colors)!=4:
            return move
        draft = Access(s,self.color)
        if draft.homes:
            _,node=alternative(draft,draft.homes[0],move.value)
        elif s.colors[-1]==self.color:
            # With consecutive picks, check where the original player would
            # actually place before abandoning a proven two-site opening.
            branch=game.copy()
            branch.execute(move)
            branch.execute(Expert(self.color).decide(branch,branch.playable_actions))
            second=Expert(self.color).decide(branch,branch.playable_actions)
            node,_=alternative(draft,move.value,second.value)
        else:
            return move
        return next(a for a in playable_actions if a.value==node)
