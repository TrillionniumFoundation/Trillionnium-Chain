#!/usr/bin/env python3
"""V6 baseline routing owner; unchanged V5/V4 inverses are comparison-only.
The original V5 verify_current is not run or relabelled successful on V6 bytes.
Current files pass this new owner's full hashes before any predecessor view.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import stat
from types import ModuleType
import w1_qrom_closure_current_controls_v6 as controls

PROFILE = 'config/pon/w1-qrom-closure-current-migration-v6.json'
PROFILE_SHA256 = '05e619d3815a0dd8c63e6c67435c3bbbdb60786df35cb231cc52844853a913d2'
WORKFLOW = '.github/workflows/pon-w1-qrom-closure.yml'
CURRENT_WORKFLOW_SHA256 = '22faf88307f06ce78eed79d218065a48a949832c0fb2a1155332b123b09369cc'
PREVIOUS_WORKFLOW_SHA256 = '9d5dad298054e67621cef7fca8c20493c8ebf97f82a285f32e6d78d7fbdd492b'
HISTORICAL_WORKFLOW_SHA256 = '6e101deb0b31ea1d0b79fcffd3133fbcb0f30efb38edd79a623ed012bbf77921'
PREVIOUS_MODULE = 'scripts/ci/w1_qrom_closure_current_migration_v5.py'
PREVIOUS_MODULE_SHA256 = '18427dcbd60b3aff7ca57f8d3256e6ccf523296e7004a03f75d08a1a21e45127'
PREVIOUS_PROFILE = 'config/pon/w1-qrom-closure-current-migration-v5.json'
PREVIOUS_PROFILE_SHA256 = '55e3ca3222560aba965f378743a0139f3725cf9c12e53af5f0f21bd521f80c72'
TRANSITIONS = [{'before': '      - scripts/project-preflight.sh\n', 'after': '      - scripts/project-preflight.sh\n      - scripts/refresh_distributed_source_inventory.py\n', 'count': 1}, {'before': 'name: PoN W1 QROM closure observations (current V5)', 'after': 'name: PoN W1 QROM closure observations (current V6)', 'count': 1}, {'before': 'name: W1 QROM current V5 closure', 'after': 'name: W1 QROM current V6 closure', 'count': 1}, {'before': 'W1_CLOSURE_ROSTER_SHA256: de1e6dc4c6071335b3d3a2445fbce74033440526ee4998bb17598bbe74b3a116', 'after': 'W1_CLOSURE_ROSTER_SHA256: 1c8d88ae172ffe90e12f8db230d5507c39393bdd9000daa884a37b1c5c1d4219', 'count': 1}, {'before': 'Current V5 routing over the one-lock V4 lifetime source observation, actual V1/V2/V3 refusals and the same complete 115-name roster only;', 'after': 'Current V6 baseline-to-existing-provider-V4 routing, unchanged lifetime V4, actual V1/V2/V3 refusals and complete 115-test lineage (84 unchanged IDs and 31 versioned closure IDs) only;', 'count': 1}, {'before': 'Check explicit current V5 routing and complete predecessor mapping', 'after': 'Check explicit current V6 routing and complete predecessor mapping', 'count': 1}, {'before': 'test_w1_qrom_closure_current_migration_v5.py', 'after': 'test_w1_qrom_closure_current_migration_v6.py', 'count': 1}, {'before': 'python3 scripts/ci/w1_qrom_closure_current_controls_v5.py', 'after': 'python3 scripts/ci/w1_qrom_closure_current_controls_v6.py', 'count': 2}, {'before': 'import w1_qrom_closure_current_controls_v5 as controls', 'after': 'import w1_qrom_closure_current_controls_v6 as controls', 'count': 4}, {'before': 'TRNM-W1-QROM-CLOSURE-CURRENT-CI5', 'after': 'TRNM-W1-QROM-CLOSURE-CURRENT-CI6', 'count': 1}, {'before': 'name: w1-qrom-current-closure-v5-', 'after': 'name: w1-qrom-current-closure-v6-', 'count': 1}]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(root, relative, limit=2 * 1024 * 1024):
    root = Path(root).absolute()
    path = root / relative
    controls.require(root.resolve(strict=True) == root and path.resolve(strict=True) == path,
                     'source alias is not an accepted observation input')
    before = path.lstat()
    controls.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                     and before.st_size <= limit, 'source type or size differs')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    after = path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    controls.require(len(raw) <= limit and fields(before) == fields(after), 'source changed during read')
    return raw


def predecessor_caller(raw, row):
    controls.require(sha(raw) == row['after_sha256'], 'current caller differs: ' + row['path'])
    text = raw.decode('utf-8')
    for change in reversed(row['replacements']):
        controls.require(text.count(change['after']) == change['count'], 'ambiguous caller transition')
        text = text.replace(change['after'], change['before'])
    previous = text.encode()
    controls.require(sha(previous) == row['before_sha256'], 'unreviewed caller change: ' + row['path'])
    return previous


def previous_module():
    root = Path(__file__).absolute().parents[2]
    data = read_regular(root, PREVIOUS_MODULE)
    controls.require(sha(data) == PREVIOUS_MODULE_SHA256, 'previous migration owner changed')
    module = ModuleType('_closure_v6_previous_v5')
    module.__file__ = str(root / PREVIOUS_MODULE)
    exec(compile(data, module.__file__, 'exec'), module.__dict__)
    return module


def version5_view(raw):
    controls.require(type(raw) is bytes and len(raw) <= 256 * 1024
        and sha(raw) == CURRENT_WORKFLOW_SHA256, 'unreviewed current workflow')
    text = raw.decode('utf-8')
    for row in reversed(TRANSITIONS):
        controls.require(text.count(row['after']) == row['count'], 'ambiguous current workflow transition')
        text = text.replace(row['after'], row['before'])
    previous = text.encode()
    controls.require(sha(previous) == PREVIOUS_WORKFLOW_SHA256, 'version5 workflow differs')
    return previous


def version4_view(raw):
    return previous_module().version4_view(version5_view(raw))


def version3_view(raw):
    return previous_module().version3_view(version5_view(raw))


def historical_view(raw):
    return previous_module().historical_view(version5_view(raw))


def verify_current(root):
    raw = read_regular(root, PROFILE)
    controls.require(sha(raw) == PROFILE_SHA256, 'unreviewed migration profile')
    profile = controls.strict_json(raw)
    controls.require(profile['schema'] == 'TRNM-W1-QROM-CLOSURE-CURRENT-MIGRATION6'
        and profile['previous_required_tests'] == profile['current_required_tests'] == 115
        and profile['unchanged_tests'] == 84
        and profile['versioned_closure_tests'] == 31
        and profile['versioned_lifetime_tests'] == 0
        and profile['version5_pins_rewritten'] is False
        and controls.same_scope(profile['qualification']), 'migration scope differs')
    historical_view(read_regular(root, WORKFLOW, 256 * 1024))
    for path, digest in {**profile['preserved_files'], **profile['current_source_files']}.items():
        controls.require(sha(read_regular(root, path)) == digest,
                         'historical or selected source owner changed: ' + path)
    previous_raw = read_regular(root, PREVIOUS_PROFILE)
    controls.require(sha(previous_raw) == PREVIOUS_PROFILE_SHA256, 'previous migration profile changed')
    previous_profile = controls.strict_json(previous_raw)
    previous = previous_module()
    previous_rows = {r['path']: r for r in previous_profile['baseline_callers']}
    # Preserve the complete original V5 caller-comparison chain, including the
    # V4 additional retained-research caller. No original verify_current passes.
    ancestor_raw = read_regular(root, previous.PREVIOUS_PROFILE)
    controls.require(sha(ancestor_raw) == previous.PREVIOUS_PROFILE_SHA256,
                     'inherited V4 migration profile changed')
    ancestor_profile = controls.strict_json(ancestor_raw)
    ancestor = previous.previous_module()
    ancestor_rows = {r['path']: r for r in ancestor_profile['baseline_callers']}
    controls.require(profile['inherited_v4_additional_callers']
                     == [r['path'] for r in ancestor_profile['additional_callers']],
                     'inherited additional caller roster changed')
    for row in profile['baseline_callers']:
        old = predecessor_caller(read_regular(root, row['path']), row)
        older = previous.predecessor_caller(old, previous_rows[row['path']])
        ancestor.predecessor_caller(older, ancestor_rows[row['path']])
    for row in previous_profile['additional_callers']:
        previous.predecessor_caller(read_regular(root, row['path']), row)
    for row in ancestor_profile['additional_callers']:
        ancestor.predecessor_caller(read_regular(root, row['path']), row)
    roster = controls.load_roster(root, profile['current_roster_sha256'])
    controls.require(roster['expected_tests'] == 115, 'current named roster differs')
    return profile, roster
