"""Replay every discordant board, audit saved timings and apply the V3 protocol."""
import argparse
import json
import os
import re
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

from .v3_arena import FIELDS, fingerprint, grid, paired, report, save


def load(path):
    return json.loads(path.read_text())


def audit(folder):
    if os.getenv('PYTHONHASHSEED')!='0':
        raise ValueError('Use PYTHONHASHSEED=0')
    config = load(folder/'manifest.json')
    if config['digest'] != fingerprint():
        raise ValueError('Restore the original sources and models before replay')
    keys = grid(config['start'],config['count'],config['fields'])
    policies = tuple(config['policies'])
    rows = [load(folder/f'{k[0]}.json') for k in keys]
    summary = report(rows,keys,policies)
    if summary != load(folder/'report.json'):
        raise ValueError('Report differs from the underlying pairs')
    for row in rows:
        for game in row['games'].values():
            if not re.fullmatch(r'[0-9a-f]{64}', game['actions_sha256']):
                raise ValueError('Missing trace digest')
            for m in game['monitors']:
                if any(type(m[k])!=int or m[k]<0 for k in
                       ('moves','fallback','requests','missing','partial_moves','under_two','forks','offturn','early','peak','over_budget')):
                    raise ValueError('Bad safety counter')
                if (m['fallback']!=m['early']+m['under_two']+m['offturn'] or
                        m['partial_moves']>m['requests'] or m['requests']>m['forks']):
                    raise ValueError('Inconsistent search telemetry')
            if not game['us'] or any(type(t)!=int or t<0 for t in game['us']):
                raise ValueError('Invalid latency')
            hero = game['monitors'][game['seat']]
            if hero['peak']!=max(game['us']) or hero['over_budget']!=sum(t>=1250000 for t in game['us']):
                raise ValueError('Wrong latency counters')
    return config,keys,policies,rows,summary


def reasons(summary,policies):
    control,trial = (summary['arms'][p] for p in policies)
    problems = []
    if not summary['ci_pp'] or summary['ci_pp'][0]<=0 or summary['p']>=.05:
        problems.append('insufficient win evidence')
    if min(summary['fields'].values()) < -3 or sum(v>0 for v in summary['fields'].values())<2:
        problems.append('field regression or narrow gain')
    if min(summary['seats'].values()) < -5:
        problems.append('seat regression')
    p99 = control['latency_ms'][2]
    if trial['latency_ms'][2] > max(p99*1.25,p99+25) or trial['latency_ms'][3]>=3000:
        problems.append('latency')
    for key,denom in [('partial_moves','requests'),('under_two','forks'),('early','moves'),('fallback','moves')]:
        def rate(arm):
            return arm['hero'][key] / max(1,arm['moves'] if denom=='moves' else arm['hero'][denom])
        if rate(trial)-rate(control)>.005:
            problems.append(key)
    return problems


def signature(pair):
    return {p:(g['actions_sha256'],g['actions'],g['winner'],g['turns'])
            for p,g in pair['games'].items()}


def verify(folder,workers):
    config,keys,policies,rows,summary = audit(folder)
    problems = reasons(summary,policies)
    if keys != grid(139000000,1024,FIELDS) or policies[0]!='auctionv22':
        problems.append('exploratory panel')
    if (folder/'failures.jsonl').exists():
        problems.append('review failure journal')
    by_seed = {row['key'][0]:row for row in rows}
    jobs = [(key,policies,config['cached']) for key in keys if key[0] in summary['flips']]
    mismatches = []
    if jobs:
        with ProcessPoolExecutor(workers) as pool:
            for replay in pool.map(paired,jobs):
                i = replay['key'][0]
                if signature(replay)!=signature(by_seed[i]):
                    mismatches.append(i)
    if mismatches:
        problems.append('unstable decisions')
    if fingerprint()!=config['digest']:
        raise ValueError('Source drift')
    result = dict(replayed=len(jobs),mismatches=mismatches,concerns=problems,
                  requires_independent_review=True)
    save(folder/'review.json',result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--workers',type=int,default=1)
    print(json.dumps(verify(**vars(parser.parse_args())),indent=2))
