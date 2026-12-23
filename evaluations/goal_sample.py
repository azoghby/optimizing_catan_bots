"""Fixed public replay sample for the trade and field reports, games 4–20."""
from pathlib import Path

from .goal_competition import replay

GAMES = (
    "8b326fc091684644",
    "c1b2d9ccbd9c4f0a",
    "9660a6cbf218496a",
    "5453c2fea56e41d7",
    "5d11e0d29c1b4ecd",
    "6017857e1dda475e",
    "b8bc2dbd0f064cc2",
    "449bc8e38fdd4d5a",
    "47648e42196a4056",
    "d59a0f00d5b743ed",
    "e254e1de9dfb44bd",
    "de95b456750f4062",
    "d1798422754d4cd3",
    "8d93e0a0ad9147ac",
    "b8c01bdde14444ae",
    "469116af2d8c4108",
    "e295316234b045aa",
)


def sample():
    cache = Path(".local/openhex")
    cache.mkdir(parents=True, exist_ok=True)
    for gid in GAMES:
        game = replay(gid, cache)
        if game["gameId"] != gid or game["status"] != "completed":
            raise ValueError(f"Expected completed replay {gid}")
        yield game
