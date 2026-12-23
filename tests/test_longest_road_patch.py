"""Load the opt-in road patch in isolated modules, outside the active engine."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from catanatron import Color, Game, Player


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/longest-road.patch"
RED, BLUE, WHITE = Color.RED, Color.BLUE, Color.WHITE


def load_patched(source, name):
    """Import without registering the module under a production import name."""
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RoadPatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Read the pinned originals even if the local checkout is already patched.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "catanatron/catanatron"
            (base / "models").mkdir(parents=True)
            for module in ("models/board.py", "state_functions.py"):
                data = subprocess.check_output(
                    ["git", "show", f"HEAD:catanatron/catanatron/{module}"],
                    cwd=ROOT / ".upstream",
                )
                (base / module).write_bytes(data)
            cls.Original = load_patched(base / "models/board.py", "_road_original").Board
            subprocess.run(["git", "apply", str(PATCH)], cwd=tmp, check=True)
            cls.Board = load_patched(base / "models/board.py", "_road_board").Board
            cls.sf = load_patched(base / "state_functions.py", "_road_state")

    def setUp(self):
        self.state = Game([Player(c) for c in Color], seed=137).state
        self.board = self.state.board = self.Board(self.state.board.map)
        # Isolate award accounting, including a hidden victory point per seat.
        for c in Color:
            key = self.sf.player_key(self.state, c)
            self.state.player_state[f"{key}_VICTORY_POINTS"] = 4
            self.state.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] = 5

    def trail(self, color, *nodes):
        if nodes[0] not in self.board.buildings:
            self.board.build_settlement(color, nodes[0], True)
        for edge in zip(nodes, nodes[1:]):
            self.sf.maintain_longest_road(self.state, *self.board.build_road(color, edge))

    def cut(self):
        change = self.board.build_settlement(BLUE, 0)
        self.sf.maintain_longest_road(self.state, *change)

    def check_award(self, holder):
        self.assertEqual(self.board.road_color, holder)
        for c in Color:
            key = self.sf.player_key(self.state, c)
            self.assertEqual(self.state.player_state[f"{key}_HAS_ROAD"], c == holder)
            delta = 2 if c == holder else 0
            self.assertEqual(self.sf.get_visible_victory_points(self.state, c), 4 + delta)
            self.assertEqual(self.sf.get_actual_victory_points(self.state, c), 5 + delta)

    def test_short_cut_does_not_create_award(self):
        self.trail(RED, 2, 1, 0, 5)
        self.trail(BLUE, 19, 20, 0)
        self.cut()
        self.assertEqual(self.board.road_lengths[RED], 2)
        self.check_award(None)

    def test_sole_holder_loses_points_when_below_five(self):
        self.trail(RED, 2, 1, 0, 5, 16, 18)
        self.trail(BLUE, 19, 20, 0)
        self.check_award(RED)
        self.cut()
        self.assertEqual(self.board.road_lengths[RED], 3)
        self.check_award(None)

    def test_holder_keeps_tie_regardless_of_insertion_order(self):
        self.trail(BLUE, 47, 45, 46, 19, 20, 0)
        self.trail(RED, 2, 1, 0, 5, 16, 18, 40, 44)
        self.check_award(RED)
        self.cut()
        self.assertEqual(self.board.road_lengths[RED], 5)
        self.check_award(RED)

    def test_cut_transfers_to_unique_leader(self):
        self.trail(RED, 2, 1, 0, 5, 16, 18, 40)
        self.trail(BLUE, 47, 45, 46, 19, 20, 0)
        self.check_award(RED)
        self.cut()
        self.check_award(BLUE)

    def test_two_new_leaders_must_break_the_tie(self):
        self.trail(RED, 2, 1, 0, 5, 16, 18, 40)
        self.trail(BLUE, 47, 45, 46, 19, 20, 0)
        self.trail(WHITE, 24, 25, 26, 27, 28, 29)
        self.check_award(RED)
        self.cut()
        self.check_award(None)
        self.assertEqual(self.board.road_length, 5)
        self.sf.maintain_longest_road(self.state, *self.board.build_road(WHITE, (29, 30)))
        self.check_award(WHITE)

    def test_roads_end_at_both_enemy_settlements(self):
        self.board.build_settlement(BLUE, 19, True)
        self.board.build_settlement(WHITE, 3, True)
        self.trail(RED, 0, 20, 19)
        self.trail(RED, 0, 1, 2, 3)
        self.assertEqual(self.board.road_lengths[RED], 5)
        self.check_award(RED)

    @unittest.skipUnless(os.getenv("OPENHEX_ROAD_REPORT"), "Optional cached replay comparison")
    def test_cached_replays(self):
        """Compare both versions against the official engine without any network access."""
        from openhex import GameConfig, GameState, OpenHexEngine, PlayerColor
        from openhex.board import Road, VertexBuilding
        from openhex.json_codec import (
            _board_from_json, _vertex_from_json, convert_event_field_names,
            convert_state_field_names,
        )
        from openhex.types import Edge
        from evaluations.hexbridge.position import Geometry, color, xyz

        report = json.loads(Path(os.environ["OPENHEX_ROAD_REPORT"]).read_text())
        cache = ROOT / ".local/openhex/competition"
        ids = {r["game"] for r in report["rows"]}
        self.assertTrue(ids)
        positions = mismatches = wrong_holder = 0
        affected, transfers = set(), set()
        for gid in sorted(ids):
            game = json.loads((cache / f"{gid}.json").read_text())
            state = GameState.new_game(
                GameConfig(), _board_from_json(game["board"]),
                [PlayerColor(c) for c in game["turnOrder"]],
            )
            engine = OpenHexEngine()
            geo = Geometry(convert_state_field_names({"board": game["board"]})["board"])
            original, patched = self.Original(geo.map), self.Board(geo.map)
            # Cities and settlements block roads identically. Ignore upgrades.
            for i, event in enumerate(game["events"]):
                k = event["type"]
                if k in ("setupSettlementPlaced", "settlementBuilt"):
                    v = _vertex_from_json(event["vertex"])
                    state.board.settlements.append(VertexBuilding(v, PlayerColor(event["player"])))
                    for b in (original, patched):
                        b.build_settlement(color(event["player"]), geo.nodes[xyz(event["vertex"])],
                                           k == "setupSettlementPlaced")
                elif k in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
                    edge = Edge.between(*map(_vertex_from_json, event["vertices"]))
                    state.board.roads.append(Road(edge, PlayerColor(event["player"])))
                    pair = geo.edge(convert_event_field_names(dict(event)))
                    for b in (original, patched):
                        b.build_road(color(event["player"]), pair)
                else:
                    continue
                engine._update_longest_road(state, [])
                lengths = {color(p.color.value): p.longest_road_length for p in state.players}
                holder = state.longest_road_player
                expected = color(holder.value) if holder else None
                positions += 1
                if original.road_color != expected:
                    transfers.add(gid)
                    wrong_holder += 1
                if original.road_color != expected or any(
                    original.road_lengths.get(c, 0) != n for c, n in lengths.items()
                ):
                    affected.add(gid)
                    mismatches += 1
                self.assertEqual(patched.road_color, expected, (gid, i))
                for c, n in lengths.items():
                    self.assertEqual(patched.road_lengths.get(c, 0), n, (gid, i, c))
        print(f"{len(ids)} games, {positions} positions. Original differed on "
              f"{mismatches} positions in {len(affected)} games, including {wrong_holder} "
              f"holder mismatches in {len(transfers)} games. Patched matched all.")
