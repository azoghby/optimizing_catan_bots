"""Replay bounded cached robber and Knight prompts with V2.2 as the control."""
from collections import Counter
from time import perf_counter

import numpy as np
from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from .goal_v3block import Candidate
from .hexbridge.agent import Seat
from .v2stress import BASE, ROOT, read_trace


def audit():
    totals, times, boards = Counter(), [], set()

    class Probe(Candidate):
        def adjust(self, game, actions, original):
            s = game.state
            start = perf_counter()
            changed = super().adjust(game, actions, original)
            times.append(1000 * (perf_counter() - start))
            if original.action_type == T.PLAY_KNIGHT_CARD:
                totals['Knights'] += 1
                if any(a.action_type == T.ROLL for a in actions):
                    totals['pre-roll'] += 1
                    totals['seven cards'] += int(sf.player_num_resource_cards(s, self.color) == 7)
                totals['deferred'] += int(changed != original)
            elif original.action_type == T.MOVE_ROBBER:
                totals['placements'] += 1
                if changed != original:
                    assert changed in actions and changed.value[1] == original.value[1]
                    boards.add(index)
                    totals['changed'] += 1
                    totals['changed following Knight'] += int(
                        f['results']['sites']['move']['type'] == 'playKnight')
                    old, new = (s.board.map.land_tiles[a.value[0]] for a in (original, changed))
                    totals['lower pips'] += abs(7 - new.number) > abs(7 - old.number)
                    totals['to ' + new.resource] += 1
                    for name, tile in [('old', old), ('new', new)]:
                        claims = [s.board.buildings[n] for n in tile.nodes.values() if n in s.board.buildings]
                        pips = 6 - abs(7 - tile.number)
                        totals[name + ' gross rival pips'] += pips * sum(
                            1 + (piece == 'CITY') for c, piece in claims if c != self.color)
                        totals[name + ' victim pips'] += pips * sum(
                            1 + (piece == 'CITY') for c, piece in claims if c == original.value[1])
            return changed

    for index in range(30):
        board, frames, _ = read_trace(ROOT / f'{BASE+index}.jsonl.gz')
        seat = Seat(board, 'expert')
        seat.policy = Probe
        events = []
        for f in frames:
            events.extend(f['delta'])
            if f['results']['sites']['move']['type'] not in ('moveRobber', 'playKnight'):
                continue
            totals['prompts'] += 1
            seat.decide(f['state'], f['hero'], events)
    print('boards changed', len(boards), dict(totals))
    print('adjustment ms p50 p95 p99 max', np.round(np.percentile(times, [50, 95, 99, 100]), 3))


if __name__ == '__main__':
    audit()
