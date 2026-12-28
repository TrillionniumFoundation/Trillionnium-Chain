#!/usr/bin/env python3
"""Verify exact current public redaction projection, separately from historical PQ pins.

Additive diagnostic, not a substitute for check_pq_research_integration.py.
Never fetch/read the historical pinned evidence blobs. Read actual current bytes
only for the 208 declared projection paths intersecting the frozen PQ corpus.
All remaining projection paths are observed by frozen committed Git identity,
not by local byte validation. Historical and current-source qualification remain
HOLD even when this current projection integrity diagnostic passes.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from pq_source_reader import SourceReadError, read_regular

ROOT = Path(__file__).resolve().parents[2]
CORPUS = 'config/pon/pq-cross-branch-corpus-v1.json'
SUMMARY = 'docs/security/public-evidence-redaction-20261224-r004.json'
BATCH_PREFIX = 'docs/security/public-evidence-redaction-20261224-r004-batch-'
HEX40 = re.compile(r'[0-9a-f]{40}\Z')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')
ASSERTIONS = frozenset(('production_activation', 'independent_accepted',
    'native_pq_node_integrated', 'quantum_pon_hardness_qualified',
    'physical_rollback_resistant', 'hepta_final_use_integrated',
    'public_wan_accepted', 'allow_legacy_fallback'))
MAX_FILE = 4 * 1024 * 1024
MAX_TREE = 32 * 1024 * 1024


class ProjectionError(ValueError):
    pass


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ProjectionError(message)


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw: bytes) -> str:
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def ishex(value, pattern) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


def path_valid(value) -> bool:
    return (type(value) is str and bool(value) and '\\' not in value
            and '\x00' not in value and all(p not in ('', '.', '..')
                                         for p in value.split('/')))


@dataclass(frozen=True)
class Policy:
    corpus_blobs: frozenset[str]
    summary_blob: str
    public_roster_sha256: str
    historical_pin_count: int
    batch_count: int
    projection_count: int
    held_count: int
    subset_count: int
    projection_source_ref: str


# Exact main and reviewed merge-candidate manifest identities. Their historical
# evidence pins agree, while a limited set of other source pins differs. An
# unreviewed alternative manifest is not silently accepted by this checker.
_POLICY = Policy(
    frozenset(('b90978c1461d4f4ba2bedd750b12ded8718ead8b',
               '4e6380685b4a82a23f722425bbb7ee401c2b8093')),
    '39a96ca509420cb2c7dd1ed040d38b2d566ba441',
    '653dea47dfc5ed9e57ab91af02627070c870e0923ff99d6d6f8dd5be239f8112',
    2613, 34, 5000, 29, 208, '821b87f24c26478a6a29614a90dbbebe47647d22')


def strict_json(raw: bytes) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result

    def nonfinite(_):
        raise ProjectionError('nonfinite JSON constant')

    try:
        data = json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectionError('invalid JSON manifest') from exc
    require(type(data) is dict, 'manifest must be an object')
    return data


class GitTree:
    """Read committed tree metadata, never lazy-fetch any blob or old evidence."""
    def __init__(self, root: Path, expected_head: str, expected_tree: str):
        self.root = Path(root).absolute()
        require(self.root.resolve(strict=True) == self.root, 'aliased repository root')
        require(ishex(expected_head, HEX40) and ishex(expected_tree, HEX40),
                'full lowercase expected head and tree required')
        self.expected_head = expected_head
        self.expected_tree = expected_tree
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1',
                        GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0')
        self.verify_identity()
        self.entries = {}
        for record in self.git('ls-tree', '-r', '-z', '--full-tree', expected_head).split(b'\0'):
            if not record:
                continue
            try:
                meta, raw_path = record.split(b'\t', 1)
                mode, kind, oid = meta.decode('ascii').split()
                path = raw_path.decode('utf-8')
            except (UnicodeError, ValueError) as exc:
                raise ProjectionError('invalid committed tree record') from exc
            require(path_valid(path) and path not in self.entries and ishex(oid, HEX40),
                    'noncanonical or duplicate committed tree path')
            self.entries[path] = (mode, kind, oid)

    def git(self, *args: str) -> bytes:
        p = subprocess.run(['git', '--no-replace-objects', '-c', 'protocol.allow=never',
                            '-C', str(self.root), *args], env=self.env,
                           capture_output=True, timeout=45, check=False)
        require(p.returncode == 0 and len(p.stdout) <= MAX_TREE, 'Git metadata read failed or too large')
        return p.stdout

    def verify_identity(self):
        require(self.git('rev-parse', '--show-toplevel').decode().strip() == str(self.root),
                'repository root mismatch')
        require(self.git('rev-parse', 'HEAD').decode().strip() == self.expected_head,
                'actual HEAD differs from expected HEAD')
        require(self.git('rev-parse', 'HEAD^{tree}').decode().strip() == self.expected_tree,
                'actual tree differs from expected tree')

    def regular_entry(self, path: str):
        require(path_valid(path), 'unsafe path')
        entry = self.entries.get(path)
        require(entry is not None and entry[:2] in (('100644', 'blob'), ('100755', 'blob')),
                'missing/nonregular committed path: ' + path)
        return entry

    def read_current(self, path: str) -> bytes:
        entry = self.regular_entry(path)
        try:
            raw = read_regular(self.root, path, MAX_FILE)
        except SourceReadError as exc:
            raise ProjectionError(str(exc)) from exc
        require(git_blob(raw) == entry[2], 'current bytes differ from committed Git blob: ' + path)
        return raw


def inspect(root: Path, expected_head: str, expected_tree: str, *, _policy=_POLICY) -> dict:
    """Production CLI uses fixed _POLICY; private override supports finite fixture tests."""
    g = GitTree(root, expected_head, expected_tree)
    require(g.regular_entry(CORPUS)[2] in _policy.corpus_blobs,
            'unreviewed historical corpus manifest identity')
    require(g.regular_entry(SUMMARY)[2] == _policy.summary_blob,
            'unreviewed public projection summary identity')
    corpus = strict_json(g.read_current(CORPUS))
    summary = strict_json(g.read_current(SUMMARY))
    require(corpus.get('schema') == 'trnm-pq-cross-branch-corpus-v1'
            and corpus.get('status') == 'research-only-hold-no-go'
            and corpus.get('parent_profile') == 'pon-nakamoto-v1', 'historical HOLD contract')
    assertions = corpus.get('assertions')
    require(type(assertions) is dict and set(assertions) == ASSERTIONS
            and all(v is False for v in assertions.values()), 'historical assertion promotion')
    pins = corpus.get('pinned_blobs')
    required = corpus.get('required_paths')
    require(type(pins) is dict and len(pins) == _policy.historical_pin_count
            and all(path_valid(p) and ishex(v, HEX40) for p,v in pins.items()), 'historical pin roster')
    require(type(required) is list and len(required) > 0
            and all(path_valid(p) and p in pins for p in required)
            and len(required) == len(set(required)), 'historical required-path roster')
    require(summary.get('schema') == 'public-evidence-redaction.v2.summary'
            and summary.get('source_ref') == _policy.projection_source_ref
            and ishex(summary.get('source_original_bundle_sha256'), HEX64)
            and type(summary.get('total_redacted_paths')) is int
            and summary['total_redacted_paths'] == _policy.projection_count,
            'projection summary contract')
    held = summary.get('held_exact_validation_paths')
    require(type(held) is list and len(held) == _policy.held_count
            and all(path_valid(p) for p in held) and len(set(held)) == len(held), 'held roster')
    batches = summary.get('batches')
    require(type(batches) is list and len(batches) == _policy.batch_count, 'batch roster')
    rows = {}
    manifests = []
    for number, record in enumerate(batches, 1):
        path = f'{BATCH_PREFIX}{number:03d}.json'
        require(type(record) is dict and set(record) == {'path','blob','paths'}
                and record['path'] == path and ishex(record['blob'], HEX40)
                and type(record['paths']) is int and record['paths'] > 0,
                'batch descriptor contract')
        require(g.regular_entry(path)[2] == record['blob'], 'batch committed identity mismatch')
        data = strict_json(g.read_current(path))
        require(data.get('schema') == 'public-evidence-redaction.v2'
                and data.get('source_ref') == _policy.projection_source_ref
                and data.get('source_backup_sha256') == summary['source_original_bundle_sha256']
                and type(data.get('batch')) is int and data['batch'] == number
                and type(data.get('held_active_exact_paths')) is int
                and data['held_active_exact_paths'] == _policy.held_count, 'batch provenance contract')
        items = data.get('paths')
        require(type(items) is list and len(items) == record['paths'], 'batch count mismatch')
        for row in items:
            require(type(row) is dict and set(row) == {'path','source_sha256','redacted_sha256','redactions'},
                    'projection row fields')
            p = row['path']
            require(path_valid(p) and p.startswith(('evidence/','formal/')) and p not in rows
                    and ishex(row['source_sha256'], HEX64) and ishex(row['redacted_sha256'], HEX64)
                    and type(row['redactions']) is int and row['redactions'] > 0
                    and row['source_sha256'] != row['redacted_sha256'], 'duplicate or invalid projection row')
            rows[p] = row
        manifests.append([path, record['blob'], record['paths']])
    require(len(rows) == _policy.projection_count and not set(held) & set(rows),
            'projection/held roster overlap or count mismatch')
    # Held paths are checked only for current committed regular-file presence.
    # Their contents and historical exact-validation claims are never read.
    for path in held:
        g.regular_entry(path)
    metadata = [[p,*g.regular_entry(p)] for p in sorted(rows)]
    require(sha256(canonical(metadata)) == _policy.public_roster_sha256,
            'current committed public projection roster drift')
    selected = sorted(set(rows) & set(pins))
    require(len(selected) == _policy.subset_count and all(p.startswith('evidence/') for p in selected),
            'unexpected historical/public intersection')
    # Only this selected set may have payload bytes opened. The historical
    # blobs, nonselected projections and changed current sources are not read.
    observations = []
    for path in selected:
        current = g.regular_entry(path)[2]
        require(current != pins[path], 'historical original restored or identity ambiguous')
        raw = g.read_current(path)
        digest = sha256(raw)
        require(digest == rows[path]['redacted_sha256'], 'public projection digest mismatch: ' + path)
        observations.append([path, pins[path], current, digest])
    nonprojection = []
    for path, old in sorted(pins.items()):
        if path in rows:
            continue
        entry = g.entries.get(path)
        oid = entry[2] if entry and entry[:2] in (('100644','blob'),('100755','blob')) else None
        if oid != old:
            nonprojection.append([path, old, oid])
    g.verify_identity()
    return {
        'schema': 'trnm-current-public-projection-diagnostic-v1',
        'status': 'PASS_CURRENT_PUBLIC_PROJECTION_INTEGRITY_ONLY',
        'tested_commit': expected_head, 'tested_tree': expected_tree,
        'historical_corpus_manifest_blob': g.regular_entry(CORPUS)[2],
        'projection_summary_blob': g.regular_entry(SUMMARY)[2],
        'historical_status': 'HOLD_ORIGINAL_BYTES_NOT_REQUALIFIED',
        'historical_original_bytes_verified': False,
        'historical_corpus_qualified': False,
        'current_source_requalified': False,
        'native_execution_qualified': False,
        'production_activation': False,
        'whole_chain_pq_qualified': False,
        'historical_pin_count': len(pins),
        'public_projection_manifest_count': len(manifests),
        'public_projection_manifest_ledger_sha256': sha256(canonical(manifests)),
        'public_projection_committed_metadata_count': len(metadata),
        'public_projection_committed_metadata_sha256': sha256(canonical(metadata)),
        'public_projection_actual_bytes_verified_count': len(observations),
        'public_projection_actual_bytes_ledger_sha256': sha256(canonical(observations)),
        'all_public_projection_bytes_verified': len(observations) == len(metadata),
        'held_exact_validation_path_count': len(held),
        'held_exact_validation_bytes_verified': False,
        'nonprojection_historical_pin_mismatch_count': len(nonprojection),
        'nonprojection_historical_pin_mismatch_metadata_sha256': sha256(canonical(nonprojection)),
        'historical_original_blob_fetch_or_read_attempted': False,
        'full_worktree_bytes_verified': False,
        'note': 'Current public projection integrity only; neither the original PQ source/evidence checker nor any historical, native, source, or production qualification is replaced.',
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--expected-tree', required=True)
    args = parser.parse_args()
    try:
        result = inspect(args.root, args.expected_head, args.expected_tree)
    except (ProjectionError, OSError, subprocess.SubprocessError, UnicodeError) as exc:
        print(json.dumps({'schema':'trnm-current-public-projection-diagnostic-v1',
                          'status':'REFUSE','historical_corpus_qualified':False,
                          'current_source_requalified':False,'production_activation':False,
                          'reason':str(exc)},sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
