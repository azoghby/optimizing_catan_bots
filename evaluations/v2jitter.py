"""Offline Sites exercises. Learn latency only from completed requests."""
import argparse
from collections import Counter, deque
from dataclasses import dataclass, field
import json
from math import ceil
from random import Random
from unittest.mock import patch

from .v2clock import Profile, TRADE_ACTIONS, bid_reserve

TRAIN = 8375000
HOLDOUT = 8376000


@dataclass(frozen=True)
class Step:
    kind: str
    live: bool
    incomplete: bool

    @classmethod
    def from_view(cls, state, action):
        prices = state["trades"]
        original = next((p for p in prices if p["counterTo"] is None), None)
        waiting = original and len(original["accepting"] + original["rejected"]) < 3
        return cls(action["type"], bool(prices), bool(waiting))


def game(seed, seat, controller=None):
    """Default to collecting unrestricted active decision traces."""
    from .hexbridge import local
    from .goal_v2sites import Candidate as Sites
    from .v2field import field_for
    from .v2menu import MenuSeat

    ordinary = local.Seat
    trace, window = [], []

    class Measured(MenuSeat):
        def decide(self, state, hero, events):
            if state["currentPlayer"] != hero:
                return super().decide(state, hero, events)
            before = Step.from_view(state, {"type": ""})
            allowed = controller is None or controller.prepare(before)
            move = super().decide(state, hero, events, allow_offers=allowed)
            if controller is not None:
                controller.submit(move["type"], before.live)
            window.append(Step.from_view(state, move))
            if move["type"] not in TRADE_ACTIONS:
                trace.append(list(window))
                window.clear()
            return move

    def make_seat(board, mode):
        return Measured(board) if mode == "expert" else ordinary(board, mode)

    rival = field_for(seed, seat) if seed % 8 >= 4 else None
    with patch.object(local, "Seat", make_seat):
        row = local.run(seed, "expert", seat, matched=True, action_limit=6000,
                        hero_policy=Sites, rival_policy=rival)
    assert not window
    return trace, row["market"][row["hero"]]


class Network:
    """Environment only. Re-align synthetic request streams at each window."""
    def __init__(self, seed):
        self.seed = seed
        self.window = 0

    def begin(self):
        self.window += 1
        key = f"{self.seed}:{self.window}"
        self.wire = Random("wire:" + key)
        self.misc = Random("misc:" + key)
        self.base = self.wire.choice((250, 600, 900, 1400))
        self.burst = 0

    def request(self, read):
        if not self.burst and self.wire.random() < .025:
            self.burst = self.wire.randint(2, 6)
        ms = round(self.base * self.wire.uniform(.55, 1.45))
        if self.burst:
            self.burst -= 1
            ms += self.wire.randint(1250, 2700)
        if read and self.wire.random() < .005:
            return 7000, True
        return ms, False

    def response_delay(self):
        return self.misc.randint(250, 3900)

    def stale(self):
        return self.misc.random() < .08

    def think(self):
        return self.misc.randint(40, 350)


@dataclass
class Guard:
    """No network object, scenario identifier or future request costs."""
    extra: int
    recent: deque = field(default_factory=lambda: deque(maxlen=24))

    def observe(self, elapsed):
        self.recent.append(elapsed)

    def reserve(self):
        observed = sorted(self.recent)
        high = observed[ceil(.90 * len(observed)) - 1] if observed else 0
        return bid_reserve(Profile(max(650, high), 0, think=350)) + self.extra


