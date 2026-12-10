#!/usr/bin/env python3
"""Seal the tested Bench bytes in a normal worktree; do not push anything."""
import hashlib
import json
import lzma
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import time

BASE = Path('/home/qq/trnm-hia-continuation-81b89')
TESTED = BASE / 'bench-unicode-final-source'
ROOT = BASE / 'bench-unicode-publish-source'
OUT = BASE / 'bench-unicode-publication-v1'
GATE = BASE / 'bench-unicode-final-gate-v1'
REL = 'hia/qualification/bench-unicode-scope-20261210'
DEST = ROOT / REL
PARENT = '8e5577b830a40fa334619549c177e389194f2342'
BRANCH = 'refs/heads/feature/chain-hia-bench-unicode-publish-81b89'
PLAN = 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
CORPUS = 'config/pon/pq-cross-branch-corpus-v1.json'
OUT.mkdir(mode=0o700)
sys.path.insert(0, str(ROOT))
from hia.tools.qualify import sources


def read(path):
    return json.loads(path.read_text())


def identity(path):
    with path.open('rb') as f:
        return {'bytes': path.stat().st_size,
                'sha256': hashlib.file_digest(f, 'sha256').hexdigest()}


def write_json(path, data):
    with path.open('x') as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write('\n')


def heading_anchors(text):
    anchors, counts = set(), {}
    fenced = False
    for line in text.splitlines():
        if re.match(r'^\s*(```|~~~)', line):
            fenced = not fenced
            continue
        match = re.match(r'^ {0,3}#{1,6}\s+(.+?)(?:\s+#+)?\s*$', line)
        if fenced or not match:
            continue
        title = re.sub(r'<[^>]+>', '', match.group(1)).lower()
        slug = re.sub(r'[^\w\s-]', '', title).replace(' ', '-')
        count = counts.get(slug, 0)
        counts[slug] = count + 1
        anchors.add(slug + ('-' + str(count) if count else ''))
    return anchors


def run(label, args, timeout=60, data=None):
    start = time.monotonic()
    result = subprocess.run(args, cwd=ROOT, input=data, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout)
    (OUT / (label + '.stdout.raw')).write_bytes(result.stdout)
    (OUT / (label + '.stderr.raw')).write_bytes(result.stderr)
    receipt = {'argv': args, 'cwd': str(ROOT), 'exit_code': result.returncode,
               'seconds': time.monotonic() - start, 'timed_out': False}
    write_json(OUT / (label + '.process.json'), receipt)
    print(json.dumps({'label': label, **receipt}), flush=True)
    assert result.returncode == 0, (label, result.stderr[-4000:])
    return result.stdout


assert run('head-before', ['git', 'rev-parse', 'HEAD']).decode().strip() == PARENT
assert run('branch-before', ['git', 'symbolic-ref', 'HEAD']).decode().strip() == BRANCH
assert run('status-before', ['git', 'status', '--porcelain']) == b''
run('preflight-before-copy', ['bash', 'scripts/project-preflight.sh'])
common = Path(run('git-common', ['git', 'rev-parse', '--path-format=absolute', '--git-common-dir']).decode().strip())
config_before = identity(common / 'config')
gate = read(GATE / 'report.json')
assert gate['status'] == 'PASS' and gate['parent'] == PARENT
assert gate['bench_main_tests'] == 50 and gate['project_boundary_tests'] == 28
assert gate['whole_bench_shard_99_executed'] is False
prepared = read(BASE / 'bench-unicode-final-preparation-v1/report.json')
changes = prepared['changes']
assert len(changes) == 4
for name, row in changes.items():
    assert identity(TESTED / name)['sha256'] == row['after_sha256']
    assert identity(ROOT / name)['sha256'] == row['before_sha256']
    shutil.copyfile(TESTED / name, ROOT / name)
