"""Site-only first-city experiment. Leave all purchase timing to V2.2."""
from dataclasses import dataclass

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.endgame import rates
from .goal_auctionv22 import Candidate as Frozen


@dataclass(frozen=True)
class Site:
    node: int
    pips: int
    export: int
    tiles: tuple


def site(board, hero, node):
    prices = rates(board, hero)
    tiles = tuple((pos, t.number, RESOURCES.index(t.resource))
                  for pos, t in board.map.land_tiles.items() if t.resource and node in t.nodes.values())
    pips = sum(6 - abs(7 - n) for pos, n, _ in tiles if pos != board.robber_coordinate)
    export = sum(6 - abs(7 - n) for pos, n, r in tiles
                 if pos != board.robber_coordinate and prices[r] == 2)
    return Site(node, pips, export, tiles)


def best(sites, port):
    """One-third bonus for resources convertible two for one, with stable ties."""
    return max(sites, key=lambda s: (3*s.pips + port*s.export, s.pips, -s.node))


def substitute(state, hero, actions, base):
    if (base.action_type != T.BUILD_CITY or base not in actions or state.is_initial_build_phase
            or state.colors[state.current_turn_index] != hero or state.current_color() != hero
            or sf.get_actual_victory_points(state, hero) > 5
            or any(c == hero and k == "CITY" for c, k in state.board.buildings.values())
            or not any(a.action_type == T.END_TURN for a in actions)):
        return base
    moves = {a.value: a for a in actions if a.action_type == T.BUILD_CITY and a.color == hero}
    if len(moves) < 2 or base.value not in moves:
        return base
    sites = {node: site(state.board, hero, node) for node in moves}
    old = sites[base.value]
    new = best(sites.values(), False)
    if new.pips >= old.pips + 2 and new.export >= old.export:
        return moves[new.node]
    return base


class Candidate(Frozen):
    LABEL = "Auction V3 first city production"

    def decide(self, game, playable_actions):
        base = super().decide(game, playable_actions)
        if len(game.state.colors) == 4 and game.vps_to_win == 10:
            return substitute(game.state, self.color, playable_actions, base)
        return base
