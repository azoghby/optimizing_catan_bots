"""Price resources by rival competition for the same inputs and our access to ports."""
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck
from bots.endgame import rates
from bots.intelligence import production_rates
from .goal_auction import Candidate as Auction
from .goal_opposition import history


def premiums(income, rest, hand, port):
    # Scarcity is valuable while it fills a gap. A monopoly supplier can instead
    # price its surplus up. A complete port lot offers a substitute for a trade.
    result = []
    for ours, others, count, rate in zip(income, rest, hand, port):
        scarce = 1 / (1 + 12 * others)
        need = 1 / (1 + 10 * ours + count)
        result.append(.16 * scarce + .2 * need + .08 * (rate == 2))
    return tuple(result)


def rank(state, hero, choices):
    if get_actual_victory_points(state, hero) >= 8 or len(choices) < 2:
        return max(choices)[1]
    hand = get_player_freqdeck(state, hero)
    prod = production_rates(state.board, state.colors)
    rest = [sum(p) for p in zip(*(v for k, v in prod.items() if k != hero))]
    values = premiums(prod[hero], rest, hand, rates(state.board, hero))
    early = len(history(state, hero)) < 5

    def score(entry):
        gain, terms = entry
        take = terms[5:]
        pay = terms[:5]
        delta = sum(a * (b-c) for a,b,c in zip(values, take, pay))
        net = sum(take) - sum(pay)
        return gain + delta + (.16 if early else .05) * net, terms

    return max(map(score, choices))[1]


class Candidate(Auction):
    rank = staticmethod(rank)