assert not DEST.exists()
shutil.copytree(TESTED / REL, DEST)
archive = read(DEST / 'archive.json')
assert archive['sha256'] == '4926cc7e512e5de4447985054eb054e90cb9ec662ae68f8aee4a91780446c21e'
assert identity(DEST / 'raw-evidence.tar.xz') == {key: archive[key] for key in ('bytes', 'sha256')}
assert archive['all_logical_members_independently_read_back'] is True
assert archive['logical_members'] == archive['verified_members'] == 56595
pins = read(GATE / 'source-before.json')
additional = read(GATE / 'additional-document-inputs.json')
assert len(pins) == 4462 and pins == read(GATE / 'source-after.json')
assert sources() == pins
for name, checksum in additional.items():
    assert identity(ROOT / name)['sha256'] == checksum
for name, row in changes.items():
    assert identity(ROOT / name)['sha256'] == row['after_sha256']
hook = read(BASE / 'bench-unicode-hook-materialization-v1/report.json')
assert hook['status'] == 'PASS' and hook['actual_original_hook_executed'] is True
hook_raw = (ROOT / '.githooks/pre-commit').read_bytes()
assert hashlib.sha1(b'blob ' + str(len(hook_raw)).encode() + b'\0' + hook_raw).hexdigest() == hook['blob']
assert (ROOT / '.githooks/pre-commit').stat().st_mode & 0o777 == 0o755
assert run('author-name', ['git', 'config', '--get', 'user.name']).decode().strip() == 'ProfHepta'
assert run('author-email', ['git', 'config', '--get', 'user.email']).decode().strip() == '102159240+ProfHepta@users.noreply.github.com'
original_tree = run('original-tree', ['git', 'rev-parse', 'HEAD:trillionnium']).decode().strip()
assert original_tree == '738781c06b435f19267409b39bbda6eefcc90ca3'
assert identity(ROOT / 'trillionnium/Cargo.lock')['sha256'] == '6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f'

# These records describe publication preparation, not another product run.
for source, target in (
    (BASE / 'bench-unicode-hook-materialization-v1', DEST / 'hook-preparation'),
    (BASE / 'bench-unicode-publish-setup-v1', DEST / 'publication-setup'),
):
    shutil.copytree(source, target)
for label in ('preflight', 'package'):
    for suffix in ('stdout.raw', 'stderr.raw', 'process.json'):
        name = f'bench-unicode-final-package-v2.{label}.{suffix}'
        shutil.copyfile(BASE / name, DEST / ('package-' + label + '.' + suffix))
shutil.copyfile(Path(__file__), DEST / 'publication.py')
source_transfer = {
    'status': 'PASS', 'tested_directory': str(TESTED), 'publication_directory': str(ROOT),
    'parent': PARENT, 'all_4462_canonical_inputs_identical': True,
    'additional_bound_documents': additional, 'changes': changes,
    'no_product_rerun_claimed_for_copy': True,
    'original_rust_tree': original_tree, 'hook': hook,
}
write_json(DEST / 'source-transfer.json', source_transfer)

old_plan = (BASE / 'bench-unicode-final-preparation-v1/before' / PLAN).read_bytes()
new_plan = (ROOT / PLAN).read_bytes()
assert new_plan.endswith(old_plan)
texts = {
    PLAN: new_plan[:-len(old_plan)].decode(),
    'hia/src/bench/README.md': (ROOT / 'hia/src/bench/README.md').read_text(),
    REL + '/README.md': (DEST / 'README.md').read_text(),
}
markdown = []
for document, text in texts.items():
    for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', text):
        if target.startswith(('https://', 'http://', 'mailto:')):
            continue
        path, _, fragment = target.partition('#')
        resolved = posixpath.normpath(str(PurePosixPath(document).parent / path)) if path else document
        assert resolved != '..' and not resolved.startswith('../') and not resolved.startswith('/')
        if (ROOT / resolved).is_file():
            present = {'working_file': identity(ROOT / resolved)}
        else:
            entry = subprocess.check_output(['git', 'ls-tree', 'HEAD', '--', resolved], cwd=ROOT, timeout=30)
            assert entry and entry.split(b'\t', 1)[1].rstrip(b'\n').decode() == resolved, (document, target)
            present = {'frozen_git_entry': entry.decode().strip()}
        if fragment:
            target_text = ((ROOT / resolved).read_text() if (ROOT / resolved).is_file()
                           else subprocess.check_output(['git', 'show', 'HEAD:' + resolved],
                                                        cwd=ROOT, timeout=30).decode())
            assert fragment in heading_anchors(target_text), (document, target, 'missing heading anchor')
            present['heading_anchor'] = fragment
        markdown.append({'document': document, 'target': target, 'resolved': resolved, **present})
