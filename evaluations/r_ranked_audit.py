"""Compare frozen policies on identical, actor-filtered post-production prompts."""
import argparse
import json
from pathlib import Path

from .goal_auctionv2 import Candidate as Sites
from .goal_auctionv21 import Candidate as Proof
from .goal_competition import EXPERT
from .goal_auctionv22 import Candidate as Funded
from .r_position import histories, post_production


def compare(doc, policies=(Sites, Proof), *, bot=EXPERT):
    from .hexbridge import local
    if doc["status"] != "completed":
        raise ValueError("Completed replays only")
    hero = next(p["color"] for p in doc["players"] if p["botId"] == bot)
    actor = hero
    turn = 0
    for i, event in enumerate(doc["events"]):
        if event["type"] == "playerLeft":
            break
        if event["type"] != "diceRolled":
            continue
        turn += 1
        if event["player"] != actor or doc["events"][i+1]["type"] != "resourcesProduced":
            continue
        stop = i + 2
        state = post_production(doc, stop)
        filtered = local.filter_state_for_player(local.to_json(state), actor)
        view = local.convert_state_field_names(filtered)
        if any(p["color"] != actor and (p["hand"] or p["devCards"]) for p in view["players"]):
            raise ValueError("Hidden hand in observation")
        history = histories(doc, stop)[actor]
        actions = []
        for policy in policies:
            seat = local.Seat(view["board"], "expert")
            seat.policy = policy
            actions.append(seat.decide(view, actor, history))
        yield dict(game=doc["gameId"], turn=turn, choices=actions, changed=actions[0] != actions[1])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cohort", type=Path)
    p.add_argument('--v22', action='store_true', help='Compare Proof against Funded on historical profiles')
    a = p.parse_args()
    for row in json.loads(a.cohort.read_text()):
        doc = json.loads((a.cohort.parent / "replays" / (row["game"] + ".json")).read_text())
        policies = (Proof, Funded) if a.v22 or row.get("name") == "AuctionV22" else (Sites, Proof)
        observations = list(compare(doc, policies, bot=row.get("bot", EXPERT)))
        print(row["game"], len(observations), json.dumps([d for d in observations if d["changed"]]))
