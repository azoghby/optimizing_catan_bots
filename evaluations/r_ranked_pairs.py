"""Matched legal return alternatives from completed ranked draft prefixes only."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from catanatron.models.enums import ActionType as T

from .goal_auctionv21 import Candidate as Champion
from .r_corridors import qualifying
from .r_draft_pairs import alternative

ARCHIVE = Path(".local/ladder/live2/replays")
OUTPUT = Path(".local/ladder/relite-audit/ranked-pairs.jsonl")
THROUGH = "2026-12-24T23:38:05.625593+00:00"
TRAIN = "2026-12-24T18:54:52.721889+00:00"
VALIDATION = "2026-12-24T21:48:10.503912+00:00"
FIELDS = ("normal", "mixed", "transfer", "resistant")
SELECTOR = "auctionv21_ranked_runner_up_v1"


def public_prefix(doc):
    """Expose no recorded action at or after the hero's return settlement."""
    order = doc["turnOrder"]
    hero, = (p["color"] for p in doc["players"] if p["name"] == "CatanOfflineExpert")
    seat = order.index(hero)
    actors = (order + order[::-1])[:7-seat]
    prefix = []
    for event in doc["events"]:
        if event["type"] == "setupResourcesGranted":
            continue
        if event["player"] != actors[len(prefix)//2]:
            raise ValueError("Wrong placement order")
        if event["type"] == "setupSettlementPlaced" and len(prefix) % 2 == 0:
            move = dict(type="placeInitialSettlement", vertex=event["vertex"])
        elif event["type"] == "setupRoadPlaced" and len(prefix) % 2 == 1:
            move = dict(type="placeInitialRoad", edge=event["vertices"])
        else:
            raise ValueError("Expected alternating settlements and roads")
        prefix.append((event["player"], move))
        if len(prefix) == 2*len(actors):
            break
    if len(prefix) != 2*len(actors) or any(
            doc["board"].get(k) for k in ("cities", "settlements", "roads")):
        raise ValueError("Incomplete prefix or nonempty starting board")
    return dict(board=doc["board"], config=doc["config"], order=order, seat=seat, prefix=prefix)


def canonical_board(board):
    """Ignore tile ordering, port ordering and port endpoint orientation."""
    def key(value):
        return json.dumps(value, sort_keys=True)

    ports = [dict(p, vertices=sorted(p["vertices"], key=key)) for p in board.get("ports", ())]
    return key(dict(board, tiles=sorted(board["tiles"], key=key), ports=sorted(ports, key=key)))


def schedule(folder, through, train, validation, start, cycles, after=None):
    if not train < validation < through or start < 0 or cycles < 1:
        raise ValueError("Expected chronological splits and positive cycles")
    games = []
    seen = set()
    maps = set()
    for path in folder.glob("????????????????.json"):
        doc = json.loads(path.read_text())
        if (not qualifying(doc) or doc["completedAt"] > through
                or doc["config"]["diceMode"] != "random"):
            continue
        data = public_prefix(doc)
        game = doc["gameId"]
        board_key = sha256(json.dumps(data["board"], sort_keys=True).encode()).hexdigest()
        identity = canonical_board(data["board"])
        if game in seen or identity in maps:
            raise ValueError("Duplicate board")
        seen.add(game)
        maps.add(identity)
        date = doc["completedAt"]
        group = "train" if date <= train else "validation" if date <= validation else "test"
        games.append((date, game, board_key, group, data))
    if len(games) >= 10000 or len({r[3] for r in games}) != 3:
        raise ValueError("Require three nonempty groups and fewer than 10000 boards")
    if after is not None and not (validation <= after < through and any(
            date == after for date, *_ in games) and any(date > after for date, *_ in games)):
        raise ValueError("Expected a known cutoff followed by fresh evaluation boards")
    for repeat in range(cycles):
        for offset in range(len(FIELDS)):
            for index, (date, game, board_key, group, data) in enumerate(sorted(games)):
                if after is not None and date <= after:
                    continue
                seed = start + (repeat*len(FIELDS) + offset)*10000 + index
                field = FIELDS[(index+offset) % len(FIELDS)]
                yield dict(seed=seed, id=game, board_key=board_key, date=date, fold=group,
                           repeat=repeat, field=field, seat=data["seat"], selector=SELECTOR), data


def pair(meta, data):
    from openhex import GameState, PlayerColor
    from openhex.json_codec import _board_from_json, _config_from_json
    from .goal_arena import Mixed, Normal
    from .hexbridge.local import run
    from .ranked_field import field_for as resistant
    from .v2field import field_for

    seed, seat = meta["seed"], data["seat"]
    rivals = {"normal": Normal, "mixed": Mixed, "transfer": field_for(seed, seat),
              "resistant": resistant(seed, seat)}[meta["field"]]
    row = dict(meta)
    for arm in ("a", "b"):
        class Pick(Champion):
            def decide(self, game, actions):
                choice = super().decide(game, actions)
                s = game.state
                if not s.is_initial_build_phase or choice.action_type != T.BUILD_SETTLEMENT:
                    return choice
                first, = (n for n, (owner, _) in s.board.buildings.items() if owner == self.color)
                if len(s.board.buildings) != 7-seat:
                    raise ValueError("Wrong return prompt")
                other, choice_data = alternative(s.board.map, first, choice, actions,
                                                 lambda menu: Champion(self.color).decide(game, menu))
                if arm == "a":
                    row.update(choice_data)
                    return choice
                if any(row[k] != v for k, v in choice_data.items()):
                    raise ValueError("Factual prefix changed")
                return other

        state = GameState.new_game(_config_from_json(data["config"]), _board_from_json(data["board"]),
                                   list(map(PlayerColor, data["order"])))
        result = run(seed, "expert", seat, initial=state, prefix=data["prefix"], hero_policy=Pick,
                     rival_policy=rivals, matched=True, action_limit=6000)
        if result["hero"] != data["order"][seat] or "x_b" not in row:
            raise ValueError("Missing intervention")
        row["winner_"+arm] = int(result["hero"] == result["winner"])
        row["turns_"+arm] = result["turns"]
        row["max_ms_"+arm] = result["hero_max_ms"]
    row["delta"] = row["winner_b"] - row["winner_a"]
    return row


def collect(folder, output, through, train, validation, start, cycles, after=None):
    tasks = list(schedule(folder, through, train, validation, start, cycles, after))
    output.parent.mkdir(exist_ok=True, parents=True)
    prior = output.read_text().splitlines() if output.exists() else []
    if len(prior) > len(tasks):
        raise ValueError("Existing ledger exceeds schedule")
    per_board = {}
    with output.open("a") as stream:
        for i, (meta, data) in enumerate(tasks):
            row = json.loads(prior[i]) if i < len(prior) else pair(meta, data)
            if (any(row[k] != v for k, v in meta.items()) or row["a"] == row["b"]
                    or any(row[k] not in (0, 1) for k in ("winner_a", "winner_b"))
                    or row["delta"] != row["winner_b"] - row["winner_a"]):
                raise ValueError("Unexpected ledger entry")
            choices = [row[k] for k in ("first", "a", "b", "x_a", "x_b")]
            if per_board.setdefault(row["id"], choices) != choices:
                raise ValueError("Choice changed between continuations")
            if i >= len(prior):
                print(json.dumps(row), file=stream, flush=True)
                print(i+1, row["fold"], row["field"], flush=True)


def grouped(rows, cycles):
    """Produce one row per game with a continuous, equally weighted response."""
    groups, seeds, boards = defaultdict(list), set(), {}
    if cycles < 1:
        raise ValueError("Expected at least one complete set of opponent fields")
    for row in rows:
        game = row["id"]
        if row["seed"] in seeds or boards.setdefault(row["board_key"], game) != game:
            raise ValueError("Duplicate seed or board")
        if (any(row[k] not in (0, 1) for k in ("winner_a", "winner_b"))
                or row["delta"] != row["winner_b"] - row["winner_a"]):
            raise ValueError("Invalid labels")
        seeds.add(row["seed"])
        groups[game].append(row)
    expected = {(i, field) for i in range(cycles) for field in FIELDS}
    for batch in groups.values():
        if len(batch) != len(expected) or {(r["repeat"], r["field"]) for r in batch} != expected:
            raise ValueError("Missing or duplicated continuation field")
        result = {k: batch[0][k] for k in ("id", "board_key", "date", "seat", "fold", "first",
                                          "selector", "a", "b", "x_a", "x_b")}
        if any(r[k] != v for k, v in result.items() for r in batch):
            raise ValueError("Inconsistent draft or split across repetitions")
        result["n"] = len(batch)
        result["rate_a"] = sum(r["winner_a"] for r in batch)/len(batch)
        result["rate_b"] = sum(r["winner_b"] for r in batch)/len(batch)
        result["mean_delta"] = sum(r["delta"] for r in batch)/len(batch)
        yield result


def report(boards, weights):
    """Evaluate a fixed recommendation on whole maps with balanced repetitions."""
    if (not boards or len({b["id"] for b in boards}) != len(boards)
            or len({(b["n"], b["fold"]) for b in boards}) != 1):
        raise ValueError("Expected a single balanced fold of unique maps")
    original = runner = chosen = switches = 0
    for b in boards:
        if set(weights) != set(b["x_a"]) or set(weights) != set(b["x_b"]):
            raise ValueError("Feature schema mismatch")
        delta = sum((b["x_b"][k] - b["x_a"][k])*v for k, v in weights.items())
        take = delta > .025
        switches += take
        original += b["rate_a"] * b["n"]
        runner += b["rate_b"] * b["n"]
        chosen += b["rate_b" if take else "rate_a"] * b["n"]
    return dict(boards=len(boards), continuations=sum(b["n"] for b in boards),
                champion=round(original), runner_up=round(runner), model=round(chosen),
                switched_boards=switches)


def export(folder, output, through, train, validation, start, cycles, group, after=None, model=None):
    """Select by scheduled position before deserializing an outcome."""
    tasks = list(schedule(folder, through, train, validation, start, cycles, after))
    rows = []
    with output.open() as stream:
        for meta, _ in tasks:
            line = next(stream, None)
            if line is None:
                raise ValueError("Incomplete ledger")
            if meta["fold"] == group:
                row = json.loads(line)
                if any(row[k] != v for k, v in meta.items()):
                    raise ValueError("Assignment mismatch")
                rows.append(row)
        if next(stream, None) is not None:
            raise ValueError("Ledger exceeds the scheduled number of pairs")
    boards = list(grouped(rows, cycles))
    if model:
        snapshot = json.loads(model.read_text())
        print(json.dumps(report(boards, snapshot["win_delta_weights"])))
    else:
        for result in boards:
            print(json.dumps(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, default=ARCHIVE)
    p.add_argument("--output", type=Path, default=OUTPUT)
    p.add_argument("--through", default=THROUGH)
    p.add_argument("--after", help="Use only new evaluation maps after this prior cutoff")
    p.add_argument("--train", default=TRAIN)
    p.add_argument("--validation", default=VALIDATION)
    p.add_argument("--start", type=int, default=96800000)
    p.add_argument("--cycles", type=int, default=2)
    p.add_argument("--export", choices=("train", "validation", "test"))
    p.add_argument("--model", type=Path, help="Evaluate frozen win-delta weights for this fold")
    args = vars(p.parse_args())
    group = args.pop("export")
    if group:
        export(**args, group=group)
    else:
        if args.pop("model"):
            p.error("Choose the fold to score with --export")
        collect(**args)
