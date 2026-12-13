"""Save reusable training labels from unfiltered, frozen-bot self-review screens."""
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.serialization import action_from_json
from .replay_learning import BASE, trade_context


def review_rows(report):
    if report["revision"] not in ("v_17", BASE) or "sources" not in report:
        return []
    boards = {s["seed"] for s in report["sources"]}
    rows = []
    for pos in report["screened"]:
        # High seeds belong to the learner's training and sealed evaluation ranges.
        if pos["board"] not in boards or pos["board"] >= 10_000_000:
            continue
        actions = [action_from_json(a) for a in pos["actions"]]
        if actions[0].action_type not in (T.OFFER_TRADE, T.MARITIME_TRADE):
            continue
        for action, result in zip(actions[1:], pos["results"], strict=True):
            if action.action_type != T.BUY_DEVELOPMENT_CARD:
                continue
            hand = pos.get("hand_counts")
            if hand is None:  # First-generation reports only stored their readable hand.
                hand = [0] * len(RESOURCES)
                for item in pos["hand"].split(", "):
                    count, resource = item.split()
                    hand[RESOURCES.index(resource.upper())] = int(count)
            knights = pos["played_knights"]
            key = trade_context(actions[0], hand, knights[pos["actor"]],
                                max(n for c, n in knights.items() if c != pos["actor"]))
            rows.append(dict(board=pos["board"], move=pos["move"], key=key,
                             worlds=result["worlds"], gained=result["gained"], lost=result["lost"]))
    return rows


def save_review_labels(report, store):
    rows = review_rows(report)
    if not rows:
        return
    data = json.dumps(rows, sort_keys=True)
    folder = store / "reviews"
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / (hashlib.sha256(data.encode()).hexdigest() + ".json")
    with NamedTemporaryFile(mode="w", dir=folder, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(target)
