"""Count opponent action families in archived simulator training games."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from catanatron.serialization import action_record_from_json
from bots.v20_10 import KINDS, context
from .eval_midgame_corpus import Board, read_trace, start_game
from .v18_corpus import ARCHIVE, split_for_seed
from .v20_value import CACHE


def training_boards(cache):
    for path in sorted(cache.glob("*.json.gz")):
        key = path.name.removesuffix(".json.gz")
        source, _, seed = key.rpartition("-")
        if source in ARCHIVE and seed.isdecimal() and split_for_seed(int(seed)) == "train":
            yield Board(key, int(seed), source)


def extract(board):
    doc = read_trace(board, CACHE)
    game = start_game(board, doc)
    counts = Counter()
    for payload in doc["records"]:
        record = action_record_from_json(payload)
        key = context(game)
        action = record.action
        # Dynamic domestic offers are generated separately from the legal list.
        # Recorded purchases can contain the drawn card, unlike legal moves.
        if key and action.action_type in KINDS and any(
                a.action_type == action.action_type for a in game.playable_actions):
            counts[key, action.action_type] += 1
        game.execute(action, action_record=record, validate_action=False)
    return counts


if __name__ == "__main__":
    boards = list(training_boards(CACHE))
    total = Counter()
    with ProcessPoolExecutor(3) as pool:
        for counts in pool.map(extract, boards, chunksize=8):
            total.update(counts)
    print(f"# {len(boards)} games, {sum(total.values())} moves")
    print("COUNTS = {")
    for key in sorted({k for k, _ in total}):
        row = tuple(total[key, kind] for kind in KINDS)
        if sum(row) >= 30:
            print(f"    {key}: {row},")
    print("}")
