"""Replay archived post-roll decisions and find current Fast passes with a payable draw."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path

from catanatron import Color
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.serialization import action_record_from_json, state_from_json
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck

from bots.land_strategy import DEVELOPMENT
from bots.turn_search import fund
from bots.v20_negotiation import Fast211


def load(path):
    with gzip.open(path, "rt") as stream:
        doc = json.load(stream)
    game = state_from_json(doc["base"], [Fast211(Color[c]) for c in doc["base"]["colors"]])
    return game, doc["records"]


def scan(path):
    game, records = load(path)
    found = []
    state = game.state
    for index, payload in enumerate(records):
        record = action_record_from_json(payload)
        color = record.action.color
        if (record.action.action_type == T.END_TURN and state.development_listdeck
                and get_actual_victory_points(state, color) >= game.vps_to_win - 2):
            hand = get_player_freqdeck(state, color)
            ports = state.board.get_player_port_resources(color)
            rates = tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)
            payment = fund(DEVELOPMENT, hand, state.resource_freqdeck, rates, (0,)*5)
            if payment:
                move = Fast211(color).decide(game, game.playable_actions)
                found.append(dict(index=index, points=get_actual_victory_points(state, color),
                                  first=move.action_type.name, hand=hand, trade=payment[2]))
        game.execute(record.action, validate_action=False, action_record=record)
    return dict(board=path.name, records=len(records), decisions=found)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, default=7)
    args = parser.parse_args()
    files = sorted(p for p in args.cache.glob("*.json.gz") if p.name.startswith(("v_7-", "v_15-", "mixed-")))
    with ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(scan, files, chunksize=4):
            print(json.dumps(row), flush=True)