publication = {
    'status': 'PASS', 'all_final_sources_match_execution': True,
    'canonical_source_count': len(pins), 'additional_bound_documents': len(additional),
    'markdown_scope': 'complete Bench README and evidence README; newly added sole-plan entry',
    'markdown_targets': markdown, 'original_rust_tree': original_tree,
    'original_cargo_lock_sha256': identity(ROOT / 'trillionnium/Cargo.lock')['sha256'],
    'ordinary_main_tests': 50, 'project_boundary_tests': 28,
    'hosted_all_37': 'NOT_EXECUTED', 'whole_bench_99': 'NOT_EXECUTED',
    'production_activation': False, 'whole_chain_native': False,
}
write_json(DEST / 'publication-gates.json', publication)

paths = sorted(changes) + [REL]
run('preflight-before-stage', ['bash', 'scripts/project-preflight.sh'])
run('stage', ['git', 'add', '--sparse', '--', *paths])
run('staged-diff-before', ['git', 'diff', '--cached', '--check'])
run('staged-original-hook-before', ['bash', '.githooks/pre-commit'])
for label in ('staged-diff-before', 'staged-original-hook-before'):
    for suffix in ('stdout.raw', 'stderr.raw', 'process.json'):
        shutil.copyfile(OUT / (label + '.' + suffix), DEST / (label + '.' + suffix))
run('stage-gate-records', ['git', 'add', '--sparse', '--', REL])
run('staged-diff-final', ['git', 'diff', '--cached', '--check'])
run('staged-original-hook-final', ['bash', '.githooks/pre-commit'])
staged = run('staged-names', ['git', 'diff', '--cached', '--name-only', '-z']).split(b'\0')
staged = {name.decode() for name in staged if name}
expected_paths = set(changes) | {p.relative_to(ROOT).as_posix() for p in DEST.rglob('*') if p.is_file()}
assert staged == expected_paths
assert sources() == pins
for name, checksum in additional.items():
    assert identity(ROOT / name)['sha256'] == checksum
staged_manifest = {name: identity(ROOT / name) for name in sorted(staged)}
write_json(OUT / 'staged-manifest.json', staged_manifest)
message = OUT / 'commit-message.txt'
message.write_text('bench: align Unicode flag diagnostics with the admitted CLI contract\n\n'
                   'Preserve the existing native and original behavior while correcting the\n'
                   'stale --help Unicode scope assertion. Retain all 50 main methods, add\n'
                   'explicit original/native flag comparisons and split enum refusals, and\n'
                   'record the final 50 main plus 28 boundary tests and complete raw evidence.\n')
run('commit', ['git', '-c', 'core.hooksPath=.githooks', 'commit', '-F', str(message)], 180)
commit = run('commit-id', ['git', 'rev-parse', 'HEAD']).decode().strip()
assert run('parent-id', ['git', 'rev-parse', 'HEAD^']).decode().strip() == PARENT
tree = run('tree-id', ['git', 'rev-parse', 'HEAD^{tree}']).decode().strip()
assert run('author', ['git', 'show', '-s', '--format=%an%n%ae%n%cn%n%ce', 'HEAD']).decode().splitlines() == [
    'ProfHepta', '102159240+ProfHepta@users.noreply.github.com',
    'ProfHepta', '102159240+ProfHepta@users.noreply.github.com']
