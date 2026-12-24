"""Reproduce a stratified R26 sample with seat-filtered traces. Offline only."""
import argparse
from collections import Counter, defaultdict
from copy import copy
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
import sys
from time import perf_counter, time
from unittest.mock import patch

from .v2disagreement import CHECKS, check, ledger, material, won

ROOT = Path(__file__).resolve().parents[1] / ".local/ladder"
OUT = ROOT / "valueaudit"
ARMS = ("auction", "v2sites")
STRATA = ("neither", "gain", "loss", "both")
REVISION = "a3c179af0e0bdf9683024847315c34cd544c4a43"
COLORS = ("red", "blue", "white", "orange")  # OpenHex PlayerColor order in local.run
ARCHIVE_DIGEST = "cabdfd65892efca1cd07c5c07b6e6df256b2e15b397f149623f98533dc689216"


def outcome(a, b):
    return STRATA[2 * won(a) + won(b)]


def source():
    from . import v2disagreement
    with patch.object(v2disagreement, "ARMS", ARMS):
        pairs = list(v2disagreement.read_pairs(ROOT / "r26"))
    check(len(pairs) == 2048 and pairs[0][0]["seed"] == 2910000
          and pairs[0][0]["revision"] == REVISION, "expected completed R26 only")
    return pairs


