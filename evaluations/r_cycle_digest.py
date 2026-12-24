"""Stable content hash for paired training records."""
from hashlib import sha256
import json


def digest(rows):
    # No machine timing or game metadata enters the training digest.
    labels = [[r[k] for k in ("seed", "x_a", "x_b", "winner_a", "winner_b")] for r in rows]
    return sha256(json.dumps(labels, sort_keys=True).encode()).hexdigest()
