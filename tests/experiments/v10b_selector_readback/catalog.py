"""Reconstruct the V10b selector union and bind direct observations from test transcripts."""
import argparse
import base64
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import textwrap
import zlib

HERE = Path(__file__).resolve().parent
RECORDS = HERE / 'records'
HEAD = '7f00287d4b0a1a6af9bc55d33b002afc1de5556c'
INPUTS = {
    'module-maturity-v1.json': '86da7e012c3b25e6753b2a87104ab193bd4d915eb81a1e691824c5a7cb3e104f',
    'applicability-v1.json': 'c7e59db8344f02dc838ba13c5275f0cca15655c05512e706d14e433c9712355b'
}


def need(cond, msg):
    if not cond:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def packed(data):
    return json.dumps(data, ensure_ascii=True, separators=(',', ':'), sort_keys=True).encode()


def encode(data):
    b64 = base64.b64encode(zlib.compress(packed(data), 9)).decode('ascii')
    return textwrap.fill(b64, width=100) + '\n'


def decode(path):
    data = base64.b64decode(''.join(path.read_text().splitlines()), validate=True)
    return json.loads(zlib.decompress(data))


def registry(root):
    data = []
    for name, expected in INPUTS.items():
        raw = (root / 'config/pon' / name).read_bytes()
        need(sha(raw) == expected, name)
        data.append(json.loads(raw))
    rows = defaultdict(lambda: [set(), set()])
    for m in data[0]['modules']:
        for op in m['responsibilities']:
            need(op['operation'].split('.')[0] == m['id'], 'module prefix')
            for s in op['evidence_selectors']:
                rows[s][0].add(op['operation'])
    for p in data[1]['profiles']:
        for s in p['tests']:
            rows[s][1].add(p['id'])
    return [[name, sorted(ops), sorted(profiles)] for name, (ops, profiles) in sorted(rows.items())]


def cases(text):
    # unittest can interleave SQLite resource warnings with a single case's line.
    # Accept a continuation only when every interruption is a complete warning, with or without a source line.
    text = re.sub(r'[^\n]*?:\d+: ResourceWarning: unclosed database in <sqlite3\.Connection object at '
                  r'0x[0-9a-f]+>\n(?:  [^\n]*\n)?ResourceWarning: Enable tracemalloc to get the object '
                  r'allocation traceback\n', lambda m: m[0].split(' ... ')[0] + ' ... '
                  if ' ... ' in m[0].splitlines()[0] else '', text)
    lines = re.findall(r'^(test_\w+) \((\w+)\.(\w+)\.\1\) \.\.\. (ok|FAIL|ERROR|skipped)\b', text, re.M)
    result = {f'{mod}.{cls}.{name}': status for name, mod, cls, status in lines}
    need(len(result) == len(lines), 'duplicate cases')
    return result


def direct(parent):
    data = {}
    for attempt in ('direct-a', 'direct-b'):
        base = parent / attempt
        for name, info in sorted(json.loads((base / 'index.json').read_bytes()).items()):
            stem = Path(name).stem
            raw = (base / (stem + '.log')).read_bytes()
            need(len(raw) == info['size'] and sha(raw) == info['sha256'], stem)
            log = raw.decode()
            ran = int(re.findall(r'^Ran (\d+) tests? in ', log, re.M)[-1])
            data[attempt + '-' + stem] = dict(
                file=name, blob=info['source'], log_sha256=sha(raw), size=len(raw),
                requested=info['selectors'], observed=cases(log), ran=ran, exit=info['exit'],
                sqlite_warnings=log.count('ResourceWarning: unclosed database in <sqlite3.Connection'),
                result=log.strip().splitlines()[-1].split()[0])
    return data


def rust_cases(text, leaf):
    marks = list(re.finditer(r'^\s*Running (?:unittests )?(\S+) \((.+?)\)\s*$', text, re.M))
    result = {}
    for i, x in enumerate(marks):
        part = text[x.end():marks[i+1].start() if i+1 < len(marks) else len(text)]
        binary = Path(x[2]).name
        hits = [[leaf[case.split('::')[-1]], case, status] for case, status in re.findall(
            r'^test (\S+) \.\.\. (ok|FAILED|ignored)\b', part, re.M) if case.split('::')[-1] in leaf]
        if hits:
            groups = list(re.finditer(r'^test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; '
                                      r'(\d+) measured; (\d+) filtered out', part, re.M))
            need(groups and binary not in result, 'incomplete or duplicate binary')
            # A child test may finish before the parent suite.
            group = groups[-1]
            result[binary] = dict(target=Path(x[1]).name, hits=hits,
                                  summary=[group[1], *map(int, group.groups()[1:])])
    return result


def recheck(root, logs, rows):
    leaf = {t.split('::')[-1]: i for i, (t, _, _) in enumerate(rows) if '.rs::' in t}
    need(direct(logs / 'select-transcript') == decode(RECORDS / 'direct.z64'), 'direct receipts')
    for name, entry in json.loads((RECORDS / 'rust.json').read_bytes()).items():
        raw = (logs / name).read_bytes()
        need(sha(raw) == entry['sha256'] and rust_cases(raw.decode(), leaf) == entry['tests'], name)
    for name, entry in json.loads((RECORDS / 'remote.json').read_bytes()).items():
        raw = (logs / name).read_bytes()
        need(sha(raw) == entry['log_sha256'] and len(raw) == entry['size'], name)
        log = raw.decode()
        need(cases(log) == entry['observed'], name)
        need(int(re.findall(r'^Ran (\d+) tests? in ', log, re.M)[-1]) == entry['ran'], name)
        need(log.strip().splitlines()[-1].split()[0] == entry['result'], name)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('--logs', type=Path)
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    catalog = registry(args.root)
    if args.out:
        args.out.mkdir(exist_ok=True)
        (args.out / 'catalog.z64').write_text(encode(catalog))
        if args.logs:
            (args.out / 'direct.z64').write_text(encode(direct(args.logs / 'select-transcript')))
    else:
        need(catalog == decode(RECORDS / 'catalog.z64'), 'registry mismatch')
        if args.logs:
            recheck(args.root, args.logs, catalog)
    print(HEAD, len(catalog), sha(packed(catalog)))
