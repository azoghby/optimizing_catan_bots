"""Keep self-play, tuning and evaluation on separate simulator seeds."""
from contextlib import contextmanager
import json

from .v18_gate import check_block


@contextmanager
def reserve(folder, stem, start, count):
    folder.mkdir(parents=True, exist_ok=True)
    check_block(folder.parent / "v18", start, count)
    # Lock only during reservation. Keep ranges even if a run is interrupted.
    lock = folder / "reserving"
    lock.mkdir()
    try:
        for prior in folder.glob("*.range"):
            first, end = json.loads(prior.read_text())
            if first < start + count and start < end:
                raise ValueError(f"Seed overlap with {prior}")
        for prior in folder.glob("*.jsonl"):
            if prior.with_suffix(".range").exists():
                continue
            with prior.open() as stream:
                if any(start <= json.loads(line)["seed"] < start+count for line in stream):
                    raise ValueError(f"Seed overlap with {prior}")
        path = folder / f"{stem}-{start}.jsonl"
        with path.with_suffix(".range").open("x") as out:
            json.dump([start, start+count], out)
    finally:
        lock.rmdir()
    with path.open("x") as out:
        yield path, out
