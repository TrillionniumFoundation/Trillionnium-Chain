#!/usr/bin/env python3
"""Inventory declared RISC Zero packages without loading a proof backend.

The existing w1_upstream_security owner decides selected-profile eligibility.
This complementary reader discovers Cargo sources outside its fixed roster.
Path labels describe source locations, not runtime dependency reachability.
Version observations neither authenticate installed code nor approve migration.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tomllib

from pq_source_reader import SourceReadError, read_regular
import w1_upstream_security as upstream


SCHEMA = 'trnm-risc0-advisory-inventory-v1'
MAX_BYTES = 2 * 1024 * 1024
MAX_FILES = 4096
MAX_TOTAL_BYTES = 32 * 1024 * 1024
REQUIRED = ('trillionnium/Cargo.lock', 'trillionnium/Cargo.toml')
DEPENDENCY_TABLES = {'dependencies', 'dev-dependencies', 'build-dependencies'}
HISTORICAL = 'historical_or_fixture_source_location'


class InventoryError(ValueError):
    """Incomplete or inconsistent local declaration evidence."""


def require(condition, message):
    if not condition:
        raise InventoryError(message)


def source_scope(path):
    parts = Path(path).parts
    if (any(part in {'evidence', 'qualification', 'fixtures', 'source_inputs'}
            for part in parts) or parts[-1] not in {'Cargo.lock', 'Cargo.toml'}):
        return HISTORICAL
    if parts[0] == 'trillionnium':
        return 'native_workspace_source_location'
    if parts[0] == 'formal':
        return 'formal_research_source_location'
    return 'other_source_location'


def discover(root):
    # No hooks, build, network, credential reads, or verifier execution. Include
    # untracked nonignored Cargo sources so new local work is not silently lost.
    result = subprocess.run(
        ['git', '-c', 'core.fsmonitor=false', '-C', str(root), 'ls-files', '-z',
         '--cached', '--others', '--exclude-standard', '--', '*Cargo.lock', '*Cargo.toml'],
        check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
    )
    require(result.returncode == 0, 'cannot enumerate Git Cargo sources')
    try:
        names = result.stdout.decode('utf-8').split('\0')
    except UnicodeDecodeError as error:
        raise InventoryError('non-UTF-8 source path') from error
    paths = sorted(set(filter(None, names)) | set(REQUIRED))
    require(0 < len(paths) <= MAX_FILES, 'unsupported source roster size')
    for path in paths:
        require(not path.startswith('/') and '\\' not in path
                and len(path) <= 4096
                and all(part not in {'', '.', '..'} for part in path.split('/')),
                'unsafe source path')
    return paths


def manifest_dependencies(value, table=()):
    """Record ordinary, workspace, target-specific and renamed declarations."""
    rows = []
    if type(value) is not dict:
        return rows
    for key, item in value.items():
        if key in DEPENDENCY_TABLES and type(item) is dict:
            for alias, declaration in item.items():
                package = (declaration.get('package', alias)
                           if type(declaration) is dict else alias)
                if package not in upstream.PATCH_RELEASE:
                    continue
                require(type(declaration) in {str, dict},
                        'unsupported RISC Zero dependency declaration')
                detail = declaration if type(declaration) is dict else {'version': declaration}
                rows.append({
                    'table': '.'.join((*table, key)), 'alias': alias, 'package': package,
                    'requested_version': detail.get('version'),
                    'workspace_inherited': detail.get('workspace') is True,
                    'path': detail.get('path'), 'git': detail.get('git'),
                    'optional': detail.get('optional') is True,
                    'resolved_version_inferred': False,
                })
        elif type(item) is dict:
            rows.extend(manifest_dependencies(item, (*table, key)))
    return rows


def locked_packages(value):
    require('version' not in value or (type(value['version']) is int and 1 <= value['version'] <= 4),
            'unsupported Cargo lock format')
    packages = value.get('package', [])
    require(type(packages) is list and all(type(row) is dict for row in packages),
            'malformed Cargo package list')
    selected = []
    identities = set()
    for package in packages:
        name = package.get('name')
        require(type(name) is str and bool(name)
                and type(package.get('version')) is str and bool(package['version']),
                'malformed locked package identity')
        if name not in upstream.PATCH_RELEASE:
            continue
        identity = (name, package['version'], package.get('source'))
        require(identity not in identities, 'duplicate locked package identity')
        identities.add(identity)
        row = upstream.package_status(name, package)
        row['basis'] = ('published_advisory_version_range'
                        if row['advisory_ids'] else 'published_repair_release_family')
        selected.append(row)
    return selected


def unresolved_declarations(files):
    """Catch manifest-only additions without pretending to run Cargo resolution."""
    by_path = {row['path']: row for row in files}
    unresolved = []
    for row in files:
        if row['source_scope'] == HISTORICAL:
            continue
        for declaration in row.get('manifest_dependencies', []):
            # Unusual workspace layouts need Cargo review. A nearby lock is
            # a conservative declaration check, not resolved dependency proof.
            parent = Path(row['path']).parent
            candidates = [str(folder / 'Cargo.lock') for folder in (parent, *parent.parents)]
            lock = next((by_path[path] for path in candidates if path in by_path), None)
            packages = ([] if lock is None else [package for package in lock.get('locked_packages', [])
                        if package['name'] == declaration['package']])
            requested = declaration['requested_version']
            exact = (requested[1:] if type(requested) is str and requested.startswith('=') else None)
            if not packages or (exact is not None
                                and not any(package['locked_version'] == exact for package in packages)):
                unresolved.append({'path': row['path'], 'declaration': declaration,
                                   'nearest_declared_lock': None if lock is None else lock['path'],
                                   'reason': 'declared dependency has no matching nearby locked identity'})
    return unresolved


def inspect(root):
    root = Path(root).absolute()
    paths = discover(root)
    observations = {}
    files = []
    total = 0
    for path in paths:
        row = {'path': path, 'source_scope': source_scope(path)}
        try:
            raw = read_regular(root, path, MAX_BYTES)
            observations[path] = raw
            total += len(raw)
            require(total <= MAX_TOTAL_BYTES, 'source byte budget exceeded')
            row.update({'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
            value = tomllib.loads(raw.decode('utf-8'))
            if path.endswith('Cargo.lock'):
                row['locked_packages'] = locked_packages(value)
            else:
                row['manifest_dependencies'] = manifest_dependencies(value)
            row['read_status'] = 'READ'
        except (SourceReadError, UnicodeError, tomllib.TOMLDecodeError,
                InventoryError, TypeError) as error:
            row.update({'read_status': 'UNAVAILABLE_OR_INVALID', 'reason': str(error)})
        files.append(row)
        require(total <= MAX_TOTAL_BYTES, 'source byte budget exceeded')

    require(discover(root) == paths, 'Cargo source roster changed during inventory')
    for path, before in observations.items():
        require(read_regular(root, path, len(before)) == before,
                'Cargo source changed during inventory: ' + path)

    affected = []
    unreviewed = []
    for row in files:
        for package in row.get('locked_packages', []):
            item = {'path': row['path'], 'source_scope': row['source_scope'], **package}
            if package['assessment'] == 'KNOWN_AFFECTED_UPSTREAM_RELEASE':
                affected.append(item)
            elif package['assessment'].startswith('UNREVIEWED_'):
                unreviewed.append(item)
    active_affected = [row for row in affected if row['source_scope'] != HISTORICAL]
    active_unreviewed = [row for row in unreviewed if row['source_scope'] != HISTORICAL]
    unavailable = [row for row in files if row['read_status'] != 'READ']
    active_unavailable = [row for row in unavailable if row['source_scope'] != HISTORICAL]
    unresolved = unresolved_declarations(files)
    status = ('KNOWN_AFFECTED_ACTIVE_DECLARATIONS' if active_affected
              else 'INCOMPLETE_OR_UNREVIEWED_ACTIVE_DECLARATIONS'
              if active_unreviewed or active_unavailable or unresolved
              else 'NO_KNOWN_AFFECTED_ACTIVE_DECLARATIONS')
    roster = json.dumps(paths, ensure_ascii=True, separators=(',', ':')).encode()
    return {
        'schema': SCHEMA, 'status': status,
        'policy_scope': 'reviewed-2026-11-10-risc0-release-and-two-advisories-only',
        'release': upstream.RELEASE,
        'advisories': upstream.ADVISORIES,
        'reviewed_package_names': sorted(upstream.PATCH_RELEASE),
        'roster_sha256': hashlib.sha256(roster).hexdigest(),
        'source_count': len(files), 'read_source_count': len(observations),
        'inventory_complete': not unavailable,
        'active_source_inventory_complete': not active_unavailable,
        'read_source_bytes_equal_after_scan': True,
        'files': files,
        'known_affected_locked_entries': affected,
        'active_known_affected_locked_entries': active_affected,
        'active_unreviewed_locked_entries': active_unreviewed,
        'unavailable_or_invalid_sources': unavailable,
        'active_unavailable_or_invalid_sources': active_unavailable,
        'unresolved_active_manifest_declarations': unresolved,
        'dependency_review_clear': not (active_affected or active_unreviewed or active_unavailable or unresolved),
        'scope_labels_are_path_based': True,
        'cargo_resolution_executed': False,
        'runtime_dependency_reachability_verified': False,
        'installed_package_bytes_verified': False,
        'actual_w1_exploit_reproduced': False,
        'groth16_use_inferred_from_lock_presence': False,
        'current_proof_eligibility_owner': 'scripts/ci/w1_upstream_security.py',
        'current_proof_use_eligible': False,
        'migration_approved': False,
        'whole_chain_pq_qualified': False,
        'production_activation': False,
        'limitations': [
            'Git tracked and untracked nonignored *Cargo.lock/*Cargo.toml declarations only; not a live advisory feed.',
            'Historical, fixture and research labels describe paths; they do not prove runtime isolation.',
            'No known affected declaration is not a safe-build, proof-qualification or migration verdict.',
            'Ignored files, vendored bytes, generated circuits and installed prover/toolchain versions are not authenticated.',
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--require-no-known-affected', action='store_true',
                        help='Refuse affected, unavailable or unreviewed active declarations; grants no proof authority.')
    parser.add_argument('--require-current', action='store_true',
                        help='Also invoke the existing selected-profile current-use owner; no new approval path.')
    args = parser.parse_args(argv)
    try:
        report = inspect(args.root)
        print(json.dumps(report, sort_keys=True, allow_nan=False))
        if args.require_no_known_affected:
            require(report['dependency_review_clear'], 'active declaration review is blocked')
        if args.require_current:
            upstream.require_current(upstream.inspect(args.root))
    except (InventoryError, SourceReadError, upstream.UpstreamSecurityError,
            OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.SubprocessError) as error:
        print(json.dumps({'schema': SCHEMA, 'status': 'REFUSE', 'reason': str(error),
                          'current_proof_use_eligible': False, 'migration_approved': False,
                          'whole_chain_pq_qualified': False}, sort_keys=True), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
