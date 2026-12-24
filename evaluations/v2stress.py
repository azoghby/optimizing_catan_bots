"""One-worker, matched-prompt LocalV2Seat validation on the local reference engine."""
import argparse
from collections import Counter
from dataclasses import dataclass
import gzip
import json
from pathlib import Path
from random import Random
import subprocess
from time import monotonic, perf_counter_ns
from unittest.mock import patch

from .goal_arena import Mixed
from .goal_auction import Candidate as Auction
from .goal_v2sites import Candidate as Sites
from .hexbridge.agent import Seat
from .v2delivery import LocalV2Seat, needs_menu
from .v2field import Dealer, Skeptic, field_for

ROOT = Path(".local/ladder/v2stress")
BASE = 96230000
FIELDS = ("normal", "transfer", "mixed", "dealer", "auction")


@dataclass(frozen=True)
class Assignment:
    seed: int
    seat: int
    field: str
    third: bool

    def rivals(self):
        if self.field == "normal":
            return None
        if self.field == "mixed":
            return Mixed
        if self.field == "transfer":
            return field_for(self.seed, self.seat)
        if self.field == "dealer":
            others = [Dealer, Dealer, Skeptic]
        else:
            # Rotate Auction self-play and a cross-version Sites opponent.
            # Vary the third rival within each hero seat across blocks.
            cross_version = ((self.seed - BASE) // 20 + self.seat) % 2
            others = [Auction, Dealer, Sites if cross_version else Auction]
        Random(f"stress:{self.seed}").shuffle(others)
        others.insert(self.seat, None)
        return tuple(others)


def assignment(i):
    if not 0 <= i < 200:
        raise ValueError(i)
    # Coprime periods cover each seat and field combination once every 20 games.
    # Sample each combination once per 100 for the uncached third comparator.
    return Assignment(BASE + i, i % 4, FIELDS[i % 5], (i // 20 + i % 4 + i % 5) % 5 == 0)


def control(board):
    seat = Seat(board, "expert")
    seat.policy = Sites
    return seat


def emit(out, data):
    out.write(json.dumps(data, separators=(",", ":")) + "\n")


def decide(seat, d, hero, events):
    before = perf_counter_ns()
    answer = seat.decide(d, hero, events)
    return dict(ns=perf_counter_ns() - before, move=answer, target=seat.target,
                search=dict(seat.search_stats))


def differences(first, other):
    return [key for key in ("move", "target", "search") if first[key] != other[key]]


def run(job, out):
    """Save complete filtered prompts as full snapshots plus event suffixes."""
    from .hexbridge import local

    counts = Counter()
    elapsed_ns = Counter()
    rivals = job.rivals()

    class Paired(Seat):
        def __init__(self, board):
            super().__init__(board, "expert")
            self.actors = {"sites": control(board), "cached": LocalV2Seat(board, cached=True)}
            if job.third:
                self.actors["plain"] = LocalV2Seat(board)
            self.cursor = 0
            emit(out, dict(board=board, job=vars(job)))

        def decide(self, d, hero, events):
            names = list(self.actors)
            shift = (job.seed + counts["calls"]) % len(names)
            results = {}
            for key in names[shift:] + names[:shift]:
                result = decide(self.actors[key], d, hero, events)
                elapsed_ns[key] += result["ns"]
                results[key] = result
            base = results["sites"]
            counts["calls"] += 1
            counts["menu"] += needs_menu(d, hero, True)
            counts["responses"] += bool(d["trades"] and d["currentPlayer"] != hero)
            counts["counters"] += base["move"].get("counterTo") is not None
            changes = {k: differences(base, results[k]) for k in names[1:]}
            for key, mismatch in changes.items():
                counts.update(f"{key}_{kind}" for kind in mismatch)
            if any(changes.values()):
                counts["mismatches"] += 1
                print("difference", job.seed, counts["calls"], changes, flush=True)
            emit(out, dict(hero=hero, state=d, delta=events[self.cursor:], results=results))
            self.cursor = len(events)
            return base["move"]

    def make(board, mode):
        return Paired(board) if mode == "expert" else Seat(board, mode)

    started = monotonic()
    with patch.object(local, "Seat", make):
        row = local.run(job.seed, "expert", job.seat, rival_policy=rivals,
                        matched=True, action_limit=6000)
    return dict(**vars(job), **counts, elapsed_ns=dict(elapsed_ns), seconds=round(monotonic()-started, 3),
                hero=row["hero"], winner=row["winner"], actions=row["actions"], turns=row["turns"],
                offers=row["counts"].get("proposeTrade", 0), hero_moves=row["hero_moves"])


def ledger(folder, *, revision=None):
    """Require one contiguous experiment before any audit, replay or resume."""
    rows = [json.loads(line) for line in (folder / "summary.jsonl").read_text().splitlines()]
    for i, summary in enumerate(rows):
        if summary.get("seed") != BASE + i:
            raise ValueError(("Unexpected summary seed", i, summary.get("seed")))
        if not summary.get("revision"):
            raise ValueError(("Missing source revision", i))
        if revision is None:
            revision = summary["revision"]
        if revision != summary["revision"]:
            raise ValueError(("Mixed source revisions", i, revision, summary["revision"]))
    return rows


def queue(start, count, seconds, folder=ROOT):
    """Write only completed boards. A new invocation can resume at a given index."""
    if start < 0 or count < 1 or start + count > 200:
        raise ValueError((start, count))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    folder.mkdir(parents=True, exist_ok=True)
    prior = ledger(folder, revision=revision) if (folder / "summary.jsonl").exists() else []
    if start != len(prior):
        raise ValueError(("Resume at the next index", len(prior)))
    stop = monotonic() + seconds
    for i in range(start, start + count):
        if monotonic() >= stop:
            break
        job = assignment(i)
        path = folder / f"{job.seed}.jsonl.gz"
        if path.exists():
            raise FileExistsError(path)
        partial = path.with_suffix(".partial")
        with gzip.open(partial, "xt", compresslevel=2) as out:
            row = run(job, out)
            row["revision"] = revision
            emit(out, dict(summary=row))
        partial.rename(path)
        with (folder / "summary.jsonl").open("a") as out:
            emit(out, row)
        print(i+1, job.field, job.seat, row["actions"], row["calls"],
              row.get("mismatches", 0), row["seconds"], flush=True)


def read_trace(path):
    """Check the frozen assignment, redaction, actions and timing totals."""
    from .v2privacy import check_view

    with gzip.open(path, "rt") as src:
        header = json.loads(next(src))
        rows = [json.loads(line) for line in src]
    summary = rows.pop()["summary"]
    job = assignment(summary["seed"] - BASE)
    if (header["job"] != vars(job) or any(summary[k] != v for k, v in vars(job).items())
            or len(rows) != summary["calls"]):
        raise ValueError("Unexpected assignment or missing frames")
    expected = {"sites", "cached"} | ({"plain"} if job.third else set())
    timings = Counter()
    moves = Counter()
    mismatches = 0
    for frame in rows:
        check_view(frame["state"], frame["hero"], frame["delta"])
        results = frame["results"]
        if set(results) != expected or frame["hero"] != summary["hero"]:
            raise ValueError("Incomplete pairing")
        if frame["state"]["turnOrder"][job.seat] != frame["hero"]:
            raise ValueError("Wrong seat")
        for key, result in results.items():
            if result["ns"] < 0:
                raise ValueError("Invalid duration")
            timings[key] += result["ns"]
        moves[results["sites"]["move"]["type"]] += 1
        mismatches += any(differences(results["sites"], r) for r in results.values())
    if (moves != summary["hero_moves"] or timings != summary["elapsed_ns"]
            or mismatches != summary.get("mismatches", 0)):
        raise ValueError("Reconstructed totals differ from original run")
    return header["board"], rows, summary


def _snapshot(rows, index):
    return (rows[index]["state"], rows[index]["hero"],
            [e for frame in rows[:index + 1] for e in frame["delta"]])


def _evidence(memory):
    if memory is None:
        return None
    return (memory.worlds, memory.rng.getstate(), vars(memory.knights),
            memory.trade_responses, {c: p.demand for c, p in memory.preferences.items()},
            memory.index, memory.buildings, memory.offered_terms)


def late_theft(board, before, after):
    """Explicitly observe the pre-theft prompt normally handled by Seat.target."""
    from .hexbridge.position import color

    seat = LocalV2Seat(board, cached=True)
    old = None
    for d, name, events in (before, after):
        game = seat.geometry.project(d, name, events)
        actor, fresh = seat.policy(color(name)), Sites(color(name))
        for bot in (actor, fresh):
            bot.observe_openhex(game, events)
        if _evidence(actor._observed) != _evidence(fresh._observed):
            raise AssertionError("Late theft produced non-equivalent observations")
        if old is not None:
            rewritten = old != game.state.action_records[:len(old)]
            if rewritten and seat.actors.cache.reused:
                raise AssertionError("Rewrote earlier action without invalidating evidence")
            return rewritten, seat.actors.cache.rebuilds
        old = game.state.action_records


def check_board(geometry, d, game):
    """Detect equal-count differences in public piece type, location or owner."""
    from .hexbridge.position import color, xyz

    board = game.state.board
    visible = d["board"]
    expected = {geometry.nodes[xyz(p["vertex"])]: (color(p["player"]), name)
                for key, name in (("settlements", "SETTLEMENT"), ("cities", "CITY"))
                for p in visible.get(key, ())}
    roads = {geometry.edge(r): color(r["player"]) for r in visible.get("roads", ())}
    if expected != board.buildings or roads != {edge: c for edge, c in board.roads.items()
                                              if edge[0] < edge[1]}:
        raise ValueError("Piece history does not match public snapshot")


def _expect_refresh(geometry, d, partial):
    from .v2guard import PieceGuard, PieceMismatch

    try:
        PieceGuard(geometry).verify(d, partial)
    except PieceMismatch:
        return
    raise AssertionError("Guard accepted an omitted upgrade")


def missing_city(geometry, snapshot):
    """Detect a lost upgrade which can leave the total building count intact."""
    d, hero, events = snapshot
    city = next((i for i in reversed(range(len(events))) if events[i]["type"] == "cityBuilt"), None)
    if city is None:
        return None
    partial = events[:city] + events[city+1:]
    _expect_refresh(geometry, d, partial)
    try:
        projected = geometry.project(d, hero, partial)
    except ValueError:
        return "rejected"
    try:
        check_board(geometry, d, projected)
    except ValueError:
        return "stale"
    return "same"


def skipped_upgrade(board, rows):
    """Compare the next action and a later turn after omitting one hero upgrade."""
    counts = Counter()
    hero = rows[0]["hero"]
    first = next((i for i in range(1, len(rows))
                  if rows[i-1]["results"]["sites"]["move"]["type"] == "buildCity"
                  and any(e["type"] == "cityBuilt" and e.get("player") == hero
                          for e in rows[i]["delta"])), None)
    if first is None:
        return counts
    events = _snapshot(rows, first)[2]
    city = next(i for i, e in enumerate(events)
                if e["type"] == "cityBuilt" and e.get("player") == hero)
    target = events[city]["vertex"]
    original_turn = rows[first]["state"]["turnNumber"]
    later = next((i for i in reversed(range(first+1, len(rows)))
                  if rows[i]["state"]["turnNumber"] > original_turn
                  and rows[i]["state"]["currentPlayer"] == hero
                  and not rows[i]["state"].get("pendingAction")
                  and not rows[i]["state"]["trades"]), None)
    for name, index in (("next", first), ("later", later)):
        if index is None:
            continue
        d, actor, full = _snapshot(rows, index)
        expected = rows[index]["results"]["sites"]["move"]
        adapter = LocalV2Seat(board, cached=True)
        if adapter.decide(d, actor, full) != expected:
            raise AssertionError(("intact upgrade", index))
        partial = full[:city] + full[city+1:]
        _expect_refresh(adapter.geometry, d, partial)
        stale = adapter.decide(d, actor, partial)
        counts[name] += 1
        counts[name + "_changed"] += stale != expected
        counts[name + "_duplicate"] += (stale.get("type") == "buildCity"
                                       and stale.get("vertex") == target)
        if adapter.decide(d, actor, full) != expected:
            raise AssertionError(("upgrade refresh", index))
    return counts


def recovery(board, rows):
    """Adversarial local replay only. No deliberately stale move is submitted."""
    from .hexbridge.position import color
    from .v2privacy import perturb

    stats = Counter()
    theft = next((i for i in range(len(rows)-1)
                  if (rows[i]["state"].get("pendingAction") or {}).get("type") == "stealFromPlayer"
                  and any(e["type"] in ("resourceStolen", "nothingToSteal")
                          for e in rows[i+1]["delta"])), None)
    if theft is not None:
        rewritten, reads = late_theft(board, _snapshot(rows, theft), _snapshot(rows, theft+1))
        stats.update(theft=1, rewritten=int(rewritten), rebuilt=int(reads == 2))

    cached = LocalV2Seat(board, cached=True)
    last = _snapshot(rows, len(rows)-1)
    check_board(cached.geometry, last[0], cached.geometry.project(*last))
    stats["intact"] += 1
    city = missing_city(cached.geometry, last)
    if city:
        stats["missing_city_" + city] += 1
    stats.update(skipped_upgrade(board, rows))
    replies = [i for i, frame in enumerate(rows)
               if frame["state"]["trades"] and frame["hero"] != frame["state"]["currentPlayer"]]
    if len(replies) < 2:
        return stats
    early, late = replies[0], replies[-1]
    start, end = _snapshot(rows, early), _snapshot(rows, late)
    for i, snap in ((early, start), (late, end), (early, start), (late, end)):
        if cached.decide(*snap) != rows[i]["results"]["cached"]["move"]:
            raise AssertionError(("rewind", i))
    stats["rewound"] += 1

    d, hero, events = end
    move = rows[late]["results"]["cached"]["move"]
    project = cached.geometry.project
    flags = {}

    def vary(*args):
        game = project(*args)
        flags.update(perturb(game, color(hero), len(events)))
        return game

    with patch.object(cached.geometry, "project", vary):
        if cached.decide(*end) != move:
            raise AssertionError(("placeholder", late))
    stats["altered"] += bool(flags.get("resources") or flags.get("development"))
    stats["shadow"] += 1

    # Omitting a setup payout keeps the rendered board intact but contradicts
    # stock. Both paths must fall back, then reconstruct the full evidence.
    index = next((i for i, e in enumerate(events)
                  if e["type"] == "setupResourcesGranted" and e.get("resources")), None)
    if index is not None:
        partial = events[:index] + events[index+1:]
        stale = cached.decide(d, hero, partial)
        if stale != LocalV2Seat(board).decide(d, hero, partial):
            raise AssertionError(("partial fallback", late))
        if cached.actors.cache._evidence is not None:
            raise AssertionError(("partial retained evidence", late))
        if cached.decide(*end) != move:
            raise AssertionError(("refresh", late))
        stats.update(refreshed=1, partial_action_changed=int(stale != move))
    return stats


def distribution(ns):
    values = sorted(ns)
    return dict(n=len(values), seconds=round(sum(values) / 1e9, 3),
                ms=[round(values[int(q * (len(values)-1))] / 1e6, 3)
                    for q in (.5, .95, .99, 1.)])


def shadow(board, rows, seed):
    """Replay the full history, changing only synthetic hidden placeholders."""
    from .hexbridge.position import color
    from .v2privacy import perturb

    seat = LocalV2Seat(board, cached=True)
    project = seat.geometry.project
    counts = Counter()
    events = []

    def vary(d, hero, past):
        game = project(d, hero, past)
        check_board(seat.geometry, d, game)
        flags = perturb(game, color(hero), seed * 100000 + len(past))
        counts.update(flags)
        counts["projected"] += 1
        counts["changed"] += flags["resources"] or flags["development"]
        return game

    with patch.object(seat.geometry, "project", vary):
        for index, frame in enumerate(rows):
            events.extend(frame["delta"])
            result = decide(seat, frame["state"], frame["hero"], events)
            expected = frame["results"]["sites"]
            mismatch = differences(expected, result)
            if mismatch:
                raise AssertionError((seed, index, mismatch, expected, result))
            counts["checked"] += 1
    return counts


def replay(start, count, seconds, folder=ROOT):
    if start < 0 or count < 1 or start + count > 200:
        raise ValueError((start, count))
    logged = ledger(folder)
    if start + count > len(logged):
        raise ValueError("Request only completed stress boards")
    stop = monotonic() + seconds
    for i in range(start, start + count):
        if monotonic() >= stop:
            break
        seed = assignment(i).seed
        board, rows, summary = read_trace(folder / f"{seed}.jsonl.gz")
        if summary["seed"] != seed or summary != logged[i]:
            raise ValueError("Unexpected replay summary")
        counts = shadow(board, rows, seed)
        print(json.dumps(dict(seed=seed, **counts)), flush=True)


def audit(count, *, recover=False, folder=ROOT):
    """Recheck completed records without opening any other trial directory."""
    from collections import defaultdict

    logged = ledger(folder)
    if not 0 < count <= len(logged):
        raise ValueError("Request a complete prefix of the stress queue")
    counts = defaultdict(Counter)
    times = defaultdict(lambda: defaultdict(list))
    probes = Counter()
    failures = []
    layouts = set()
    for i, entry in enumerate(logged[:count]):
        job = assignment(i)
        board, rows, summary = read_trace(folder / f"{job.seed}.jsonl.gz")
        if summary["seed"] != BASE + i or entry != summary:
            raise ValueError(("Unmatched summary", job.seed))
        layout = tuple(sorted(json.dumps(tile, sort_keys=True) for tile in board["tiles"]))
        if layout in layouts:
            raise ValueError(("Repeated terrain and dice layout", job.seed))
        layouts.add(layout)
        if recover:
            try:
                probes.update(recovery(board, rows))
            except Exception as exc:
                failures.append((job.seed, type(exc).__name__, str(exc)))
        groups = ["all", job.field, "primary" if i < 100 else "extension"]
        if job.third:
            groups.append("three_way")
        for group in groups:
            c = counts[group]
            c.update({key: summary.get(key, 0) for key in
                      ("calls", "actions", "turns", "offers", "responses", "menu", "counters",
                       "mismatches", "cached_move", "cached_target", "cached_search", "plain_move",
                       "plain_target", "plain_search")})
            c["games"] += 1
            c["faster"] += summary["elapsed_ns"]["cached"] < summary["elapsed_ns"]["sites"]
            c[f"seat{job.seat}"] += 1
            c["plain_games"] += job.third
            for frame in rows:
                d, hero = frame["state"], frame["hero"]
                if needs_menu(d, hero, True):
                    c["menu_confirm"] += frame["results"]["sites"]["move"]["type"] == "confirmTrade"
                    c["menu_multi"] += len(d["trades"]) > 1
                    c["menu_detached"] += all(t["counterTo"] is not None for t in d["trades"])
                if d["trades"] and d["currentPlayer"] != hero:
                    c["reply_" + frame["results"]["sites"]["move"]["type"]] += 1
                for name, result in frame["results"].items():
                    times[group][name].append(result["ns"])
    return dict(groups={group: dict(counts=c,
                                   timing={k: distribution(v) for k, v in times[group].items()})
                        for group, c in counts.items()}, probes=probes, failures=failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--seconds", type=float, default=float("inf"))
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--recover", action="store_true")
    parser.add_argument("--shadow", action="store_true")
    args = parser.parse_args()
    if args.shadow:
        replay(args.start, args.count, args.seconds)
    elif args.report or args.recover:
        report = audit(args.count, recover=args.recover)
        print(json.dumps(report, indent=2))
        if report["failures"] or report["groups"]["all"]["counts"]["mismatches"]:
            raise SystemExit("A paired decision or recovery probe failed")
    else:
        queue(args.start, args.count, args.seconds)
