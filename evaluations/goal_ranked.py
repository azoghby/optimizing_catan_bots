"""Explicitly run one ranked Expert trial, recording the revision and public result."""

import argparse
from importlib import import_module
import json
from pathlib import Path
import subprocess

from .hexbridge.ladder import API, HOME, client_lock, play
from .hexbridge.replay import summarize


def public_status(api):
    bot = api("bots/me")
    if bot["mode"] != "4p" or bot["name"] != "CatanOfflineExpert":
        raise ValueError("Expected the existing CatanOfflineExpert four-player profile")
    return {k:v for k,v in bot.items() if k.endswith("_4p")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", help="Suffix of the locally validated goal_<policy> module")
    args = parser.parse_args()
    if not args.policy.isidentifier():
        parser.error("Use a Python module suffix")
    root = Path(__file__).resolve().parents[1]
    policy = import_module("evaluations.goal_"+args.policy).Candidate
    revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    folder = root / ".local/ladder/ranked"
    folder.mkdir(parents=True,exist_ok=True)
    with client_lock("expert"):
        api = API((HOME/"expert.key").read_text().strip())
        before = public_status(api)
        print("Before",before,flush=True)
        result = play(api,"expert",policy=policy,revision=revision)
        gid = result["id"]
        log = dict(result=result,before=before)
        path = folder/(gid+".json")
        path.write_text(json.dumps(log,indent=2))
        log["after"] = public_status(api)
        if result["status"] == "completed":
            log["report"] = summarize(API()(f"games/{gid}/replay"))
        path.write_text(json.dumps(log,indent=2))
        print("After",log["after"],flush=True)


if __name__=="__main__":
    main()
