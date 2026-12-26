"""Fixed first-project versus VP and next-turn Army comparison. Evaluation only."""
from dataclasses import dataclass
from fractions import Fraction
from math import comb
from time import monotonic

from catanatron import state_functions as sf

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT
from bots.player import unseen_development
from .goal_auctionv22 import Candidate as Champion
from .goal_rfund import production
from .goal_v3expand import funded
from .goal_v3plan import outcomes
from .v3_plan_forks import DRAW, END, KEYS, _quality, fork


ROLLS = 36**4
BUDGET = .250


@dataclass(frozen=True)
class Comparison:
    features: tuple
    move: object
    save: Fraction
    draw: Fraction
    vp: Fraction
    army: Fraction


def card_value(state, hero):
    """Immediate VP and Army only, assuming every tied rival plays a held Knight."""
    pool = unseen_development(state, hero)
    total, knights = sum(pool), pool[0]
    vp = Fraction(pool[1], total)
    ours = sf.get_played_dev_cards(state, hero, 'KNIGHT')
    opponents = [c for c in state.colors if c!=hero]
    played = {c:sf.get_played_dev_cards(state, c, 'KNIGHT') for c in opponents}
    if (not knights or sf.get_largest_army(state)[0]==hero
            or sf.get_dev_cards_in_hand(state, hero, 'KNIGHT')
            or ours<2 or ours<max(played.values())):
        return vp, Fraction(0)
    tied = sum(sf.player_num_dev_cards(state, c) for c in opponents if played[c]==ours)
    if tied >= total:
        return None
    clear = Fraction(comb(total-knights,tied), comb(total-1,tied))
    return vp, 2 * Fraction(knights,total) * clear


def union(law, hand, bank, limit, prices, costs, deadline):
    """Probability that any project is ready, counting joint readiness once."""
    states = outcomes(law, hand, bank, limit, deadline=deadline)
    if states is None:
        return None
    mass = 0
    for i,((cards,stock),weight) in enumerate(states.items()):
        if i%16==0 and monotonic() >= deadline:
            return None
        if any(funded(cards,stock,prices,cost) for cost in costs):
            mass += weight
    return Fraction(mass,ROLLS)


def evaluate(game, hero, actions, original, memory, *, deadline):
    if original.action_type not in (DRAW,END) or monotonic() >= deadline:
        return None
    result = fork(game,hero,actions,original,memory,deadline=deadline)
    if not result or monotonic() >= deadline:
        return None
    alternative,x = result
    features = dict(zip(KEYS,x,strict=True))
    state = game.state
    value = card_value(state,hero)
    if value is None:
        return None
    vp, army = value
    # Reuse fork's exact marginals unless both city and site have nonzero mass.
    costs = tuple(_quality(state,hero))
    prices = rates(state.board,hero)
    law = production(state.board,hero)
    hand = tuple(sf.get_player_freqdeck(state,hero))
    bank = tuple(state.resource_freqdeck)
    values = []
    for arm in ('save','draw'):
        city,site = features[arm+'_city'],features[arm+'_site']
        if city and site:
            chance = union(law,hand,bank,state.discard_limit,prices,costs,deadline)
            if chance is None:
                return None
        else:
            chance = Fraction(round((city+site)*ROLLS),ROLLS)
        values.append(chance)
        if arm=='save':
            hand = tuple(h-d for h,d in zip(hand,DEVELOPMENT))
            bank = tuple(b+d for b,d in zip(bank,DEVELOPMENT))
    if monotonic() >= deadline:
        return None
    save,draw = values
    gain = save - draw - vp - army
    move = original
    if (gain>0 and original.action_type==DRAW) or (gain<0 and original.action_type==END):
        move = alternative
    return Comparison(tuple(x),move,save,draw,vp,army)


class Candidate(Champion):
    LABEL = 'V3 next-turn points reference'
    plan_expired = None

    def decide(self, game, playable_actions):
        start = monotonic()
        original = super().decide(game,playable_actions)
        if original.action_type not in (DRAW,END):
            return original
        deadline = min(start+1.1,monotonic()+BUDGET)
        choice = evaluate(game,self.color,playable_actions,original,getattr(self,'_messages',None),
                          deadline=deadline)
        if monotonic() >= deadline:
            if self.plan_expired is not None:
                self.plan_expired()
            return original
        return choice.move if choice else original
