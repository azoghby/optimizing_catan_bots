"""Paired closed-loop Sites and Auction games under the same causal network model."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
from math import comb
from pathlib import Path
from random import Random
from statistics import median
from subprocess import check_output
from time import monotonic
from unittest.mock import patch

from .hexbridge.replay import BUILD_COSTS
from .v2clock import TRADE_ACTIONS
from .v2jitter import Controller, Step

BASE = 8450000
TRANSFER = 8460000
EXTRA = 6000
POLICIES = ("auction", "sites")
SEATS = ("red", "blue", "white", "orange")  # local.run uses list(PlayerColor).
ROOT = Path(".local/ladder/clockmatch")


def schedule(i, transfer=False):
    if transfer:
        return TRANSFER + i, i % 4, "transfer"
    return BASE + i, i % 4, ("mixed" if i // 4 % 2 else "normal")


def matches_assignment(row, i, transfer):
    seed, seat, field = schedule(i, transfer)
    winner = row.get("winner")
    return ((row.get("seed"), row.get("seat"), row.get("field")) == (seed, seat, field)
            and row.get("extra") == EXTRA and row.get("hero") == SEATS[seat]
            and winner in SEATS and row.get("won") == int(winner == SEATS[seat]))


def economics(events, hero):
    """Audit the observed hand only. Count direct purchase conversions once per deal."""
    hand, totals = Counter(), Counter()
    before = None
    own = False
    counters = set()
    for e in events:
        kind, actor = e["type"], e.get("player")
        if kind in ("diceRolled", "turnEnded"):
            own = kind == "diceRolled" and actor == hero
            before = None
        if kind == "tradeProposed" and e.get("counterTo") is not None:
            counters.add(e["tradeId"])
        if kind in BUILD_COSTS and actor == hero:
            cost = Counter(BUILD_COSTS[kind])
            if before is not None:
                totals["converted"] += 1
                totals["enabled"] += int(not cost <= before)
            hand.subtract(cost)
            before = None
        if kind in ("bankTradeExecuted", "tradeExecuted") and hero in (actor, e.get("partner")):
            give, take = e["offering"], e["requesting"]
            if actor != hero:
                give, take = take, give
            domestic = kind == "tradeExecuted"
            before = hand.copy() if domestic and own else None
            if domestic:
                side = "active" if own else "passive"
                totals[side] += 1
                totals[side + "_paid"] += sum(give.values())
                totals[side + "_received"] += sum(take.values())
                if e["tradeId"] in counters:
                    totals[side + "_counter"] += 1
            hand.subtract(give)
            hand.update(take)
        if kind == "resourcesProduced":
            hand.update(e["production"].get(hero, {}))
            before = None
        if actor == hero and kind in ("setupResourcesGranted", "yearOfPlentyPlayed"):
            hand.update(e["resources"])
            before = None
        if actor == hero and kind == "resourcesDiscarded":
            hand.subtract(e["resources"])
            before = None
        if kind == "resourceStolen" and hero in (actor, e["target"]):
            hand[e["resource"]] += 1 if actor == hero else -1
            before = None
        if kind == "monopolyPlayed":
            collected = e.get("collected", {})
            change = sum(collected.values()) if actor == hero else -collected.get(hero, 0)
            hand[e["resource"]] += change
            before = None
        if min(hand.values(), default=0) < 0:
            raise ValueError(("negative visible hand", hero, kind, hand))
    totals["net"] = sum(totals[k + "_received"] - totals[k + "_paid"] for k in ("active", "passive"))
    return dict(totals)


def play(i, name, transfer=False):
    from .hexbridge import local
    from .goal_arena import Mixed
    from .goal_auction import Candidate as Auction
    from .goal_v2sites import Candidate as Sites
    from .v2menu import MenuSeat

    seed, seat, field = schedule(i, transfer)
    if transfer:
        from .v2field import field_for
        rival = field_for(seed, seat)
    else:
        rival = Mixed if field == "mixed" else None
    started = monotonic()
    class ObservedClock(Controller):
        def request(self, read=True):
            elapsed = super().request(read)
            if not read:
                self.count["posts"] += 1
                self.count["late_posts"] += int(self.left <= 0)
                self.count["missed_posts"] += int(self.left + elapsed // 2 <= 0)
            return elapsed

    clock = ObservedClock(f"clockmatch:{seed}", EXTRA)
    ordinary = local.Seat
    evidence = None
    misses = []
    calls = Counter()

    class Measured(MenuSeat):
        def decide(self, state, hero, events):
            nonlocal evidence
            evidence = events
            calls["all"] += 1
            if state["currentPlayer"] != hero:
                return super().decide(state, hero, events)
            step = Step.from_view(state, {"type": ""})
            allowed = clock.prepare(step)
            move = super().decide(state, hero, events, allow_offers=allowed)
            kind = move["type"]
            if not allowed and kind in TRADE_ACTIONS and kind != "confirmTrade":
                raise RuntimeError(("violated stop", seed, kind))
            calls["limited"] += int(not allowed)
            calls["late_deals"] += int(not allowed and kind == "confirmTrade")
            calls["trade_posts"] += int(kind in TRADE_ACTIONS)
            previous = clock.count["miss"]
            clock.submit(kind, step.live)
            if clock.count["miss"] > previous:
                misses.append((state["turnNumber"], kind, clock.margins[-1]))
            return move

    def factory(board, mode):
        return Measured(board) if mode == "expert" else ordinary(board, mode)

    with patch.object(local, "Seat", factory):
        result = local.run(seed, "expert", seat, hero_policy={"auction": Auction, "sites": Sites}[name],
                           rival_policy=rival, matched=True, action_limit=6000)
    hero = result["hero"]
    stats = result["market"][hero]
    trade = economics(evidence, hero)
    if (clock.trading or trade["net"] != stats.get("net_cards", 0)
            or trade.get("active", 0) != stats.get("own_turn", 0)
            or trade.get("passive", 0) != stats.get("other_turn", 0)
            or clock.count["offers"] != stats.get("offers", 0)
            or clock.count["deals"] != stats.get("own_turn", 0)
            or calls["all"] != sum(result["hero_moves"].values())):
        raise RuntimeError(("inconsistent audit", seed, stats, trade, calls))
    return dict(i=i, seed=seed, seat=seat, field=field, policy=name, hero=hero,
                won=int(result["winner"] == hero), winner=result["winner"], turns=result["turns"],
                legal=result["actions"], ms95=result["hero_p95_ms"], msmax=result["hero_max_ms"],
                elapsed=round(monotonic()-started, 3), calls=calls, stats=stats, trade=trade,
                clock=clock.count, margins=clock.margins, misses=misses)


def engine_revisions():
    """The patched ladder tree is a copy. Record its upstream separately."""
    import openhex

    project = Path(__file__).resolve().parents[1]
    reference = Path(openhex.__file__).resolve().parent
    checkout = next((p for p in reference.parents if (p / ".git").exists()), None)
    upstream = project / ".upstream"
    if checkout is None or checkout == project or not (upstream / ".git").exists():
        raise RuntimeError("Use the pinned OpenHex and Catanatron checkouts")
    return {name: check_output(["git", "-C", str(folder), "rev-parse", "HEAD"], text=True).strip()
            for name, folder in (("openhex", checkout), ("catanatron_upstream", upstream))}


def source_files():
    """Logical names keep identical runs portable between checkout locations."""
    import catanatron
    import openhex
    from services import hidden_info

    base = Path(__file__).resolve().parent
    sources = [base / name for name in ("v2clockmatch.py", "v2jitter.py", "v2clock.py", "v2menu.py",
                                       "goal_v2sites.py", "goal_auction.py", "goal_v2core.py",
                                       "goal_v2land.py", "goal_arena.py", "v2field.py",
                                       "eval_trade_styles.py", "goal_engine.sh")]
    sources.extend(base / f"goal_v2{name}.py" for name in
                   ("bargain", "win", "dev", "threat", "margin"))
    sources.extend(base / f"goal_{name}.py" for name in ("opposition", "fastsearch", "inference"))
    sources.extend(sorted((base / "hexbridge").glob("*.py")))
    sources.extend(sorted((base.parent / "bots").glob("*.py")))
    sources.extend((base.parent / "bots" / "models").glob("*.json"))
    sources.extend(base.parent / name for name in
                   ("browser/engine.py", "experiments/midgame_world.py", "patches/longest-road.patch"))
    files = {p.relative_to(base.parent).as_posix(): p for p in sources}
    for package in (catanatron, openhex):
        folder = Path(package.__file__).resolve().parent
        for p in folder.rglob("*.py"):
            files[f"engine/{package.__name__}/{p.relative_to(folder).as_posix()}"] = p
    files["engine/services/hidden_info.py"] = Path(hidden_info.__file__)
    return files


def source_id(revisions=None):
    if revisions is None:
        revisions = engine_revisions()
    hashes = {name: sha256(p.read_bytes()).hexdigest() for name, p in source_files().items()}
    manifest = dict(format=2, engines=revisions, files=hashes)
    return sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run(start, count, transfer=False, *, output=ROOT):
    root = output / "transfer" if transfer else output
    root.mkdir(parents=True, exist_ok=True)
    revision = check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    engines = engine_revisions()
    version = source_id(engines)
    # Check older blocks too, before extending a directory or filling a gap.
    for name in POLICIES:
        for path in root.glob(f"[0-9][0-9][0-9]-{name}.json"):
            old = json.loads(path.read_text())
            i = int(path.name[:3])
            if (old["version"] != version or old.get("engines") != engines
                    or old["i"] != i or old["policy"] != name
                    or not matches_assignment(old, i, transfer)):
                raise ValueError(("mismatched stored result, use a fresh --out directory", path))
    for i in range(start, start + count):
        for name in POLICIES if i % 2 == 0 else reversed(POLICIES):
            path = root / f"{i:03d}-{name}.json"
            if path.exists():
                continue
            row = dict(play(i, name, transfer), version=version, engines=engines,
                       revision=revision, extra=EXTRA)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(row, sort_keys=True) + "\n")
            tmp.replace(path)
            print(i, name, row["elapsed"], "seconds", flush=True)


def summarize(rows):
    stats, trade, clock, calls = Counter(), Counter(), Counter(), Counter()
    for r in rows:
        stats.update(r["stats"])
        trade.update(r["trade"])
        clock.update(r["clock"])
        calls.update(r["calls"])
    margins = sorted(m for row in rows for m in row["margins"])
    return dict(games=len(rows), wins=sum(r["won"] for r in rows),
                legal=sum(r["legal"] for r in rows), turns=sum(r["turns"] for r in rows),
                games_missed=sum(bool(r["misses"]) for r in rows),
                ms95_median=median(r["ms95"] for r in rows), msmax=max(r["msmax"] for r in rows),
                minimum_ms=min(margins, default=None),
                p05_ms=margins[int(.05 * (len(margins)-1))] if margins else None,
                calls=calls, stats=stats, trade=trade, clock=clock)


def paired(rows, transfer=False):
    if len({(row["version"], json.dumps(row.get("engines"), sort_keys=True)) for row in rows}) != 1:
        raise ValueError("Mixed source fingerprints or empty sample")
    arms = {name: [] for name in POLICIES}
    for i, grouped in groupby(sorted(rows, key=lambda row: row["i"]), key=lambda row: row["i"]):
        group = list(grouped)
        if (sorted(r["policy"] for r in group) != list(POLICIES)
                or any(not matches_assignment(r, i, transfer) for r in group)):
            raise ValueError(("unmatched board", i))
        for r in group:
            arms[r["policy"]].append(r)
    gains = [s["won"] - a["won"] for a, s in zip(arms["auction"], arms["sites"])]
    pos, neg = gains.count(1), gains.count(-1)
    d = pos + neg
    p = min(1., 2 * sum(comb(d, j) for j in range(min(pos, neg)+1)) / 2**d)
    rng = Random(8450000)
    n = len(gains)
    samples = sorted(100 * sum(rng.choices(gains, k=n)) / n for _ in range(10000))
    return dict(n=n, gains=pos, losses=neg, delta_pp=100*sum(gains)/n,
                ci95=[samples[249], samples[9749]], sign_p=p,
                **{name: summarize(arm) for name, arm in arms.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int)
    parser.add_argument("--out", type=Path, default=ROOT)
    parser.add_argument("--transfer", action="store_true", help="Independent shuffled rival field")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    if args.count is None:
        args.count = 48 if args.transfer else 64
    size = 48 if args.transfer else 128
    if args.count < 1 or args.start < 0 or args.start + args.count > size:
        parser.error(f"Expected a nonempty subset of the {size}-board schedule")
    if not args.report:
        run(args.start, args.count, args.transfer, output=args.out)
        return
    root = args.out / "transfer" if args.transfer else args.out
    rows = []
    for i in range(args.start, args.start + args.count):
        for name in POLICIES:
            path = root / f"{i:03d}-{name}.json"
            row = json.loads(path.read_text())
            if (row.get("i") != i or row.get("policy") != name
                    or not matches_assignment(row, i, args.transfer)):
                raise ValueError(("unexpected report assignment", path))
            rows.append(row)
    if args.transfer:
        print("transfer", json.dumps(paired(rows, transfer=True)))
        return
    for group in ("all", "normal", "mixed"):
        sample = [r for r in rows if group == "all" or r["field"] == group]
        if sample:
            print(group, json.dumps(paired(sample)))


if __name__ == "__main__":
    main()
