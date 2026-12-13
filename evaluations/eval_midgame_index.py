"""Make a local, searchable CSV index of the decisions inspected in a census."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path

from .eval_midgame_corpus import Board, census_path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    template = census_path(Board('*', 0, ''), args.cache)
    paths = sorted(args.cache.glob(template.name))
    if not paths:
        p.error('no census files found in cache')
    positions = Counter()
    boards = Counter()
    availability = Counter()
    multi_build = agreed = matched = checked = records = 0
    with args.output.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('source', 'board', 'seed', 'move', 'seat', 'points', 'bookmarked',
                         'observed_actor_win', 'recorded_action', 'baseline_action', 'available_representatives'))
        for path in paths:
            with gzip.open(path, 'rt') as stream_in:
                doc = json.load(stream_in)
            source = doc['source']
            boards[source] += 1
            records += doc['records']
            checked += doc['matched'] is not None
            matched += int(doc['matched'] is True)
            for row in doc['choices']:
                position = row['recorded'][:]
                # The source log reveals the card purchased after the decision.
                if position[1] == 'BUY_DEVELOPMENT_CARD':
                    position[2] = None
                actions = row['alternatives']
                kinds = {a[1] for a in actions}
                availability.update(kinds)
                multi_build += len(kinds.intersection({'BUILD_SETTLEMENT', 'BUILD_CITY', 'BUY_DEVELOPMENT_CARD', 'BUILD_ROAD'})) >= 2
                positions[source] += 1
                agreed += position == row['baseline']
                writer.writerow((source, doc['board'], doc['seed'], row['move'], row['color'],
                                 row['points'], row['bookmarked'],
                                 int(row['color'] == doc['winner']) if doc.get('winner') else '', json.dumps(position),
                                 json.dumps(row['baseline']), json.dumps(actions)))
    print('Boards', dict(boards), 'records', records, 'reproduced winners', matched, '/', checked)
    print('Positions', dict(positions), 'total', sum(positions.values()))
    print('Exact recorded/v16 agreement', agreed, 'multiple paid build families', multi_build)
    print('Available families', dict(availability))


if __name__ == '__main__':
    main()
