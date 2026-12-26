"""Read the two Git trees, verify each selected input, and inventory declared authority."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath as Pure
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

BASE = '660e56ddb933c9a30740599d86ea932d07dc6f5e'
REV = '7f00287d4b0a1a6af9bc55d33b002afc1de5556c'
TREE = '61d589a3f3803d3a5d2cf4dde7c6987d912e8c51'
PLAN = 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
AUTHORITY = 'docs/architecture/TRNM_DOCUMENTATION_AUTHORITY_V1.md'
MATURITY = 'config/pon/module-maturity-v1.json'
PROFILES = 'config/pon/applicability-v1.json'
CONTRACT = 'config/pon/module-contracts-v1.json'
TOOLS = ('report_current_implementation', 'check_applicability',
         'report_module_evidence', 'check_invariant_evidence')


def need(ok, label):
    if not ok:
        raise ValueError(label)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args],
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH='1'))


def entries(repo, ref, *scope):
    result = {}
    for item in git(repo, 'ls-tree', '-rz', ref, '--', *scope).split(b'\0'):
        if item:
            meta, path = item.split(b'\t', 1)
            mode, kind, oid = meta.decode().split()
            result[path.decode()] = (mode, kind, oid)
    return result


def checked(root, items, name):
    p = root / name
    need(name in items and items[name][:2] in [('100644', 'blob'), ('100755', 'blob')],
         'expected ordinary blob: '+name)
    need(p.resolve() == p and p.is_file(), 'absent or linked: '+name)
    raw = p.read_bytes()
    blob = ('blob %d\0' % len(raw)).encode() + raw
    need(hashlib.sha1(blob).hexdigest() == items[name][2], 'Git content mismatch: '+name)
    return raw


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dependency_names(registry, maturity):
    names = {PLAN, AUTHORITY, MATURITY, PROFILES, CONTRACT, 'trillionnium/Cargo.toml',
             'config/consensus-mainline.json', registry['source_inventory']}
    names.update('scripts/ci/'+tool+'.py' for tool in TOOLS)
    for item in maturity['evidence_packages'].values():
        names.add(item['manifest'])
        if item['qualification']:
            names.add(str(Pure(item['manifest']).parent / item['qualification']))
    for m in maturity['modules']:
        for r in m['responsibilities']:
            names.add(r['controlled_entrypoint']['path'])
            names.update(s['path'] for s in r['runtime_symbols'])
            names.update(s.split('::')[0] for s in r['evidence_selectors'])
    for profile in registry['profiles']:
        names.update([profile['document'], profile['entrypoint']['path']])
        if profile['configuration']:
            names.add(profile['configuration'])
        names.update(s.split('::')[0] for s in profile['tests'])
    return names


def selected(registry, maturity):
    refs = defaultdict(lambda: [set(), set()])
    for m in maturity['modules']:
        for r in m['responsibilities']:
            for selector in r['evidence_selectors']:
                refs[selector][0].add(r['operation'])
    for p in registry['profiles']:
        for selector in p['tests']:
            refs[selector][1].add(p['id'])
    return refs


def summarize_contracts(items, contracts, maturity, registry):
    docs = {m['id']: m for m in contracts['modules']}
    out = {}
    roles = Counter()
    fields = set('id inputs output algorithm commit errors limits'.split())
    for mod in maturity['modules']:
        ident = mod['id']
        contract = docs[ident]
        specs = contract['operations']
        links = [contract['specification'], contract['shared_contract'], *contract['source_refs']]
        need(all(p in items for p in links), 'module references '+ident)
        need({s['id'] for s in specs} == {r['operation'] for r in mod['responsibilities']},
             'procedure set '+ident)
        need(all(set(s) == fields and all(isinstance(v, str) and v.strip() for v in s.values())
                 for s in specs), 'procedure fields '+ident)
        kinds = Counter(r['implementation_kind'] for r in mod['responsibilities'])
        roles.update(kinds)
        out[ident] = dict(document=contract['specification'], procedures=len(specs), kinds=kinds,
                          product_entrypoints=sum(bool(r['ordinary_product_entrypoint'])
                                                 for r in mod['responsibilities']),
                          integrated=mod['native_product_integrated'],
                          accepted=mod['independent_accepted'])
    refs = selected(registry, maturity)
    totals = Counter('both' if a and b else 'procedure_only' if a else 'profile_only'
                     for a, b in refs.values())
    return dict(modules=out, kinds=roles, selectors=len(refs), overlap=totals,
                selector_files=len({s.split('::')[0] for s in refs}),
                languages=Counter(Pure(s.split('::')[0]).suffix for s in refs),
                fields=sorted(fields), profiles=Counter(r['evidence_class'] for r in registry['profiles']),
                delivery=registry['delivery'])


def link_targets(name, text):
    # Intentionally narrow. Process only single-line inline links outside code fences.
    fence = ''
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if marker:
            m = marker[1]
            if not fence:
                fence = m
            elif m[0] == fence[0] and len(m) >= len(fence):
                fence = ''
            continue
        if fence:
            continue
        line = re.sub(r'(`+).*?\1', '', line)
        for m in re.finditer(r'\[[^\[\]]+\]\(([^\s()<>]+)\)', line):
            href = urlsplit(m[1])
            if href.scheme or href.netloc or not href.path or href.path.startswith('/'):
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(href.path)))
            yield number, target


def results(repo, root, run_original):
    need(git(repo, 'rev-parse', REV+'^{tree}').decode().strip() == TREE, 'candidate tree')
    current = entries(repo, REV)
    old = entries(repo, BASE, 'docs/')
    docs = {k: v for k,v in current.items() if k.startswith('docs/')}
    removed = sorted(set(old)-set(docs))
    get = lambda name: checked(root, current, name)
    registry, maturity, contracts = (json.loads(get(n)) for n in [PROFILES, MATURITY, CONTRACT])
    inputs = dependency_names(registry, maturity) | set(docs)
    sha = hashlib.sha256()
    all_targets = set(current) | {str(p) for n in current for p in Pure(n).parents}
    delta, links, sections, extensions = [], Counter(), Counter(), Counter()
    absent, markdown, sizes = [], {}, Counter()
    for n in sorted(inputs):
        raw = get(n)
        sha.update((digest(raw)+'  '+n+'\n').encode())
        if n not in docs:
            continue
        ext = Pure(n).suffix
        sections[n.split('/')[1]] += 1
        extensions[ext] += 1
        sizes[ext] += len(raw)
        if ext == '.json':
            json.loads(raw)
        flag = 'same' if old.get(n) == current[n] else ('modified' if n in old else 'added')
        if flag != 'same':
            delta.append([n, flag, len(raw), current[n][2]])
        if ext != '.md':
            continue
        text = raw.decode()
        markdown[n] = text
        for line, target in link_targets(n, text):
            links['local'] += 1
            if target in all_targets:
                links['resolved'] += 1
            else:
                absent.append([n, line, target])
    need(PLAN in markdown[AUTHORITY], 'sole development plan')
    plan = markdown[PLAN]
    source = summarize_contracts(current, contracts, maturity, registry)
    if run_original:
        subprocess.run([sys.executable, '-IB', 'scripts/ci/report_current_implementation.py', '--check'],
                       cwd=root, stdout=sys.stderr, check=True)
        code = ('import sys;sys.path.insert(0,"scripts/ci");import check_applicability as c;'
                'r=c.validate();print(r["result"],len(r["procedures"]),len(r["profiles"]),'
                'r["tests_executed_by_this_checker"],r["acceptance_granted"])')
        observed = subprocess.check_output([sys.executable,'-IB','-c',code], cwd=root, text=True)
        need(observed.strip() == 'PASS 39 25 False False', 'original procedure and profile checks')
    changes = Counter(r[1] for r in delta)
    return dict(revision=REV, candidate_tree=TREE, base=BASE, files=len(current), docs=len(docs),
                prior_docs=len(old), removed=removed, changes=changes,
                changed_markdown=sum(x[0].endswith('.md') for x in delta),
                sections=sections, by_extension=extensions, bytes_by_extension=sizes,
                plan=dict(path=PLAN, lines=len(plan.splitlines()), sha256=digest(plan.encode())),
                direct_inputs=len(inputs), sorted_input_manifest_sha256=sha.hexdigest(),
                registry=source, inline_links=links, missing_targets=absent, delta=delta)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo', type=Path, help='Git repository containing both pinned trees')
    p.add_argument('--root', type=Path, help='materialized candidate files, defaults to repository')
    p.add_argument('--original', action='store_true', help='also run pinned repository validators')
    a = p.parse_args()
    print(json.dumps(results(a.repo.resolve(), (a.root or a.repo).resolve(), a.original),
                     sort_keys=True, indent=2))
