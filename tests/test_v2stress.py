"""Validation of the stress recorder and filtered-history recovery checks."""
from collections import Counter
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from evaluations.goal_v2sites import Candidate as Sites
from evaluations.hexbridge.position import Geometry
from evaluations.v2stress import (
    BASE, FIELDS, ROOT, assignment, audit, check_board, control, decide, distribution,
    emit, late_theft, ledger, missing_city, read_trace, shadow, skipped_upgrade,
)

try:
    import openhex as oh
    from openhex.json_codec import convert_event_field_names, convert_state_field_names, strip_static_board
    from openhex.state import DiceResult
    from services.hidden_info import filter_event_for_player, filter_state_for_player
except ModuleNotFoundError as exc:
    if exc.name != "openhex":
        raise
    oh = None


class Design(TestCase):
    def test_reject_reordered_summary_and_mixed_revisions_before_reading_frames(self):
        a = dict(seed=BASE, revision="A")
        b = dict(seed=BASE+1, revision="A")

        def read(rows):
            return patch.object(Path, "read_text", return_value="\n".join(map(json.dumps, rows)))

        with read([a, b]):
            self.assertEqual(ledger(ROOT, revision="A"), [a, b])
            with self.assertRaisesRegex(ValueError, "Mixed source"):
                ledger(ROOT, revision="B")
        for rows in ([a, a], [b, a], [a, dict(b, revision="B")], [a, dict(seed=BASE+1)]):
            with read(rows), patch("evaluations.v2stress.read_trace") as trace:
                with self.assertRaises(ValueError):
                    audit(1)
                trace.assert_not_called()
        with read([a, b]), patch("evaluations.v2stress.read_trace", return_value=({}, [], b)):
            with self.assertRaisesRegex(ValueError, "Unmatched summary"):
                audit(1)

    def test_independent_seeds_and_rotating_fields(self):
        jobs = [assignment(i) for i in range(200)]
        self.assertEqual(len({job.seed for job in jobs}), len(jobs))
        cells = {(seat, field) for seat in range(4) for field in FIELDS}
        for i in range(0, 200, 20):
            self.assertEqual({(j.seat, j.field) for j in jobs[i:i+20]}, cells)
        for i in (0, 100):
            third = [(j.seat, j.field) for j in jobs[i:i+100] if j.third]
            self.assertEqual(set(third), cells)
            self.assertEqual(len(third), len(cells))
        auction = Counter()
        for job in jobs:
            self.assertEqual(job.rivals(), job.rivals())
            if job.field == "auction":
                self.assertIsNone(job.rivals()[job.seat])
                auction[job.seat, Sites in job.rivals()] += 1
        self.assertEqual(auction, {(s, crossover): 5 for s in range(4) for crossover in (True, False)})

    def test_trace_rejects_incomplete_or_unfiltered_inputs(self):
        job = assignment(0)
        result = dict(move=dict(type="endTurn"), search={}, target=None, ns=10)
        frame = dict(hero="red", state=dict(turnOrder=["red", "blue", "white", "orange"],
                                            players=[dict(color="blue")]),
                     delta=[], results={k: deepcopy(result) for k in ("sites", "cached", "plain")})
        summary = dict(**vars(job), calls=1, hero="red", hero_moves={"endTurn": 1},
                       elapsed_ns={k: 10 for k in frame["results"]})

        def load():
            src = StringIO()
            emit(src, dict(job=vars(job), board={}))
            emit(src, frame)
            emit(src, dict(summary=summary))
            src.seek(0)
            with patch("evaluations.v2stress.gzip.open", return_value=src):
                return read_trace("mock")

        self.assertEqual(load()[2], summary)
        frame["results"]["cached"]["move"]["type"] = "rollDice"
        with self.assertRaises(ValueError):
            load()
        summary["mismatches"] = 1
        self.assertEqual(load()[2], summary)
        frame["delta"].append(dict(type="devCardBought", player="blue", card="knight"))
        with self.assertRaises(ValueError):
            load()
        frame["delta"].clear()
        del frame["results"]["plain"]
        with self.assertRaises(ValueError):
            load()

    def test_time_units_and_nearest_lower_quantiles(self):
        self.assertEqual(distribution([1_000_000 * n for n in range(101)]),
                         dict(n=101, seconds=5.05, ms=[50., 95., 99., 100.]))


