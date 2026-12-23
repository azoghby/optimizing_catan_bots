"""Opening experiment. Secure production across rolls and independent hexes."""

from catanatron.models.enums import RESOURCES, ActionType as T

from bots.practice import Expert
from evaluations.goal_access import Access


class Output(Access):
    def __init__(self, state, hero):
        super().__init__(state, hero)
        self.tiles = {n: {id(t): 6 - abs(7 - t.number)
                          for t in self.board.map.adjacent_tiles[n] if t.resource}
                      for n in self.board.map.land_nodes}

    def pair(self, a, b):
        if (a, b) in self._pairs:
            return self._pairs[a, b]
        rates = tuple(x + y for x, y in zip(self.rates[a], self.rates[b]))
        wood, brick, sheep, wheat, ore = rates
        # Raw output counts all cards. Roll coverage counts distinct paying
        # outcomes once, including two different hexes with the same number.
        hits = sum(6 - abs(7 - roll) for roll in self.numbers[a] | self.numbers[b])
        shared = sum(self.tiles[a][t] for t in self.tiles[a].keys() & self.tiles[b].keys())
        value = sum(rates) + .4 * hits - .3 * shared
        # A dense pair still needs an economy. Give working export ports
        # credit for turning overproduction into missing inputs.
        value += .85 * sum(bool(p) for p in rates) + 1.5 * bool(wheat)
        value += .14 * (ore + wheat) + .16 * min(wheat, ore) + .12 * min(wood, brick)
        ports = {self.ports[n] for n in (a, b) if n in self.ports}
        value += sum(max(0, p - 3) * (.48 if r in ports else .16 if None in ports else 0.)
                     for r, p in zip(RESOURCES, rates))
        # Beyond seven dots of one resource, cashing in a glut normally
        # requires several bank exchanges. Reduce the penalty at a port.
        value -= sum(max(0, p - 7) * (0. if r in ports else .30 if None in ports else .60)
                     for r, p in zip(RESOURCES, rates))
        value += .15 * len(self.cards[b]) + .55 * ({"WOOD", "BRICK"} <= self.cards[b])
        self._pairs[a, b] = value
        return value


class Candidate(Expert):
    LABEL = "Expert opening output"

    def decide(self, game, playable_actions):
        state = game.state
        if state.is_initial_build_phase and len(state.colors) == 4 and game.vps_to_win == 10:
            self.last_search = None
            draft = Output(state, self.color)
            if playable_actions[0].action_type == T.BUILD_SETTLEMENT:
                return draft.settlement(playable_actions)
            if playable_actions[0].action_type == T.BUILD_ROAD:
                return draft.road(playable_actions)
        return super().decide(game, playable_actions)
