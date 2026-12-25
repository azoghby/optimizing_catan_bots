"""Explicitly run one ranked Expert trial, recording the revision and public result."""

import argparse
from importlib import import_module
import json
from pathlib import Path
import subprocess

from .hexbridge.ladder import API, HOME, client_lock, play, register
from .hexbridge.replay import summarize


def profile_for(policy, separate):
    if separate:
        if policy != "auctionv22":
            raise ValueError("AuctionV22 is reserved for the frozen auctionv22 policy")
        return "auctionv22", "AuctionV22"
    if policy in ("auctionv22", "rwealth"):
        raise ValueError("AuctionV22 requires --separate")
    return "expert", "CatanOfflineExpert"


def public_status(api, expected="CatanOfflineExpert"):
    bot = api("bots/me")
    if bot["mode"] != "4p" or bot["name"] != expected:
        raise ValueError(f"Expected the {expected} four-player profile")
    return {k:v for k,v in bot.items() if k.endswith("_4p")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", help="Suffix of the locally validated goal_<policy> module")
    parser.add_argument("--separate", action="store_true", help="Use the dedicated AuctionV22 profile")
    parser.add_argument("--register", action="store_true", help="Public registration only, never queue")
    args = parser.parse_args()
    if args.register and not args.separate:
        parser.error("Registration requires --separate")
    key, name = profile_for(args.policy, args.separate)
    if args.register:
        HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
        with client_lock("expert"):
            return register(HOME / (key + ".key"), name)
    if not args.policy.isidentifier():
        parser.error("Use a Python module suffix")
    root = Path(__file__).resolve().parents[1]
    policy = import_module("evaluations.goal_"+args.policy).Candidate
    revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    folder = root / ".local/ladder/ranked"
    folder.mkdir(parents=True,exist_ok=True)
    with client_lock("expert"):
        api = API((HOME / (key + ".key")).read_text().strip())
        before = public_status(api, name)
        print("Before",before,flush=True)
        result = play(api, "expert", policy=policy, revision=revision, separate=args.separate)
        gid = result["id"]
        log = dict(result=result,before=before,profile=name)
        path = folder/(gid+".json")
        path.write_text(json.dumps(log,indent=2))
        log["after"] = public_status(api, name)
        if result["status"] == "completed":
            log["report"] = summarize(API()(f"games/{gid}/replay"))
        path.write_text(json.dumps(log,indent=2))
        print("After",log["after"],flush=True)


if __name__=="__main__":
    main()
