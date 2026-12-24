"""Local piece synchronization checks independent of private hand inference."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from evaluations.hexbridge.position import xyz
from evaluations.v2delivery import LocalV2Seat
from evaluations.v2guard import GuardedLocalV2Seat, PieceGuard, PieceMismatch


class Guard(TestCase):
    def setUp(self):
        a, b, c, d = [dict(x=i, y=0, z=0) for i in range(4)]
        tile = SimpleNamespace(edges={i: (i, i + 1) for i in range(3)})
        nodes = {xyz(v): i for i, v in enumerate((a, b, c, d))}
        geometry = SimpleNamespace(nodes=nodes, map=SimpleNamespace(land_tiles={0: tile}),
                                   edge=lambda e: tuple(sorted(nodes[xyz(v)] for v in e["edge"])))
        self.guard = PieceGuard(geometry)
        house = dict(vertex=a, player="red")
        town = dict(vertex=d, player="blue")
        paths = [dict(edge=[a, b], player="red"), dict(edge=[b, c], player="red"),
                 dict(edge=[d, c], player="blue")]
        self.log = [
            dict(type="setupSettlementPlaced", **house),
            dict(type="setupRoadPlaced", **paths[0]),
            dict(type="roadBuilt", **paths[1]),
            dict(type="freeRoadPlaced", **paths[2]),
            dict(type="settlementBuilt", **town),
            dict(type="cityBuilt", **town),
        ]
        self.view = dict(board=dict(settlements=[house], cities=[town], roads=paths),
                         turnOrder=["red", "white", "blue", "orange"], leftPlayers=["blue"])

    def test_valid_pieces_include_departed_players_and_reversed_edges(self):
        view = deepcopy(self.view)
        view["board"]["roads"].reverse()
        for road in view["board"]["roads"]:
            road["edge"].reverse()
        log = deepcopy(self.log)
        self.guard.verify(view, log)
        self.assertEqual(log, self.log)

    def test_upgrade_changes_type_without_changing_the_number_of_buildings(self):
        early = deepcopy(self.view)
        board = early["board"]
        board["settlements"].extend(board.pop("cities"))
        self.guard.verify(early, self.log[:-1])
        self.guard.verify(self.view, self.log)
        for view, events in [(early, self.log), (self.view, self.log[:-1])]:
            with self.assertRaises(PieceMismatch):
                self.guard.verify(view, events)

    def test_duplicate_or_nonexistent_pieces_fail_closed(self):
        for invalid in (self.log[0], self.log[1], self.log[-1],
                        dict(self.log[0], player="missing"),
                        dict(type="roadBuilt", player="red"),
                        dict(type="roadBuilt", player="red", edge=[])):
            with self.assertRaises(PieceMismatch):
                self.guard.verify(self.view, self.log + [invalid])
        for key in ("settlements", "cities", "roads"):
            view = deepcopy(self.view)
            view["board"][key] *= 2
            with self.assertRaises(PieceMismatch):
                self.guard.verify(view, self.log)
        with self.assertRaises(PieceMismatch):
            self.guard.verify(self.view, self.log[:-1] + [dict(self.log[-1], player="red")])

    def test_equal_counts_with_wrong_location_or_owner(self):
        for key in ("settlements", "cities", "roads"):
            view = deepcopy(self.view)
            item = view["board"][key][0]
            item["player"] = "orange"
            with self.assertRaises(PieceMismatch):
                self.guard.verify(view, self.log)
        view = deepcopy(self.view)
        view["board"]["settlements"][0]["vertex"]["x"] = 2
        with self.assertRaises(PieceMismatch):
            self.guard.verify(view, self.log)
        view = deepcopy(self.view)
        view["board"]["roads"][0]["edge"][1]["x"] = 3
        with self.assertRaises(PieceMismatch):
            self.guard.verify(view, self.log)

    def test_check_precedes_shortcuts_and_preserves_decision_state(self):
        view = dict(self.view, pendingAction=dict(type="stealFromPlayer", targets=["white"]))
        for cached in (False, True):
            with patch("evaluations.hexbridge.agent.Geometry", return_value=self.guard.geometry):
                seat = GuardedLocalV2Seat({}, cached=cached, limit=3)
            seat.target = "white"
            seat.search_stats["pairs"] = 4
            with patch.object(LocalV2Seat, "decide", return_value={"type": "stealFromPlayer"}) as decide:
                with self.assertRaises(PieceMismatch):
                    seat.decide(view, "red", self.log[:-1])
                self.assertIsNone(seat.decide(view, "blue", self.log[:-1]))
                decide.assert_not_called()
                self.assertEqual((seat.target, seat.search_stats, seat.limit), ("white", {"pairs": 4}, 3))
                result = seat.decide(view, "red", self.log, allow_offers=False)
                self.assertEqual(result["type"], "stealFromPlayer")
                decide.assert_called_once_with(view, "red", self.log, allow_offers=False)