class Controller:
    """Only elapsed charges and completed response times enter the offer guard."""
    def __init__(self, seed, extra):
        self.network = Network(seed)
        self.guard = Guard(extra)
        self.left = 60000
        self.fresh = self.trading = False
        self.start = True
        self.count = Counter()
        self.margins = []
        self.retries = (0, 0)

    def request(self, read=True):
        for attempt in range(5):
            elapsed, timeout = self.network.request(read)
            self.left -= elapsed
            self.guard.observe(elapsed)
            self.count["requests"] += 1
            if not timeout:
                return elapsed
            self.count["timeouts"] += 1
            self.left -= 1000
        raise RuntimeError("five consecutive read timeouts")

    def prepare(self, step):
        if self.start:
            self.network.begin()
            self.start = False
            self.retries = self.count["timeouts"], self.count["refreshes"]
        self.request()
        if self.fresh:
            # The response state is used only for modelling the four-second
            # poll cap. The offer decision sees solely the eventual snapshot.
            delay = 4000 if step.incomplete else self.network.response_delay()
            began = self.left
            while began - self.left < delay and self.left > 12000:
                self.left -= 700
                self.request()
        self.fresh = False
        self.request()
        if step.live:
            self.request()
            while self.network.stale():
                self.count["refreshes"] += 1
                self.request()
                self.request()
                self.request()
        return self.left >= self.guard.reserve()

    def submit(self, kind, live):
        self.left -= self.network.think()
        elapsed = self.request(read=False)
        if kind in TRADE_ACTIONS:
            self.fresh = kind == "proposeTrade"
            self.trading = True
            self.count["offers"] += int(self.fresh)
            self.count["deals"] += int(kind == "confirmTrade")
            return
        if self.trading:
            # The server receives a POST halfway through the simulated RTT.
            self.margins.append(self.left)
            self.count["windows"] += 1
            self.count["late"] += int(self.left <= 0)
            missed = self.left + elapsed // 2 <= 0
            self.count["miss"] += int(missed)
            if missed:
                timeout = self.count["timeouts"] > self.retries[0]
                refresh = self.count["refreshes"] > self.retries[1]
                self.count["miss_timeout"] += int(timeout)
                self.count["miss_refresh"] += int(refresh)
                self.count["miss_either"] += int(timeout or refresh)
            self.count["thin"] += int(self.left < 5000)
            self.count["clear"] += int(live)
        self.trading = False
        self.start = True
        self.left = 60000 - elapsed // 2


def replay(trace, seed, extra):
    """Stop this window at its first displaced decision. Reset the next window."""
    clock = Controller(seed, extra)
    for window in trace:
        for step in window:
            allowed = clock.prepare(step)
            if not allowed and step.kind in ("proposeTrade", "cancelTrade", "rejectTrade"):
                clock.submit("regular", step.live)
                clock.count["truncated"] += 1
                break
            clock.submit(step.kind, step.live)
    return clock.count


MARGINS = (0, 3000, 6000, 9000, 12000, 15000)


def sweep(traces, extras, repetitions):
    """The seed namespace and boards differ across development and test sets."""
    rows = []
    for extra in extras:
        total = Counter()
        for board, trace in traces.items():
            for index in range(repetitions):
                counts = replay(trace, f"replay:{board}:{index}", extra)
                total.update(counts)
                total["games_with_miss"] += int(counts["miss"] > 0)
        rows.append(dict(extra=extra, runs=len(traces) * repetitions, **total))
    return rows


def select(rows):
    """Choose on development boards only. Prefer retained deals within limits."""
    acceptable = [r for r in rows if r["windows"] and 1000 * r["miss"] <= r["windows"]
                  and 400 * r["late"] <= r["windows"] and 80 * r["thin"] <= r["windows"]]
    if acceptable:
        return max(acceptable, key=lambda r: (r["deals"], -r["extra"]))["extra"]
    return min(rows, key=lambda r: (r["miss"] / r["windows"], r["late"] / r["windows"],
                                    -r["deals"], r["extra"]))["extra"]


def sensitivity(rows):
    """Smallest observed zero-miss margin for a separate risk comparison."""
    return min((r["extra"] for r in rows if r["windows"] and not r["miss"]), default=None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repetitions", type=int, default=128)
    p.add_argument("--closed", type=int, help="Extra milliseconds to compare in eight actual local games")
    args = p.parse_args()
    if args.closed is not None:
        for i in range(8):
            board = HOLDOUT + 100 + i
            for extra in sorted({0, args.closed}):
                clock = Controller(f"closed:{board}", extra)
                _, stats = game(board, i % 4, clock)
                assert clock.count["offers"] == stats.get("offers", 0)
                assert clock.count["deals"] == stats.get("own_turn", 0)
                print(json.dumps(dict(board=board, extra=extra, minimum=min(clock.margins, default=None),
                                      **clock.count)), flush=True)
        return
    calibration = {TRAIN+i: game(TRAIN+i, i % 4)[0] for i in range(4)}
    calibration_rows = sweep(calibration, MARGINS, args.repetitions)
    selected = select(calibration_rows)
    strict = sensitivity(calibration_rows)
    print(json.dumps(dict(calibration=calibration_rows, selected=selected, strict=strict)), flush=True)
    test = {HOLDOUT+i: game(HOLDOUT+i, i % 4)[0] for i in range(8)}
    print(json.dumps(dict(test=sweep(test, sorted({0, selected, strict} - {None}), args.repetitions))))


if __name__ == "__main__":
    main()