assert run('status-after-commit', ['git', 'status', '--porcelain']) == b''
run('postcommit-audit', ['bash', 'scripts/project-preflight.sh', '--audit'])
assert sources() == pins
for name, checksum in additional.items():
    assert identity(ROOT / name)['sha256'] == checksum
assert identity(common / 'config') == config_before
tree_entries = {}
for entry in run('committed-tree', ['git', 'ls-tree', '-rz', 'HEAD'], 60).split(b'\0'):
    if entry:
        info, path = entry.split(b'\t', 1)
        mode, kind, oid = info.decode().split()
        tree_entries[path.decode()] = (mode, kind, oid)
for name in set(pins) | set(additional) | staged:
    raw = (ROOT / name).read_bytes()
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    mode, kind, committed_oid = tree_entries[name]
    assert kind == 'blob' and committed_oid == oid, name
    assert (mode == '100755') == bool((ROOT / name).stat().st_mode & 0o111), name
    if name in staged_manifest:
        assert identity(ROOT / name) == staged_manifest[name]
changed = run('committed-names', ['git', 'diff-tree', '--no-commit-id', '--name-only', '-r', '-z', commit]).split(b'\0')
assert {name.decode() for name in changed if name} == staged
bundle = OUT / 'bench-unicode-scope-20261210.bundle'
run('bundle-create', ['git', 'bundle', 'create', str(bundle), BRANCH, '^' + PARENT], 300)
run('bundle-verify', ['git', 'bundle', 'verify', str(bundle)], 120)
assert run('bundle-heads', ['git', 'bundle', 'list-heads', str(bundle)]).decode().strip() == commit + ' ' + BRANCH
sealed = {
    'status': 'SEALED_NOT_PUSHED', 'commit': commit, 'parent': PARENT, 'tree': tree,
    'branch_ref': BRANCH, 'author': ['ProfHepta', '102159240+ProfHepta@users.noreply.github.com'],
    'bundle': str(bundle), 'bundle_bytes': identity(bundle)['bytes'],
    'bundle_sha256': identity(bundle)['sha256'], 'working_tree_clean': True,
    'staged_entries': len(staged), 'source_count': len(pins),
    'additional_bound_documents': len(additional), 'all_final_sources_match_execution': True,
    'all_tested_and_staged_inputs_match_committed_tree': True,
    'tested_code_sources': {name: identity(ROOT / name) for name in changes},
    'bench_main_tests': 50, 'project_boundary_tests': 28, 'actual_main_process_runs': 11517,
    'archive': archive, 'original_rust_tree': original_tree,
    'original_cargo_lock_sha256': publication['original_cargo_lock_sha256'],
    'shared_git_config_unchanged': True, 'exact_original_hook_executed_during_commit': True,
    'hosted_all_37': 'NOT_EXECUTED', 'whole_bench_99': 'NOT_EXECUTED',
    'whole_bench_native_qualified': False, 'production_activation': False, 'rust_retired': False,
    'snapshot_strict': 'FAIL',
    'strict_missing_controls': ['late-sqlite-failure', 'guarded-carrier-lifetimes', 'negative-source-integrity'],
}
write_json(OUT / 'sealed.json', sealed)
small = OUT / 'publication-readback.tar.xz'
retained = {p.name: p for p in OUT.iterdir() if p.is_file() and p != bundle and p != small}
with tarfile.open(small, 'w:xz', preset=6, dereference=True) as tf:
    for name, path in sorted(retained.items()):
        tf.add(path, arcname=name, recursive=False)
with tarfile.open(small, 'r:xz') as tf:
    assert set(tf.getnames()) == set(retained) and len(tf.getmembers()) == len(retained)
    for member in tf:
        assert member.isfile() and tf.extractfile(member).read() == retained[member.name].read_bytes()
print(json.dumps({'sealed': sealed, 'readback_archive': identity(small)}, sort_keys=True), flush=True)
