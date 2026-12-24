"""One-process OpenHex deadline stress test. No network or wall-clock sleeps."""
import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
from statistics import median
import sys
from unittest.mock import patch


@dataclass(frozen=True)
class Profile:
    request: int
    replies: int
    think: int = 150
    deadline: int = 60000
    reserve: int = 15000


PROFILES = {
    "instant": Profile(0, 0, 0),
    "slow": Profile(650, 1400),
    "tail": Profile(1600, 2100),
    "tail_guard": Profile(1600, 2100, reserve=34000),
}
TRADE_ACTIONS = frozenset(("proposeTrade", "acceptTrade", "rejectTrade",
                           "withdrawTradeAnswer", "confirmTrade", "cancelTrade"))


def bid_reserve(profile):
    """Allow a final proposal, a full poll, a confirmation and a regular action."""
    tick = 700 + profile.request
    polls = (4000 + tick - 1) // tick
    # From the bid decision, one POST, four calls with an outstanding offer
    # and three calls for a final action. Retain five seconds of headroom.
    return max(profile.reserve, polls * tick + 8 * profile.request + 3 * profile.think + 5000)


@dataclass
class Clock:
    profile: Profile
    handoff: bool = False
    left: int = field(init=False)
    fresh: bool = False
    totals: Counter = field(default_factory=Counter)
    margins: list = field(default_factory=list)
    traffic: int = 0

    def __post_init__(self):
        self.left = self.profile.deadline

    def prepare(self, trades):
        """Debit state, any polling, events and the trade-specific state recheck."""
        profile = self.profile
        self.left -= profile.request
        original = next((t for t in trades if t["counterTo"] is None), None)
        incomplete = original and len(original["accepting"] + original["rejected"]) < 3
        if self.fresh and (profile.request or profile.replies):
            # At the first state read, the slowest reply is still pending.
            # A standing counter alone does not complete the 3 direct replies.
            delay = 4000 if incomplete else min(4000, profile.replies)
            waited = 0
            while waited < delay and self.left > 12000:
                tick = 700 + profile.request
                waited += tick
                self.left -= tick
            self.totals["wait_ms"] += waited
            self.totals["waits"] += int(bool(waited))
        self.fresh = False
        self.left -= profile.request * (1 + bool(trades))
        permit = self.left >= (bid_reserve(profile) if self.handoff else profile.reserve)
        if not permit and not trades:
            self.totals["limited"] += 1
        return permit

    def submit(self, move):
        """Apply the post-computation check and close only on a nontrade action."""
        self.left -= self.profile.think
        if move["type"] == "proposeTrade" and self.left < 12000:
            move = {"type": "endTurn"}
            self.totals["forced_pass"] += 1
        self.left -= self.profile.request
        self.fresh = move["type"] == "proposeTrade"
        if move["type"] in TRADE_ACTIONS:
            self.traffic += 1
            self.totals["trade_posts"] += 1
            if self.fresh:
                self.totals["offers"] += 1
        else:
            if self.traffic:
                self.margins.append(self.left)
                self.totals["bursts"] += 1
                self.totals["expired"] += int(self.left <= 0)
                self.totals["thin"] += int(self.left < 5000)
                self.totals["longest_chain"] = max(self.traffic, self.totals["longest_chain"])
            self.traffic = 0
            self.left = self.profile.deadline
        return move

    def decide(self, decide, state, hero, events):
        if state["currentPlayer"] != hero:
            return decide(state, hero, events)
        allowed = self.prepare(state["trades"])
        move = decide(state, hero, events, allow_offers=allowed)
        if self.handoff and state["trades"] and not allowed:
            if move["type"] == "confirmTrade":
                self.totals["late_deals"] += 1
            elif move["type"] not in TRADE_ACTIONS:
                self.totals["clears"] += 1
            else:
                raise AssertionError(("unresolved short-clock menu", move))
        if not allowed and move["type"] == "proposeTrade":
            self.totals["breaches"] += 1
        return self.submit(move)


def trial(seed, seat, name, profile, handoff=False):
    from .hexbridge import local
    from .goal_auction import Candidate as Auction
    from .goal_v2sites import Candidate as Sites
    from .v2field import field_for
    from .v2menu import MenuSeat

    clock = Clock(PROFILES[profile], handoff=handoff)
    ordinary = local.Seat

    class Measured(MenuSeat if handoff else ordinary):
        def decide(self, state, hero, events):
            return clock.decide(super().decide, state, hero, events)

    def make_seat(board, mode):
        # The driver assigns expert mode to the observed seat, then installs
        # the requested hero policy. All rival adapters stay unchanged.
        return Measured(board) if mode == "expert" else ordinary(board, mode)

    field = "transfer" if seed % 8 >= 4 else "normal"
    rival = field_for(seed, seat) if field == "transfer" else None
    with patch.object(local, "Seat", make_seat):
        row = local.run(seed, "expert", seat, matched=True, action_limit=6000, rival_policy=rival,
                        hero_policy={"auction": Auction, "sites": Sites}[name])
    assert row["market"][row["hero"]].get("offers", 0) == clock.totals["offers"]
    return dict(seed=seed, seat=seat, policy=name, profile=profile, field=field, handoff=handoff,
                won=int(row["hero"] == row["winner"]), hero_max_ms=row["hero_max_ms"],
                deals=row["market"][row["hero"]].get("own_turn", 0),
                margins_ms=clock.margins, **clock.totals)


def summary(rows):
    """Aggregate deadline windows separately from per-game negotiation totals."""
    def key(row):
        return row["profile"], row["policy"], row.get("handoff", False)

    for group in sorted(set(map(key, rows))):
        profile, policy, handoff = group
        sample = [r for r in rows if key(r) == group]
        margins = sorted(m for row in sample for m in row["margins_ms"])
        totals = {key: sum(row.get(key, 0) for row in sample)
                  for key in ("offers", "deals", "trade_posts", "limited", "breaches",
                              "forced_pass", "bursts", "thin", "expired", "clears", "late_deals")}
        yield dict(policy=policy, profile=profile, games=len(sample), handoff=handoff,
                   games_late=sum(bool(r.get("expired")) for r in sample),
                   minimum_ms=min(margins, default=None),
                   median_ms=median(margins) if margins else None,
                   p05_ms=margins[int(.05 * (len(margins)-1))] if margins else None,
                   max_elapsed_ms=max(r["hero_max_ms"] for r in sample), **totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=8365200)
    parser.add_argument("--games", type=int, default=8)
    parser.add_argument("--profiles", nargs="+", choices=PROFILES, default=list(PROFILES))
    parser.add_argument("--report", action="store_true", help="Summarize JSON lines from stdin")
    parser.add_argument("--handoff", action="store_true", help="Use full prices and latency-aware closure")
    args = parser.parse_args()
    if args.report:
        for row in summary([json.loads(line) for line in sys.stdin if line.strip()]):
            print(json.dumps(row))
        return
    for i in range(args.games):
        for profile in args.profiles:
            for name in ("auction", "sites"):
                print(json.dumps(trial(args.seed + i, i % 4, name, profile, args.handoff)), flush=True)


if __name__ == "__main__":
    main()
