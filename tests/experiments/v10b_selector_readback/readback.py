"""Join the declaration catalog to direct outcomes. No candidate code is executed."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from catalog import HEAD, HERE, RECORDS, decode, need, packed, registry, sha

PINS = {
    'catalog.z64': '3b96281da4558191df376d11ac2bd706e05e16078c68694f215bf5408101d337',
    'direct.z64': '3508468169ead7a514f425393087e90502065982b544c0242433d3235d36a45c',
    'remote.json': 'c72a4638c7509f9138db6c64cc6dbc08e8642d96ffb79b7189b65049defff571',
    'rust.json': '570af2c1587ea3499fd9dfb240d723cde0476e0e3b968b5bd00b8d3167576231'
}
EMPTY = 'M16.TrainCompatibleCandidate'
OBS = 'v10b-reg-join-d-observer.log'
STATES = ['pass_group', 'pass_body_only', 'failed', 'error', 'ignored', 'unobserved']


def load():
    for name, pin in PINS.items():
        need(sha((RECORDS / name).read_bytes()) == pin, name)
    return (decode(RECORDS / 'catalog.z64'), decode(RECORDS / 'direct.z64'),
            json.loads((RECORDS / 'remote.json').read_bytes()),
            json.loads((RECORDS / 'rust.json').read_bytes()))


def split(rows):
    names = [r[0] for r in rows]
    need(names == sorted(set(names)) and len(names) == 638, 'selector order and count')
    py, rs = {}, {}
    for i, selector in enumerate(names):
        name, trial = selector.split('::', 1)
        if name.endswith('.py'):
            key = Path(name).stem + '.' + trial
            need(key not in py, 'ambiguous Python qualified name')
            py[key] = i
        else:
            need(name.endswith('.rs') and trial not in rs, 'ambiguous Rust leaf')
            rs[trial] = i
    need((len(py), len(rs)) == (365, 273), 'language counts')
    return py, rs


def check_target(src, binary, unit):
    p = Path(src)
    need(p.parts[0:2] == ('trillionnium', 'crates'), 'crate path')
    target = p.stem if p.parts[3] in ('tests', 'examples') else p.parts[2].replace('-', '_')
    unit_file = p.name if p.parts[3] != 'src' or p.name == 'main.rs' else 'lib.rs'
    need(binary.rsplit('-', 1)[0] == target and unit == unit_file, 'wrong Cargo target')


def join(rows, direct, remote, rust):
    py, rs = split(rows)
    records = defaultdict(list)
    for name, group in rust.items():
        need(re.fullmatch('[a-f0-9]{64}', group['sha256']), 'Cargo transcript')
        for binary, unit in group['tests'].items():
            result, ok, bad, ignored, measured, filtered = unit['summary']
            need((result, bool(bad)) in [('ok', False), ('FAILED', True)], 'Cargo result')
            limits = {'ok': ok, 'ignored': ignored, 'FAILED': bad}
            counts = Counter(case[2] for case in unit['hits'])
            need(all(k in limits and v <= limits[k] for k, v in counts.items()), 'Cargo totals')
            seen = set()
            for idx, trial, verdict in unit['hits']:
                need(idx not in seen and rs[trial.split('::')[-1]] == idx, 'Cargo test identity')
                check_target(rows[idx][0].split('::')[0], binary, unit['target'])
                seen.add(idx)
                records[idx].append([name, verdict, result == 'ok'])
    for collection in (direct, remote):
        for key, rec in collection.items():
            if collection is remote and key == OBS:
                continue
            need(re.fullmatch('[a-f0-9]{64}', rec['log_sha256']) and rec['size'] > 0, 'Python transcript')
            group_ok = rec['result'] == 'OK'
            obs = rec['observed']
            need(rec['result'] in ('OK', 'FAILED') and rec['ran'] >= len(obs), 'Python result')
            if group_ok:
                need(rec['ran'] == len(obs) and set(obs.values()) <= {'ok', 'skipped'}, 'Python totals')
            if collection is direct:
                need(group_ok == (rec['exit'] == 0), 'Python exit')
                requested = set(rec['requested'])
                need(all(rows[i][0].split('::')[0] == rec['file'] for i in requested), 'Python file')
                seen = {py[t] for t in obs}
                need(seen <= requested and (not group_ok or seen == requested), 'Python request')
                for idx in sorted(requested - seen):
                    records[idx].append([key, 'no_literal', False])
            for t, status in obs.items():
                need(status in ('ok', 'FAIL', 'ERROR', 'skipped'), 'Python case')
                if t in py:
                    records[py[t]].append([key, status, group_ok])
    return records


def status(observations):
    verdicts = {s for _, s, _ in observations}
    if 'ok' in verdicts:
        return 'pass_group' if any(s == 'ok' and g for _, s, g in observations) else 'pass_body_only'
    if verdicts & {'FAILED', 'FAIL'}:
        return 'failed'
    if 'ERROR' in verdicts:
        return 'error'
    if verdicts & {'ignored', 'skipped'}:
        return 'ignored'
    return 'unobserved'


def report(rows, evidence):
    buckets = defaultdict(set)
    observations = []
    for i, (name, ops, profiles) in enumerate(rows):
        seq = evidence.get(i, [])
        observations.append(dict(index=i, selector=name, status=status(seq), records=seq))
        keys = ['all', 'python' if '.py::' in name else 'rust']
        if ops:
            keys.append('operations')
        if profiles:
            keys.append('profiles')
        if ops and profiles:
            keys.append('overlap')
        for k in [*keys, *{'module/' + t.split('.')[0] for t in ops},
                  *['operation/' + t for t in ops], *['profile/' + t for t in profiles]]:
            buckets[k].add(i)
    need("operation/" + EMPTY not in buckets, "empty operation unexpectedly bound")
    buckets["operation/" + EMPTY] = set()
    groups = {}
    for key, ids in sorted(buckets.items()):
        counts = Counter(observations[i]['status'] for i in ids)
        groups[key] = {s: counts[s] for s in STATES} | dict(total=len(ids))
    mixed = [o['index'] for o in observations if o['status'] == 'pass_group'
             and any(not ok for _, _, ok in o['records'])]
    prior = [o['index'] for o in observations if o['status'] == 'pass_group'
             and any(v != 'ok' for _, v, _ in o['records'])]
    out = dict(head=HEAD, groups=groups, operations_without_selectors=[EMPTY], case_log_sha256=sha(packed(observations)),
               group_pass_and_failed_group=mixed, group_pass_and_other_outcome=prior,
               exceptions=[o['index'] for o in observations if o['status'] != 'pass_group'])
    return out, observations


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path)
    p.add_argument('--cases', type=Path)
    p.add_argument('--emit', type=Path)
    args = p.parse_args()
    rows, direct, remote, rust = load()
    if args.root:
        need(registry(args.root) == rows, 'registry mapping')
        decl = json.loads((args.root / 'config/pon/module-maturity-v1.json').read_bytes())
        empty = [r['operation'] for m in decl['modules'] for r in m['responsibilities']
                 if not r['evidence_selectors']]
        need(empty == [EMPTY], 'unbound operations')
        for rec in direct.values():
            raw = (args.root / rec['file']).read_bytes()
            need(hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest() == rec['blob'], 'source')
    result, obs = report(rows, join(rows, direct, remote, rust))
    if args.emit:
        args.emit.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    else:
        need(result == json.loads((HERE / 'summary.json').read_bytes()), 'derived result')
    if args.cases:
        args.cases.write_text(''.join(json.dumps(r, sort_keys=True) + '\n' for r in obs))
    for key in ('all', 'python', 'rust', 'operations', 'profiles', 'overlap'):
        print(key, result['groups'][key])
    print('pass with failed group elsewhere', len(result['group_pass_and_failed_group']),
          'other outcome', len(result['group_pass_and_other_outcome']))


if __name__ == '__main__':
    main()
