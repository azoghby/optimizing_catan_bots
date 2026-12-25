"""OpenHex 4p client. Only the explicit register and play commands publish anything."""

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .agent import Seat, eligible
from .power import low_battery

HOME = Path.home() / ".config" / "catan-openhex"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class API:
    def __init__(self, key=None):
        self.key = key
        self.http = build_opener(NoRedirect)

    def __call__(self, path, payload=None):
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        body = None if payload is None else json.dumps(payload).encode()
        req = Request("https://openhex.io/api/" + path, body, headers)
        with self.http.open(req, timeout=7) as response:
            return json.load(response)


def register(path, name):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Reserve a private file before creating a key that cannot be retrieved again.
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
    ) as out:
        try:
            result = API()(
                "bots", {"name": name, "mode": "4p", "coordinateFormat": "coordinates"}
            )
        except Exception:
            path.unlink()
            raise
        out.write(result["api_key"])
    print(json.dumps(result["bot"]))


def remaining(game):
    deadline = game.get("action_deadline")
    if not deadline:
        return 60
    return (datetime.fromisoformat(deadline) - datetime.now(UTC)).total_seconds()


def match(api, gid, mode, *, policy=None):
    root = f"games/{gid}/"
    seat = None
    events = []
    cursor = -1
    opened = {}
    failures = 0
    moves = 0
    while True:
        try:
            doc = api(root + "state")
            game, d, hero = doc["game"], doc["state"], doc["your_color"]
            if game["status"] != "active" or hero in d.get("leftPlayers", []):
                return {
                    "id": gid,
                    "mode": mode,
                    "seat": hero,
                    "status": game["status"],
                    "moves": moves,
                    "players": game["players"],
                    "left": d.get("leftPlayers", []),
                    "winner": (game.get("winner") or {}).get("color"),
                    "turns": d["turnNumber"],
                }
            if seat is None:
                board = (
                    d["board"]
                    if "tiles" in d["board"]
                    else api(root + "board")["board"]
                )
                seat = Seat(board, mode)
                if policy is not None:
                    seat.policy = policy
            if not eligible(d, hero):
                time.sleep(1)
                continue
            # Allow concurrent replies, but reserve time for the next compulsory move.
            trade = next((t for t in d["trades"] if t["counterTo"] is None), None)
            if d["currentPlayer"] == hero and trade is not None:
                start = opened.setdefault(trade["tradeId"], time.monotonic())
                if (
                    len(trade["accepting"] + trade["rejected"]) < 3
                    and time.monotonic() - start < 4
                    and remaining(game) > 12
                ):
                    time.sleep(0.7)
                    continue
            delta = api(root + f"events?after={cursor}")["events"]
            for entry in delta:
                if entry["seq"] != cursor + 1:
                    raise RuntimeError("Non-contiguous OpenHex event history")
                events.append(entry["event"])
                cursor = entry["seq"]
            # A rival may have completed a trade during the events request.
            if (hero != d["currentPlayer"] or d["trades"]) and api(root + "state")[
                "state"
            ] != d:
                continue
            begin = time.monotonic()
            allow_offers = hero != d["currentPlayer"] or remaining(game) >= 15
            action = seat.decide(d, hero, events, allow_offers=allow_offers)
            if (
                action["type"] == "proposeTrade"
                and hero == d["currentPlayer"]
                and remaining(game) < 12
            ):
                action = {"type": "endTurn"}
            result = api(
                root + "actions",
                {
                    "action": action,
                    "duration_ms": round(1000 * (time.monotonic() - begin)),
                },
            )
            if not result["success"]:
                failures += 1
                print(
                    "Move refused", action["type"], result.get("error"), file=sys.stderr
                )
            else:
                moves += 1
                failures = 0
        except HTTPError as exc:
            if exc.code not in (408, 409, 429, 500, 502, 503, 504):
                raise
            failures += 1
        except (URLError, TimeoutError, ConnectionError):
            # Never blindly retry a POST. Refresh the authoritative state first.
            failures += 1
        if failures >= 5:
            raise RuntimeError(f"Repeated OpenHex failures in {gid}")
        if failures:
            time.sleep(1)


def check_other_profile(journal):
    if journal not in ("expert", "auctionv22"):
        return
    path = HOME / ("expert.key" if journal == "auctionv22" else "auctionv22.key")
    if path.exists():
        other = API(path.read_text().strip())
        # A waiting seat can be seated between the two reads.
        if other("queue/status")["queued"]["4p"] or other("games?status=active"):
            raise RuntimeError("Resume or leave the other profile before playing")


def play(api, mode, *, policy=None, revision=None, separate=False):
    journal = "auctionv22" if separate else mode
    active = api("games?status=active")
    if not active and not api("queue/status")["queued"]["4p"]:
        check_other_profile(journal)
        if low_battery():
            raise RuntimeError("Battery below 25%. Connect power before joining another ranked match.")
        try:
            api("queue/join", {"mode": "4p"})
        except HTTPError as exc:
            if exc.code != 409:
                raise
    while not active:
        time.sleep(4)
        # Losing a read while waiting does not remove our queue entry. Stay
        # available for the match without resending the join request.
        try:
            active = api("games?status=active")
        except HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504):
                raise
        except (URLError, TimeoutError, ConnectionError):
            continue
    print("Playing", active[0]["id"], file=sys.stderr, flush=True)
    result = match(api, active[0]["id"], mode, policy=policy)
    if policy is not None:
        result["policy"] = policy.__module__ + "." + policy.__qualname__
        result["revision"] = revision
    print(json.dumps(result), flush=True)
    with (HOME / f"{journal}.jsonl").open("a") as log:
        print(json.dumps(result), file=log)
    return result


def client_lock(mode):
    """Hold an exclusive advisory lock for the lifetime of a local ranked run."""
    import fcntl

    handle = (HOME / f"{mode}.lock").open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise RuntimeError("Another local ranked client holds this seat") from None
    return handle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["expert", "normal"], default="expert")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("register").add_argument("name")
    commands.add_parser("status")
    commands.add_parser("play").add_argument("--games", type=int, default=1)
    commands.add_parser("leave-queue")
    args = parser.parse_args()
    path = HOME / (args.mode + ".key")
    if args.command == "register":
        return register(path, args.name)
    api = API(path.read_text().strip())
    info = api("bots/me")
    if info["mode"] != "4p":
        raise ValueError("Only the four-player ladder is supported")
    if args.command == "status":
        print(json.dumps(info, indent=2))
    elif args.command == "leave-queue":
        print(api("queue/leave", {"mode": "4p"}))
    else:
        if args.games <= 0:
            parser.error("Expected a positive number of games")
        with client_lock(args.mode):
            for _ in range(args.games):
                play(api, args.mode)


if __name__ == "__main__":
    main()