@skipUnless(oh, "Requires the pinned local engine")
class Refresh(TestCase):
    def setUp(self):
        self.engine = oh.OpenHexEngine()
        self.state = oh.GameState.new_game(oh.GameConfig(), oh.generate_standard_board(9),
                                            list(oh.PlayerColor))
        self.hero, self.rival = self.state.turn_order[:2]
        self.board = convert_state_field_names(oh.to_json(self.state))["board"]
        self.geometry = Geometry(self.board)
        self.events = []

    def act(self, action):
        result = self.engine.execute_action(self.state, action)
        self.assertTrue(result.success, result.error)
        self.state = result.state
        self.events.extend(convert_event_field_names(
            filter_event_for_player(oh.to_json(e), self.hero.value)) for e in result.events)

    def snapshot(self):
        raw = filter_state_for_player(oh.to_json(self.state), self.hero.value)
        return convert_state_field_names(strip_static_board(raw)), self.hero.value, self.events.copy()

    def test_missing_or_early_city_event_has_same_total_buildings(self):
        while self.state.is_setup_phase:
            self.act(self.engine.default_action(self.state, self.state.current_player))
        self.state.current_player = self.hero
        self.state.pending_action = None
        self.state.dice = DiceResult(2, 4)
        payout = {"ore": 3, "wheat": 2}
        player = self.state.get_player(self.hero)
        for name, n in payout.items():
            resource = oh.Resource(name)
            player.hand[resource] = player.hand.get(resource, 0) + n
            self.state.bank[resource] -= n
        self.events.append(dict(type="resourcesProduced", production={self.hero.value: payout}))
        before = self.snapshot()
        node = next(h.vertex for h in self.state.board.settlements if h.player == self.hero)
        self.act(oh.Action(type="buildCity", player=self.hero, vertex=node))
        after = self.snapshot()
        for d, name, events in (before, after):
            check_board(self.geometry, d, self.geometry.project(d, name, events))
        self.assertEqual(missing_city(self.geometry, after), "stale")
        # Conversely, the server can advance while an older snapshot is held.
        stale = self.geometry.project(before[0], before[1], after[2])
        with self.assertRaisesRegex(ValueError, "Piece history"):
            check_board(self.geometry, before[0], stale)
        frames = [
            dict(hero=before[1], state=before[0], delta=before[2],
                 results=dict(sites=dict(move=dict(type="buildCity")))),
            dict(hero=after[1], state=after[0], delta=after[2][len(before[2]):],
                 results=dict(sites=decide(control(self.board), *after))),
        ]
        probe = skipped_upgrade(self.board, frames)
        self.assertEqual((probe["next"], probe["next_duplicate"], probe["later"]), (1, 0, 0))

    def test_changed_road_owner_with_same_piece_counts(self):
        for _ in range(2):
            self.act(self.engine.default_action(self.state, self.state.current_player))
        d, hero, events = self.snapshot()
        game = self.geometry.project(d, hero, events)
        check_board(self.geometry, d, game)
        d["board"]["roads"][0]["player"] = self.rival.value
        with self.assertRaisesRegex(ValueError, "Piece history"):
            check_board(self.geometry, d, game)

    def test_shadow_checks_exact_outgoing_move_and_pending_target(self):
        d, hero, events = self.snapshot()
        result = decide(control(self.board), d, hero, events)
        frame = dict(state=d, hero=hero, delta=events, results=dict(sites=result))
        counts = shadow(self.board, [frame], 9)
        self.assertEqual((counts["checked"], counts["projected"]), (1, 1))
        result["target"] = self.rival.value
        with self.assertRaisesRegex(AssertionError, "target"):
            shadow(self.board, [frame], 9)

    def test_final_theft_event_rewrites_a_previous_robber_record(self):
        tile = next(t for t in self.state.board.tiles if t.location != self.state.board.robber)
        vertex = next(iter(tile.location.vertices()))
        self.state.is_setup_phase = False
        self.state.current_player = self.hero
        self.state.dice = DiceResult(4, 3)
        self.state.pending_action = oh.PendingAction(type="moveRobber")
        self.state.board.settlements.append(oh.VertexBuilding(vertex, self.rival))
        self.state.get_player(self.rival).hand[oh.Resource.ORE] = 1
        self.state.bank[oh.Resource.ORE] -= 1
        self.events.extend([dict(type="setupSettlementPlaced", player=self.rival.value,
                                 vertex=dict(x=vertex.x, y=vertex.y, z=vertex.z)),
                            dict(type="resourcesProduced", production={self.rival.value: {"ore": 1}})])
        self.act(oh.Action(type="moveRobber", player=self.hero, location=tile.location))
        before = self.snapshot()
        self.act(oh.Action(type="stealFromPlayer", player=self.hero, target=self.rival))
        self.assertEqual(late_theft(self.board, before, self.snapshot()), (True, 2))
