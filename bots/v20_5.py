"""Speed up repeated hypothetical road builds without changing the policy."""
from collections import defaultdict

from catanatron.models.board import Board
from .v20 import Fast


class PlanningBoard(Board):
    @classmethod
    def snapshot(cls, board):
        # Edges are immutable tuples. Map and buildable graph are read-only.
        # Clone all mutable collections, including the sets in each component.
        trial = cls(board.map, initialize=False)
        trial.map = board.map
        trial.buildings = board.buildings.copy()
        trial.roads = board.roads.copy()
        trial.connected_components = defaultdict(list, {
            c: [set(iter(group)) for group in groups]
            for c, groups in board.connected_components.items()
        })
        trial.board_buildable_ids = board.board_buildable_ids.copy()
        trial.road_lengths = board.road_lengths.copy()
        trial.road_color = board.road_color
        trial.road_length = board.road_length
        trial.robber_coordinate = board.robber_coordinate
        trial.buildable_subgraph = board.buildable_subgraph
        trial.buildable_edges_cache = {c: edges.copy() for c, edges in board.buildable_edges_cache.items()}
        trial.player_port_resources_cache = {c: ports.copy() for c, ports in board.player_port_resources_cache.items()}
        return trial

    def copy(self):
        return self.snapshot(self)


class Fast25(Fast):
    LABEL = "Fast"

    @staticmethod
    def select_move(color, hand, board, actions, offered, table):
        return Fast.select_move(color, hand, PlanningBoard.snapshot(board), actions, offered, table)
