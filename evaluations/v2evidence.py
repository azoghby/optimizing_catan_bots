"""Export compact, public-safe win evidence for the two frozen comparisons."""
import csv
from pathlib import Path

from .v2report import load

TRIALS = (('r26', 2910000, 2048, 'vary'), ('r27', 3010000, 512, 'transfer'))
DEFAULT = Path(__file__).resolve().parents[1] / 'docs' / 'auction_v2_pairs.csv'


def export(path=DEFAULT):
    data = []
    for trial in TRIALS:
        arms = [load(trial[0], name, *trial[1:]) for name in ('auction', 'v2sites')]
        for a, b in zip(*arms, strict=True):
            if a['revision'] != b['revision'] or a['hero'] != b['hero']:
                raise ValueError('Unpaired trial')
            data.append((trial[0], a['seed'], a['field'], a['seat'],
                         int(a['hero'] == a['winner']), int(b['hero'] == b['winner'])))
    with path.open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(('trial', 'seed', 'field', 'seat', 'auction_win', 'sites_win'))
        out.writerows(data)


if __name__ == '__main__':
    export()
