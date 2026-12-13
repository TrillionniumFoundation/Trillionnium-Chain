"""Explicit reviewed V3 source identity delta; never update frozen proof inputs."""
from pathlib import Path
import ast
import hashlib
import json
import re
import subprocess

ROOT = Path('/workspace/scratch/a04fb8dfc74f/chain-integration')
OUT = Path('/workspace/scratch/a04fb8dfc74f/audit/pq/phase5_current_correspondence.json')
V3 = json.loads(Path('/workspace/scratch/a04fb8dfc74f/audit/storage/phase5/source-final.json').read_text())
NEW_PATHS = {
    'docs/development/specs/pon/CELL_BEP52_RELEASE_CONTENT_V3.md',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3/tests.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3/tests/controls.rs',
}
REVIEWED = set(V3['changed_files']) | {
    'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
    'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
    'config/pon/hash-use-contract-v1.json',
    'scripts/ci/hash_use_contract.py',
    'config/pon/pq128-source-correspondence-current-v2.json',
    'scripts/ci/pq_lifetime_current_v2.py',
    'config/pon/pq128-lifetime-composition-current-v3.json',
    'scripts/ci/pq_lifetime_composition.py',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def write_json(path, value, sort=False):
    path.write_text(json.dumps(value, indent=2, sort_keys=sort, ensure_ascii=False) + '\n')


def replace_constant(path, name, value):
    raw = path.read_text()
    raw, count = re.subn(rf'^{name} = "[0-9a-f]{{64}}"$',
                         f'{name} = "{value}"', raw, flags=re.MULTILINE)
    assert count == 1, (path, name)
    path.write_text(raw)


assert not OUT.exists(), 'original source-review receipt already exists'
map_path = ROOT / 'config/pon/pq128-source-correspondence-current-v2.json'
current = json.loads(map_path.read_text())
old_map_sha = sha(map_path.read_bytes())
old_snapshot = current['current_source_snapshot_sha256']
qualification = canonical(current['qualification'])
changed_current = []
permitted_current = {
    'trillionnium/crates/trnm-data-availability/src/cell.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/version_content.rs',
}
for path, expected in current['current_source_files_sha256'].items():
    observed = sha((ROOT / path).read_bytes())
    if observed != expected:
        assert path in permitted_current, ('unreviewed current lifetime source', path)
        current['current_source_files_sha256'][path] = observed
        changed_current.append({'path': path, 'before': expected, 'after': observed})
assert {row['path'] for row in changed_current} == permitted_current
current['current_source_snapshot_sha256'] = sha(canonical(current['current_source_files_sha256']))
assert canonical(current['qualification']) == qualification
write_json(map_path, current)
new_map_sha = sha(map_path.read_bytes())
new_snapshot = current['current_source_snapshot_sha256']
replace_constant(ROOT / 'scripts/ci/pq_lifetime_current_v2.py', 'EXPECTED_MAP_SHA256', new_map_sha)
replace_constant(ROOT / 'scripts/ci/pq_lifetime_current_v2.py', 'EXPECTED_CURRENT_FILES_SHA256', new_snapshot)
old_correspondence = {
    'path': 'config/pon/pq128-source-correspondence-current-v2.json',
    'sha256': old_map_sha, 'source_snapshot_sha256': old_snapshot,
}
new_correspondence = {
    **old_correspondence, 'sha256': new_map_sha, 'source_snapshot_sha256': new_snapshot,
}
composition_path = ROOT / 'config/pon/pq128-lifetime-composition-current-v3.json'
composition = json.loads(composition_path.read_text())
assert composition['current_lifetime_correspondence'] == old_correspondence
other = canonical({k: v for k, v in composition.items() if k != 'current_lifetime_correspondence'})
composition['current_lifetime_correspondence'] = new_correspondence
assert canonical({k: v for k, v in composition.items() if k != 'current_lifetime_correspondence'}) == other
write_json(composition_path, composition)
path = ROOT / 'scripts/ci/pq_lifetime_composition.py'
raw = path.read_text()
match = re.search(r'^CURRENT_CORRESPONDENCE = (.*)$', raw, flags=re.MULTILINE)
assert match and ast.literal_eval(match[1]) == old_correspondence
path.write_text(raw[:match.start()] + 'CURRENT_CORRESPONDENCE = ' + repr(new_correspondence) + raw[match.end():])

# The added public exports do not alter the old nineteen hash-use semantics.
# New V3 implementations are separately scoped; this is not full callgraph coverage.
hash_path = ROOT / 'config/pon/hash-use-contract-v1.json'
hash_use = json.loads(hash_path.read_text())
hash_semantics = canonical({k: v for k, v in hash_use.items() if k != 'source_files'})
hash_changes = []
for path, row in hash_use['source_files'].items():
    raw = (ROOT / path).read_bytes()
    actual = {'bytes': len(raw), 'sha256': sha(raw)}
    if actual != row:
        assert path == 'trillionnium/crates/trnm-data-availability/src/cell.rs', path
        hash_changes.append({'path': path, 'before': row, 'after': actual})
        hash_use['source_files'][path] = actual
assert len(hash_changes) == 1
assert hash_semantics == canonical({k: v for k, v in hash_use.items() if k != 'source_files'})
assert sha(hash_semantics) == '29189f8e96a255472577479d46204b2b403a1f8e27806da6aa616e417ced0b5b'
write_json(hash_path, hash_use)
replace_constant(ROOT / 'scripts/ci/hash_use_contract.py', 'REVIEWED_SOURCE_MAP_SHA256',
                 sha(canonical(hash_use['source_files'])))

corpus_path = ROOT / 'config/pon/pq-corpus-current-source-v2.json'
before = corpus_path.read_bytes()
corpus = json.loads(before)
frozen_inputs = dict(corpus['frozen_inputs_sha256'])
for path, expected in frozen_inputs.items():
    assert sha((ROOT / path).read_bytes()) == expected, path
frozen = json.loads((ROOT / 'config/pon/pq-cross-branch-corpus-v1.json').read_text())['pinned_blobs']
assert len(frozen) == 2613
assert NEW_PATHS.isdisjoint(frozen)
assert NEW_PATHS.isdisjoint(corpus['additions'])
qualification = canonical(corpus['qualification'])
changes = []
for path in sorted(REVIEWED):
    raw = (ROOT / path).read_bytes()
    row = {'current_git_blob': blob(raw), 'current_sha256': sha(raw)}
    if path in frozen:
        assert row['current_git_blob'] != frozen[path], ('unmodified reviewed path', path)
        previous = corpus['replacements'].get(path)
        corpus['replacements'][path] = {'frozen_git_blob': frozen[path], **row}
    else:
        assert path in corpus['additions'] or path in NEW_PATHS, ('unreviewed new path', path)
        previous = corpus['additions'].get(path)
        corpus['additions'][path] = row
    changes.append({'path': path, 'before': previous, 'after': row})
merged = dict(frozen)
for group in ('replacements', 'additions'):
    for path, row in corpus[group].items():
        merged[path] = row['current_git_blob']
assert len(merged) == 2676
for path, expected in merged.items():
    assert blob((ROOT / path).read_bytes()) == expected, ('unreviewed source drift', path)
corpus['current_git_blob_map_sha256'] = sha(canonical(merged))
assert canonical(corpus['qualification']) == qualification
write_json(corpus_path, corpus, sort=True)
reader = ROOT / 'scripts/ci/pq_corpus_current_v2.py'
replace_constant(reader, 'EXPECTED_MAP_SHA256', sha(corpus_path.read_bytes()))
replace_constant(reader, 'EXPECTED_CURRENT_BLOBS_SHA256', corpus['current_git_blob_map_sha256'])
raw = reader.read_text()
for name, key in [('EXPECTED_REPLACEMENT_PATHS', 'replacements'), ('EXPECTED_ADDED_PATHS', 'additions')]:
    value = name + ' = frozenset((\n' + ''.join(f'    "{path}",\n' for path in sorted(corpus[key])) + '))'
    raw, count = re.subn(name + r' = frozenset\(\(\n.*?\n\)\)', lambda _: value, raw, flags=re.DOTALL)
    assert count == 1
reader.write_text(raw)
for path, expected in frozen_inputs.items():
    assert sha((ROOT / path).read_bytes()) == expected, path
receipt = {
    'scope': 'explicit reviewed complete-content V3 and generated inventory deltas',
    'base_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
    'current_lifetime_changed_pins': changed_current,
    'hash_use_source_changes': hash_changes,
    'hash_use_nineteen_use_semantics_unchanged': True,
    'new_v3_api_hash_uses_not_qualified_by_old_semantics': True,
    'before_current_map_sha256': old_map_sha, 'after_current_map_sha256': new_map_sha,
    'before_corpus_map_sha256': sha(before), 'after_corpus_map_sha256': sha(corpus_path.read_bytes()),
    'current_blob_map_sha256': corpus['current_git_blob_map_sha256'],
    'current_declared_paths': len(merged), 'replacement_count': len(corpus['replacements']),
    'addition_count': len(corpus['additions']), 'new_paths': sorted(NEW_PATHS),
    'frozen_input_bytes_unchanged': True, 'all_qualification_values_unchanged': True,
    'combined_native_execution': 'NOT_RUN_AT_CORRESPONDENCE_REVIEW',
    'reviewed_changes': changes,
}
write_json(OUT, receipt, sort=True)
print(json.dumps({k: v for k, v in receipt.items() if k != 'reviewed_changes'}, sort_keys=True))