def selection(pairs):
    """Select two from every field x seat x hero-outcome stratum before replay."""
    rng = Random(726112)
    cells = defaultdict(list)
    for a, b in pairs:
        cells[(a["field"], a["seat"], outcome(a, b))].append(a["seed"])
    check(len(cells) == 32, "strata")
    chosen = []
    for (field, seat, label), seeds in sorted(cells.items()):
        for seed in rng.sample(sorted(seeds), 2):
            chosen.append(dict(field=field, seat=seat, group=label, seed=seed))
    rng.shuffle(chosen)
    # Complete blocks of four rotate seats. Outcomes do not select these games.
    extra = [dict(field=("transfer", "ladder")[i // 4 % 2], seat=i % 4,
                  group="new", seed=98530000 + i) for i in range(96)]
    return chosen + extra


def replay(task, arm, refuse=None):
    from .goal_arena import play
    from .goal_auction import Candidate as Auction
    from .goal_v2sites import Candidate as Sites
    from .hexbridge import local

    events, frames = [], []
    offer_state = {}
    activity = local.activity
    # Paired diagnostic at the same root, independent of either chosen action.
    # Use the same offsets in both arms. Never send seed or timing to an actor.
    rng = Random(16281 + task["seed"])
    strides = dict(setup=1, reply=6, closing=6, other=12)
    offsets = {k: rng.randrange(n) for k, n in strides.items()}
    sequence = Counter()

    def capture(history, colors):
        events.extend(history)
        return activity(history, colors)

    BaseSeat = local.Seat

    class TraceSeat(BaseSeat):
        def __init__(self, board, mode):
            super().__init__(board, mode)
            self.trace = mode == "expert"
            if self.trace and refuse is not None:
                offer_state["board"] = board

        def decide(self, view, hero, history, **kwargs):
            if not self.trace:
                return super().decide(view, hero, history, **kwargs)
            me = next(p for p in view["players"] if p["color"] == hero)
            kind = "setup" if view["isSetupPhase"] else (
                "closing" if hero == view["currentPlayer"] else "reply") if view["trades"] else "other"
            probe = sequence[kind] % strides[kind] == offsets[kind]
            sequence[kind] += 1
            previous_target = self.target
            start = perf_counter()
            move = super().decide(view, hero, history, **kwargs)
            elapsed = perf_counter() - start
            if refuse is not None and len(history) == refuse[0]:
                check(move == dict(type="acceptTrade", tradeId=refuse[1]), "unexpected intervention root")
                offer_state["view"] = view
                move = dict(type="rejectTrade", tradeId=refuse[1])
            shadow = None
            if probe:
                other = copy(self)
                other.policy = Auction if arm == "v2sites" else Sites
                other.target, other.search_stats = previous_target, Counter()
                reply = BaseSeat.decide(other, view, hero, history, **kwargs)
                shadow = dict(move=reply, target=other.target)
            frames.append(dict(at=len(history), context=kind, shadow=shadow, turn=view["turnNumber"], active=view["currentPlayer"],
                               hand=me["hand"], dev=me["devCards"], trades=view["trades"],
                               army=view["largestArmyPlayer"], road=view["longestRoadPlayer"],
                               players={p["color"]: [p["handSize"] if p is not me else sum(me["hand"].values()),
                                                     p["devCardCount"] if p is not me else sum(me["devCards"].values()),
                                                     p["longestRoadLength"],
                                                     p["playedDevCards"].get("knight", 0)]
                                        for p in view["players"]},
                               move=move, target=self.target, ms=round(elapsed * 1000, 3)))
            return move

    with patch.object(local, "Seat", TraceSeat), patch.object(local, "activity", capture):
        result = play((arm, task["seed"], task["seat"], task["field"], True))
    check(len(frames) == sum(result["hero_moves"].values()), "missing action")
    check(events[-1]["type"] == "gameWon" and events[-1]["player"] == result["winner"], "winner")
    return dict(result=result, events=events, frames=frames, offer=offer_state)


def filename(task, arm):
    return OUT / f"{task['seed']}-{arm}.json.gz"


def validate(doc, task, arm):
    """Check both arms against the schedule, never derive a seat from the other arm."""
    check(doc.get("manifest") == (None if OUT == ROOT / "valueaudit" else OUT.name),
          task, arm, "different source or schedule")
    row = doc["result"]
    seat = task["seat"]
    check(type(seat) is int and 0 <= seat < len(COLORS), task, "seat")
    if task["group"] == "new":
        i = task["seed"] - 98530000
        check(0 <= i < 96 and seat == i % 4 and task["field"] == ("transfer", "ladder")[i // 4 % 2],
              task, "fresh schedule")
    expected = dict(seed=task["seed"], field=task["field"], seat=seat, candidate=arm,
                    hero=COLORS[seat], matched=True, mode="expert")
    for key, value in expected.items():
        check(type(row.get(key)) is type(value) and row[key] == value, task, arm, key)
    check(row["winner"] in COLORS and doc["events"][-1]["type"] == "gameWon"
          and doc["events"][-1]["player"] == row["winner"], task, arm, "winner")
    check(len(doc["frames"]) == sum(row["hero_moves"].values()), task, arm, "frames")
    return doc


def digest(files):
    h = sha256()
    for name, path in sorted(files.items()):
        h.update(name.encode() + b"\0" + sha256(path.read_bytes()).digest())
    return h.hexdigest()


def inputs():
    return {arm: ROOT / "r26" / f"{arm}.jsonl" for arm in ARMS}


def archive_digest(plan):
    files = [filename(task, arm) for task in plan for arm in ARMS]
    files.extend(OUT / f"refused-{seed}.json.gz" for seed in REFUSALS)
    files.append(OUT / "selection.json")
    return digest({**inputs(), **{p.name: p for p in files}})


def run_manifest(plan):
    """Pin relevant local source, loaded engines, schedule and baseline inputs."""
    import catanatron
    import numpy
    import openhex
    from services import hidden_info

    base = Path(__file__).resolve().parent
    modules = ("v2valueaudit", "v2disagreement", "v2field", "eval_trade_styles", "goal_arena",
               "goal_auction", "goal_opposition", "goal_inference", "goal_fastsearch",
               "goal_v2core", "goal_v2land", "goal_v2sites", "goal_v2win", "goal_v2bargain",
               "goal_v2margin", "goal_v2threat", "goal_v2dev")
    files = {m: base / f"{m}.py" for m in modules}
    files.update({p: base.parent / p for p in ("experiments/midgame_world.py", "browser/engine.py",
                                               "evaluations/goal_engine.sh", "patches/longest-road.patch")})
    files.update({f"models/{p.name}": p for p in (base.parent / "bots/models").glob("*.json")})
    files["hidden_info"] = Path(hidden_info.__file__)
    roots = {"bridge": base / "hexbridge", "bots": base.parent / "bots",
             "openhex": Path(openhex.__file__).parent, "catanatron": Path(catanatron.__file__).parent}
    for tag, directory in roots.items():
        files.update({f"{tag}/{p.relative_to(directory)}": p for p in directory.rglob("*.py")})
    check(tuple(c.value for c in openhex.PlayerColor) == COLORS, "unexpected seat order")
    return dict(sources={name: sha256(p.read_bytes()).hexdigest() for name, p in sorted(files.items())},
                baseline=digest(inputs()), schedule=plan, python=sys.version,
                numpy=numpy.__version__, hashseed=os.environ.get("PYTHONHASHSEED"))


def prepare(plan, archive):
    if archive:
        check(json.loads((OUT / "selection.json").read_text()) == plan, "archive selection")
        check(archive_digest(plan) == ARCHIVE_DIGEST, "existing archive differs from recorded bytes")
        return OUT
    manifest = run_manifest(plan)
    tag = sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    directory = OUT / "runs" / tag
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "manifest.json"
    if path.exists():
        check(json.loads(path.read_text()) == manifest, "different audit manifest")
    else:
        check(not any(directory.iterdir()), "unversioned audit files")
        with path.open("x") as stream:
            json.dump(manifest, stream, indent=2)
    return directory


def load(task, arm):
    with gzip.open(filename(task, arm), "rt") as stream:
        doc = json.load(stream)
    return validate(doc, task, arm)


def save(path, doc, plan):
    """Refuse to append to the retrospective archive or a moving source tree."""
    check(OUT != ROOT / "valueaudit" and not path.exists(), path, "already sealed")
    check(json.loads((OUT / "manifest.json").read_text()) == run_manifest(plan),
          "sources changed during replay")
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", compresslevel=2) as stream:
        json.dump(doc, stream, separators=(",", ":"))
    tmp.replace(path)


def queue(plan, pairs, n, until):
    lookup = {(r["seed"], r["candidate"]): r for pair in pairs for r in pair}
    for i, task in enumerate(plan[:n]):
        if until and time() >= until:
            break
        for arm in ARMS[::1 if i % 2 == 0 else -1]:
            path = filename(task, arm)
            if path.exists():
                load(task, arm)
                continue
            started = perf_counter()
            doc = validate(dict(replay(task, arm), manifest=OUT.name), task, arm)
            ref = lookup.get((task["seed"], arm))
            mismatch = [] if ref is None else [k for k in CHECKS if doc["result"][k] != ref[k]]
            save(path, doc, plan)
            print(i + 1, task["seed"], task["field"], arm, round(perf_counter() - started, 2),
                  len(doc["frames"]), mismatch, flush=True)


RESOURCES = ("wood", "brick", "sheep", "wheat", "ore")


class Bounds:
    """Conservative per-seat inventory intervals from a filtered event prefix."""

    def __init__(self):
        self.n = Counter()
        self.lo = defaultdict(Counter)
        self.hi = defaultdict(Counter)
        self.asks = {}

    def tighten(self, c):
        low, high, n = self.lo[c], self.hi[c], self.n[c]
        slack = n - sum(low.values())
        excess = sum(high.values()) - n
        check(min(slack, excess, n) >= 0, c, low, high, n)
        for r in RESOURCES:
            low[r], high[r] = max(low[r], high[r] - excess), min(high[r], low[r] + slack)
            check(0 <= low[r] <= high[r], c, r, low, high, n)

    def credit(self, c, cards):
        self.n[c] += sum(cards.values())
        self.lo[c].update(cards)
        self.hi[c].update(cards)

    def require(self, c, cards):
        for r, n in cards.items():
            self.lo[c][r] = max(self.lo[c][r], n)
        self.tighten(c)

    def debit(self, c, cards):
        self.require(c, cards)
        self.n[c] -= sum(cards.values())
        self.lo[c].subtract(cards)
        self.hi[c].subtract(cards)

    def apply(self, e):
        from .hexbridge.replay import BUILD_COSTS
        k, c = e["type"], e.get("player")
        if k in BUILD_COSTS:
            self.debit(c, Counter(BUILD_COSTS[k]))
        elif k == "setupResourcesGranted":
            self.credit(c, e["resources"])
        elif k == "resourcesProduced":
            for owner, received in e["production"].items():
                self.credit(owner, received)
        elif k == "resourcesDiscarded":
            self.debit(c, e["resources"])
        elif k == "yearOfPlentyPlayed":
            self.credit(c, Counter(e["resources"]))
        elif k == "tradeProposed":
            self.require(c, e["offering"])
            self.asks[e["tradeId"]] = e["requesting"]
        elif k == "tradeAccepted":
            self.require(c, self.asks[e["tradeId"]])
        elif k in ("bankTradeExecuted", "tradeExecuted"):
            self.debit(c, e["offering"])
            self.credit(c, e["requesting"])
            if k == "tradeExecuted":
                self.debit(e["partner"], e["requesting"])
                self.credit(e["partner"], e["offering"])
        elif k == "monopolyPlayed":
            resource = e["resource"]
            for partner in list(self.n):
                if partner == c:
                    continue
                amount = e.get("collected", {}).get(partner, 0)
                self.debit(partner, {resource: amount})
                self.hi[partner][resource] = 0
                self.tighten(partner)
                self.credit(c, {resource: amount})
        elif k == "resourceStolen":
            victim = e["target"]
            if e.get("resource"):
                card = {e["resource"]: 1}
                self.debit(victim, card)
                self.credit(c, card)
            else:
                # A private steal moves exactly one card, of unknown type.
                for r in RESOURCES:
                    self.hi[c][r] += self.hi[victim][r] > 0
                    self.lo[victim][r] = max(0, self.lo[victim][r] - 1)
                self.n[c] += 1
                self.n[victim] -= 1
                self.tighten(c)
                self.tighten(victim)


def next_spend(events, i, active, upper):
    """First direct expense before another exchange or resource-changing action."""
    from .hexbridge.replay import BUILD_COSTS
    for j in range(i + 1, len(events)):
        e = events[j]
        k = e["type"]
        if k in ("turnEnded", "tradeExecuted", "monopolyPlayed", "yearOfPlentyPlayed",
                 "resourceStolen", "gameWon", "resourcesProduced", "resourcesDiscarded"):
            break
        if k in BUILD_COSTS or k == "bankTradeExecuted":
            check(e["player"] == active, "offturn expense", i, e)
            cost = e["offering"] if k == "bankTradeExecuted" else Counter(BUILD_COSTS[k])
            return k, any(n > upper[r] for r, n in cost.items())
    return None, False


def trace_flow(doc, end=None):
    """Summarize economics and immediate opportunities, never fed back into play."""
    row, events = doc["result"], doc["events"][:end]
    hero = row["hero"]
    frames = {f["at"]: f for f in doc["frames"]}
    stats = ledger(events, hero)
    balance, visible, awards = Bounds(), Counter(), {}
    active = None
    opened_with = None
    for i, e in enumerate(events):
        if i in frames:
            frame = frames[i]
            for c, p in frame["players"].items():
                check(p[0] == balance.n[c], row["seed"], i, c, p[0], balance.n[c])
            for r in RESOURCES:
                check(balance.lo[hero][r] == balance.hi[hero][r] == frame["hand"].get(r, 0),
                      row["seed"], i, hero, r)
        k, actor = e["type"], e.get("player")
        if k == "diceRolled":
            active = actor
            stats["sevens"] += e["die1"] + e["die2"] == 7
        elif k == "turnEnded":
            if actor == hero:
                stats["turn_ends"] += 1
                stats["end_stock"] += balance.n[hero]
                stats["above_seven"] += balance.n[hero] > 7
            active = None
        elif k in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
            visible[actor] += 1
        elif k in ("largestArmyAwarded", "longestRoadAwarded"):
            awards[k] = actor
        elif k == "resourceStolen":
            stats["stolen_from"] += e["target"] == hero
            stats["stolen_by"] += actor == hero
            check(("resource" in e) == (hero in (actor, e["target"])), "theft exposure")
        elif k == "monopolyPlayed":
            stats["monopoly_lost"] += e.get("collected", {}).get(hero, 0)
        elif k == "tradeExecuted" and hero in (actor, e["partner"]):
            check(active in (actor, e["partner"]), "unexpected trader")
            partner = e["partner"] if actor == hero else actor
            side = "hero" if active == hero else "partner"
            pay, take = e["offering"], e["requesting"]
            if actor != hero:
                pay, take = take, pay
            stats["received"] += sum(take.values())
            stats["paid"] += sum(pay.values())
            stats[side + "_active"] += 1
            stats["partner_up"] += sum(pay.values()) > sum(take.values())
            stats[side + "_net"] += sum(take.values()) - sum(pay.values())
            for r, n in pay.items():
                stats["gave_" + r] += n
            for r, n in take.items():
                stats["took_" + r] += n
            strong = visible[partner] + 2 * list(awards.values()).count(partner) >= 7
            stats["late_partner"] += strong
            exact = balance.hi[active] == balance.lo[active]
            stats[side + "_exact"] += exact
            expense, necessary = next_spend(events, i, active, balance.hi[active])
            if expense:
                stats[side + "_spend"] += 1
                stats[side + "_spend_" + expense] += 1
                if necessary:
                    stats[side + "_short"] += 1
                    stats[side + "_short_" + expense] += 1
                    stats[side + "_short_late"] += strong
                    stats[side + "_short_net_positive"] += sum(take.values()) > sum(pay.values())
        if k == "devCardBought":
            check(("card" in e) == (actor == hero), "draw exposure")
        if actor == hero:
            if k in ("devCardBought", "cityBuilt", "settlementBuilt") and not opened_with:
                opened_with = k
            if k == "roadBuilt":
                stats["paid_road"] += 1
            if k == "setupResourcesGranted":
                stats["setup"] += sum(e["resources"].values())
            if k == "yearOfPlentyPlayed":
                stats["plenty"] += len(e["resources"])
            if k == "bankTradeExecuted":
                stats["bank_received"] += sum(e["requesting"].values())
            if k == "resourcesDiscarded":
                stats["discard_events"] += 1
        balance.apply(e)
    stats["first_" + (opened_with or "none")] = 1
    stats["any_city"] = int(stats["cityBuilt"] > 0)
    stats["any_dev"] = int(stats["draws"] > 0)
    stats["any_settlement"] = int(stats["settlementBuilt"] > 0)
    stats["spent"] = 5 * stats["cityBuilt"] + 4 * stats["settlementBuilt"] + 2 * stats["paid_road"] + 3 * stats["draws"]
    stats["held"] = balance.n[hero]
    check(stats["received"] - stats["paid"] == stats["net"] == stats["hero_net"] + stats["partner_net"], "net")
    income = sum(stats[k] for k in ("setup", "production", "plenty", "net", "steals", "monopoly"))
    check(income - stats["lost"] - stats["spent"] - stats["bank_cost"] == stats["held"],
          "resource conservation", row["seed"], stats)
    return stats


def row_metrics(row):
    moves = row["hero_moves"]
    market = row["market"][row["hero"]]
    m = {k: market.get(k, 0) for k in ("offers", "counters", "own_turn", "other_turn",
                                      "net_cards", "bank_got", "acceptances")}
    m.update({k: moves.get(k, 0) for k in ("buildCity", "buildRoad", "buildSettlement", "buyDevCard",
                                           "rollDice", "playKnight", "playMonopoly", "discardResources")})
    m["paid"] = 5*m["buildCity"] + 2*m["buildRoad"] + 4*m["buildSettlement"] + 3*m["buyDevCard"]
    m["deals"] = m["own_turn"] + m["other_turn"]
    m.update(wins=won(row), turns=row["turns"], hero_p95_ms=row["hero_p95_ms"],
             hero_max_ms=row["hero_max_ms"], forks=row["search"].get("forks", 0),
             worlds=row["search"].get("pairs", 0))
    return m


def describe(pairs):
    from math import comb
    from statistics import stdev

    labels = Counter(outcome(*p) for p in pairs)
    n = labels["gain"] + labels["loss"]
    tail = sum(comb(n, j) for j in range(min(labels["gain"], labels["loss"]) + 1))
    changes = Counter()
    for a, b in pairs:
        changes["winner"] += a["winner"] != b["winner"]
        changes["hero_histogram"] += a["hero_moves"] != b["hero_moves"]
        changes["whole_histogram"] += a["counts"] != b["counts"]
        changes["market"] += a["market"] != b["market"]
        for k in ("hero_moves", "counts"):
            changes[k + "_physical"] += any(a[k].get(m, 0) != b[k].get(m, 0)
                                              for m in set(a[k]) | set(b[k]) if "Trade" not in m)
    data = [(row_metrics(a), row_metrics(b)) for a, b in pairs]
    stats = {}
    for key in data[0][0]:
        diff = [b[key] - a[key] for a, b in data]
        d = sum(diff) / len(data)
        radius = 1.96 * stdev(diff) / len(data)**.5 if len(data) > 1 else None
        stats[key] = dict(a=sum(a[key] for a, _ in data), b=sum(b[key] for _, b in data),
                          delta=d, radius=radius)
    return dict(n=len(pairs), outcomes=labels, changes=changes, paired_p=min(1, 2*tail/(2**n)), stats=stats)


def population(pairs):
    groups = defaultdict(list)
    for i, (a, b) in enumerate(pairs):
        for k in ("all", a["field"], outcome(a, b), "seat" + str(a["seat"]),
                  a["field"] + str(a["seat"]), "block" + str(i // 256)):
            groups[k].append((a, b))
    return {k: describe(p) for k, p in groups.items()}


def action_name(move):
    return "counter" if move.get("counterTo") is not None else move["type"]


def decision(frame):
    return frame["move"], frame["target"]


def compare_actions(a, b):
    x, y = map(lambda f: action_name(f["move"]), (a, b))
    return x + " -> " + y if x != y else x + " terms/target"


def confirmation_margin(frame, move, hero):
    """Immediate card count only. A negative price can still enable a win."""
    if move["type"] != "confirmTrade":
        return None
    trade = next(t for t in frame["trades"] if t["tradeId"] == move["tradeId"])
    diff = sum(trade["requesting"].values()) - sum(trade["offering"].values())
    return diff if trade["proposer"] == hero else -diff


def shadow_stats(doc):
    counts = Counter()
    for f in doc["frames"]:
        k = f["context"]
        counts["all_" + k] += 1
        if not f["shadow"]:
            continue
        counts["n_" + k] += 1
        if decision(f) != decision(f["shadow"]):
            counts["changed_" + k] += 1
            pair = (f, f["shadow"]) if doc["result"]["candidate"] == "auction" else (f["shadow"], f)
            counts["choice_" + compare_actions(*pair)] += 1
            if k == "closing":
                for candidate, action in zip(ARMS, pair):
                    net = confirmation_margin(f, action["move"], doc["result"]["hero"])
                    if net is not None:
                        counts[candidate + "_confirmed"] += 1
                        counts[candidate + "_net"] += net
                        counts[candidate + "_net_" + str((net > 0) - (net < 0))] += 1
    return counts


def first_change(a, b):
    """Find the first different action at an identical filtered position."""
    for i, (x, y) in enumerate(zip(a["frames"], b["frames"])):
        if decision(x) == decision(y):
            continue
        common = x["at"]
        omit = ("move", "target", "ms", "shadow")
        check(all(x[k] == y[k] for k in x if k not in omit)
              and a["events"][:common] == b["events"][:common], "different prior state", a["result"]["seed"])
        hero = a["result"]["hero"]
        before = a["events"][:common]
        own = ledger(before, hero)
        # Rival cards are redacted in the trace. Compute public points separately.
        public = Counter()
        awards = {}
        for e in before:
            k = e["type"]
            if k in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
                public[e["player"]] += 1
            if k in ("longestRoadAwarded", "largestArmyAwarded"):
                awards[k] = e.get("player")
        for c in awards.values():
            public[c] += 2
        return dict(index=i, at=common, turn=x["turn"], context=x["context"],
                    label=compare_actions(x, y), active=x["active"], hand=x["hand"], dev=x["dev"],
                    players=x["players"], hero_vp=own["points"], visible=public[hero],
                    rival_vp=max(public[c] for c in x["players"] if c != hero),
                    moves=[x["move"], y["move"]], trades=x["trades"])
    check(len(a["frames"]) == len(b["frames"]) and a["events"] == b["events"], "unexplained difference")
    return None


def first_effect(a, b, hero):
    """Ignore negotiation chatter and canonicalize transfer direction."""
    left, right = list(material(a["events"])), list(material(b["events"]))
    for i, ((kind, payload), (kind2, payload2)) in enumerate(zip(left, right)):
        if (kind, payload) != (kind2, payload2):
            return dict(index=i, kinds=[kind, kind2], details=[payload, payload2],
                        hero_deal=(kind == "tradeExecuted" and hero in payload)
                        or (kind2 == "tradeExecuted" and hero in payload2))
    check(len(left) == len(right), "unexplained suffix")
    return None


def opening_pair(seed, docs, hero):
    """Use only the public layout and both observed placement prefixes."""
    from openhex import generate_standard_board, to_json
    from openhex.json_codec import convert_state_field_names
    from .hexbridge.position import Geometry, xyz
    from .goal_v2land import return_adjustment

    board = convert_state_field_names({"board": to_json(generate_standard_board(seed))})["board"]
    geometry = Geometry(board)
    result = []
    for doc in docs:
        first, second = [geometry.nodes[xyz(e["vertex"])] for e in doc["events"]
                         if e["type"] == "setupSettlementPlaced" and e["player"] == hero]
        a, b = [[t for t in geometry.map.adjacent_tiles[n] if t.resource] for n in (first, second)]
        pips = sum(6 - abs(7 - t.number) for t in a + b)
        result.append(dict(first=first, second=second, starting=len(b), pips=pips,
                           diversity=len({t.resource for t in a + b}),
                           shared=sum(t in a for t in b), adjustment=return_adjustment(a, b)))
    return result


def common_length(a, b):
    return min(32, *(sum(e["type"] == "turnEnded" for e in doc["events"]) for doc in (a, b)))


def inspect_pair(task, expected=None):
    docs = [load(task, arm) for arm in ARMS]
    a, b = docs
    hero = a["result"]["hero"]
    horizon = common_length(a, b)
    metrics = []
    for j, doc in enumerate(docs):
        row, events = doc["result"], doc["events"]
        if expected is not None:
            diff = [k for k in CHECKS if row[k] != expected[j][k]]
            check(not diff, task, diff)
        final = trace_flow(doc)
        end = next(i + 1 for i, e in enumerate(events)
                   if e["type"] == "turnEnded" and e["turnNumber"] == horizon)
        early = trace_flow(doc, end)
        check(final["net"] == row["market"][hero].get("net_cards", 0), row["seed"], "net cards")
        check(final["spent"] == row_metrics(row)["paid"], row["seed"], "cost")
        if won(row):
            check(final["points"] == events[-1]["victoryPoints"] >= 10, row["seed"], "win")
        times = sorted(f["ms"] for f in doc["frames"])
        metrics.append(dict(final=final, early=early, shadow=shadow_stats(doc),
                            p95=times[int(.95*(len(times)-1))], maximum=times[-1]))
    dice = [[(e["die1"], e["die2"]) for e in d["events"] if e["type"] == "diceRolled"] for d in docs]
    draws = [[e.get("card") for e in d["events"] if e["type"] == "devCardBought"] for d in docs]
    check(all(x == y for x, y in zip(*dice)), task, "dice")
    check(all(x == y for x, y in zip(*draws) if x and y), task, "draws")
    result = outcome(a["result"], b["result"])
    check(task["group"] in (result, "new"), task, "outcome")
    first = first_change(a, b)
    effect = first_effect(a, b, hero)
    if first:
        first["executed"] = []
        first["quoted_margin"] = [confirmation_margin(first, move, hero) for move in first["moves"]]
        for doc, move in zip(docs, first["moves"]):
            event = doc["events"][first["at"]]
            if move["type"] == "proposeTrade":
                check(event["type"] == "tradeProposed", task, "quote")
                first["executed"].append(any(e["type"] == "tradeExecuted" and
                                             e["tradeId"] == event["tradeId"]
                                             for e in doc["events"][first["at"]:]))
            else:
                first["executed"].append(None)
    opening = opening_pair(task["seed"], docs, hero) if first and first["context"] == "setup" else None
    return dict(**task, outcome=result, hero=hero, metrics=metrics, first=first, effect=effect, opening=opening,
                actions=sum(doc["result"]["actions"] for doc in docs), horizon=horizon,
                common_rolls=min(map(len, dice)), common_draws=sum(bool(x and y) for x, y in zip(*draws)),
                winners=[doc["result"]["winner"] for doc in docs])


def summarize(dataset):
    totals, labels, impact = Counter(), Counter(), Counter()
    ledgers = [{k: Counter() for k in ("early", "final", "shadow")} for _ in ARMS]
    for row in dataset:
        for k in ("actions", "common_rolls", "common_draws"):
            totals[k] += row[k]
        first, effect = row["first"], row["effect"]
        if first:
            totals["first"] += 1
            totals["first_" + first["context"]] += 1
            labels[first["label"]] += 1
            totals["first_turn"] += first["turn"]
            totals["first_hand"] += sum(first["hand"].values())
            totals["first_hero_points"] += first["hero_vp"]
            totals["first_rival_points"] += first["rival_vp"]
        if effect:
            totals["material"] += 1
            totals["hero_deal"] += effect["hero_deal"]
            totals["any_deal"] += "tradeExecuted" in effect["kinds"]
            impact[" -> ".join(effect["kinds"])] += 1
        for arm, observed in zip(ledgers, row["metrics"]):
            for k in arm:
                arm[k].update(observed[k])
    return dict(n=len(dataset), counts=totals, first_choices=labels, effects=impact, metrics=ledgers,
                outcomes=Counter(r["outcome"] for r in dataset))


def stratified(rows, pairs):
    """Expand the outcome-balanced sample back to the R26 mix, by board."""
    from statistics import variance

    counts = Counter((a["field"], a["seat"], outcome(a, b)) for a, b in pairs)
    cells = defaultdict(list)
    for r in rows:
        cells[r["field"], r["seat"], r["outcome"]].append(r)
    check(cells.keys() == counts.keys() and all(len(v) == 2 for v in cells.values()), "partial sample")
    totals = {}
    for stage in ("early", "final", "shadow"):
        metrics = sorted({k for row in rows for arm in row["metrics"] for k in arm[stage]})
        report = {}
        for k in metrics:
            a = b = var = 0.
            for cell, population_n in counts.items():
                weight = population_n / len(pairs)
                values = [[arm[stage].get(k, 0) for arm in r["metrics"]] for r in cells[cell]]
                n = len(values)
                a += weight * sum(x for x, _ in values) / n
                b += weight * sum(y for _, y in values) / n
                # Finite-population correction for sampling without replacement.
                var += weight**2 * (1 - n / population_n) * variance(y-x for x, y in values) / n
            report[k] = dict(a=a, b=b, delta=b-a, se=var**.5)
        totals[stage] = report
    return totals


def report(plan, pairs):
    sources = {a["seed"]: (a, b) for a, b in pairs}
    population_stats = population(pairs)
    (OUT / "population.json").write_text(json.dumps(population_stats, indent=1))
    rows = []
    for task in plan:
        if all(filename(task, arm).exists() for arm in ARMS):
            rows.append(inspect_pair(task, sources.get(task["seed"])))
    check(rows, "no completed replay pairs for this source manifest")
    core = [r for r in rows if r["group"] != "new"]
    if len(core) == 64:
        (OUT / "stratified.json").write_text(json.dumps(stratified(core, pairs), indent=1))
    # Keep time-truncated blocks visible but separate from seat-balanced estimates.
    fresh = [r for r in rows if r["group"] == "new"]
    check([r["seed"] for r in fresh] == list(range(98530000, 98530000 + len(fresh))),
          "noncontiguous fresh trials")
    complete = len(fresh) // 8 * 8
    if complete:
        new_pairs = [tuple(load(row, arm)["result"] for arm in ARMS) for row in fresh[:complete]]
        (OUT / "fresh.json").write_text(json.dumps(population(new_pairs), indent=1))
    groups = defaultdict(list)
    if complete:
        groups["new_balanced"] = fresh[:complete]
    for r in rows:
        sample = "new" if r["group"] == "new" else "r26"
        for k in (sample, sample + "_" + r["outcome"], sample + "_" + r["field"]):
            groups[k].append(r)
    (OUT / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (OUT / "summary.json").write_text(json.dumps({k: summarize(v) for k, v in groups.items()}, indent=1))
    for k, v in groups.items():
        print(k, len(v), summarize(v)["counts"])


def diagnose(branch, index):
    """Reprice the exact refusal root using only the original seat observation."""
    from catanatron import state_functions as sf
    from catanatron.models.enums import ActionType as T
    from bots.v23 import exchange
    from .goal_opposition import valuation
    from .goal_v2sites import Candidate as Sites
    from .goal_v2margin import price
    from .goal_v2threat import added_risk, posterior, repeated_request
    from .hexbridge.agent import Seat

    result = {}

    class Probe(Sites):
        def decide(self, game, actions):
            move = super().decide(game, actions)
            check(move.action_type == T.ACCEPT_TRADE, "unexpected trade root")
            s = game.state
            active = s.colors[s.current_turn_index]
            take, pay = move.value[:5], move.value[5:10]
            hand = tuple(sf.get_player_freqdeck(s, self.color))
            mine, theirs = valuation(s, self.color), valuation(s, active)
            gain = mine(exchange(hand, pay, take)) - mine(hand)
            memory = self._hand_memory
            worlds = posterior(game, self.color, memory).get(active, ())
            benefits = [theirs(exchange(tuple(w), take, pay)) - theirs(tuple(w)) for w in worlds
                        if all(r >= n for r, n in zip(w, take))]
            public = sf.get_visible_victory_points(s, active)
            threshold = .08 * (.5 if s.board.road_color == self.color else 1.)
            if repeated_request(s, move):
                threshold *= .75
            result.update(visible=public, own_points=sf.get_actual_victory_points(s, self.color),
                          gain=gain, worlds=len(benefits), risk=added_risk(game, move, memory),
                          veto=threshold)
            if benefits:
                benefit = sum(benefits) / len(benefits)
                result.update(benefit=benefit,
                              utility=price(gain, sum(take)-sum(pay), public, benefit, False))
            return move

    seat = Seat(branch["offer"]["board"], "expert")
    seat.policy = Probe
    seat.decide(branch["offer"]["view"], branch["result"]["hero"], branch["events"][:index])
    return result


# All Sites off-turn deals in the preselected R26 traces where the active
# partner held 7+ public points and lacked the next immediate expense.
REFUSALS = {2911868: (1099, 222), 2910580: (1143, 227), 2910226: (1291, 255)}


def refusals(plan):
    """Force just one refusal. Every later move uses the unmodified policy."""
    for seed, (index, tid) in REFUSALS.items():
        task = next(t for t in plan[:64] if t["seed"] == seed)
        original = load(task, "v2sites")
        path = OUT / f"refused-{seed}.json.gz"
        if path.exists():
            with gzip.open(path, "rt") as stream:
                branch = json.load(stream)
        else:
            branch = dict(replay(task, "v2sites", (index, tid)), manifest=OUT.name)
        validate(branch, task, "v2sites")
        a, b = original["events"], branch["events"]
        check(a[:index] == b[:index] and a[index]["type"] == "tradeAccepted" and
              b[index]["type"] == "tradeRejected" and b[index]["tradeId"] == tid, seed, "prefix diverged")
        dice = [[(e["die1"], e["die2"]) for e in log if e["type"] == "diceRolled"] for log in (a, b)]
        check(all(x == y for x, y in zip(*dice)), seed, "different dice")
        flow = trace_flow(branch)
        if not path.exists():
            save(path, branch, plan)
        follow = []
        for e in b[index:]:
            if e["type"] == "turnEnded":
                break
            if e["type"] in ("tradeExecuted", "roadBuilt", "bankTradeExecuted", "devCardBought",
                              "cityBuilt", "settlementBuilt", "gameWon"):
                follow.append(e)
        print(seed, tid, branch["result"]["winner"], branch["result"]["turns"],
              flow["points"], follow, diagnose(branch, index), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=64, choices=range(1, 161), metavar="1..160")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--archive", action="store_true", help="Verify and analyze the completed original archive")
    parser.add_argument("--refuse", action="store_true", help="Three diagnostic R26 refusal branches")
    parser.add_argument("--until", type=float, default=0, help="Stop starting pairs at this Unix time")
    args = parser.parse_args()
    pairs = source()
    plan = selection(pairs)
    if args.archive and not (args.report or args.refuse):
        parser.error("--archive requires --report or --refuse")
    with patch.object(sys.modules[__name__], "OUT", prepare(plan, args.archive)):
        print("audit directory", OUT, flush=True)
        if args.refuse:
            refusals(plan)
        elif args.report:
            report(plan, pairs)
        else:
            queue(plan, pairs, args.pairs, args.until)


if __name__ == "__main__":
    main()
