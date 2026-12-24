"""After screening immediate finishes, account for next-turn scoring access."""
from collections import Counter
from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T
from bots.land_strategy import ROAD, ROAD_SETTLEMENT
from bots.production_forecast import RoundForecast
from bots.v20_5 import PlanningBoard
from bots.v23 import exchange, shortage
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import plans, posterior
from .goal_opposition import valuation


def progress(cards, forecast, routes, bank):
    """Expected one-project scoring potential over four rolls.

    An affordable road to a new site lets a rival claim that route now. The
    option premium applies even if a settlement needs more than four rolls.
    """
    best = 0.
    for cost, points, roads in routes:
        if not points:
            continue
        chance = forecast.chance(cards, cost)
        if cost == ROAD_SETTLEMENT and roads == 1 and not shortage(cards, ROAD, forecast.rates, bank):
            chance += .18 * (1 - chance)
        best = max(best, points * chance)
    return best


def exposed(game, move, memory):
    s, hero = game.state, move.color
    partner = s.colors[s.current_turn_index]
    visible = sf.get_visible_victory_points(s, partner)
    pressure = visible + min(1., .3 * sf.get_dev_cards_in_hand(s, partner))
    if pressure < 6:
        return False
    give, ask = move.value[:5], move.value[5:10]  # active player's perspective
    hand = tuple(sf.get_player_freqdeck(s, hero))
    mine = valuation(s, hero)
    gain = mine(exchange(hand, ask, give)) - mine(hand)
    worlds = Counter(map(tuple, posterior(game, hero, memory).get(partner, ())))
    if not worlds:
        return False
    forecast = RoundForecast(s.board, partner, 4)
    opportunities = list(plans(PlanningBoard.snapshot(s.board), partner, game.vps_to_win))
    mass = total = 0
    for cards, weight in worlds.items():
        after = exchange(cards, give, ask)
        if min(after) < 0:
            continue
        before = progress(cards, forecast, opportunities, s.resource_freqdeck)
        extra = progress(after, forecast, opportunities, s.resource_freqdeck) - before
        total += weight * max(0, extra)
        mass += weight
    # Allow trades that buy us enough progress to compensate for the threat.
    return bool(mass and total / mass * (.55 + .5 * (pressure - 6)) > max(0., .05 + .28 * gain))


class Candidate(Sites):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if (move.action_type in (T.ACCEPT_TRADE, T.COUNTER_TRADE)
                and exposed(game, move, getattr(self, '_hand_memory', None))):
            return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move
