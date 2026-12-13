#!/usr/bin/env python3
"""V5 current source routing; frozen V4 inverses are comparison-only views."""
from __future__ import annotations
import hashlib
from pathlib import Path
import stat
from types import ModuleType
import w1_qrom_closure_current_controls_v5 as controls

PROFILE = 'config/pon/w1-qrom-closure-current-migration-v5.json'
PROFILE_SHA256 = '55e3ca3222560aba965f378743a0139f3725cf9c12e53af5f0f21bd521f80c72'
WORKFLOW = '.github/workflows/pon-w1-qrom-closure.yml'
CURRENT_WORKFLOW_SHA256 = '9d5dad298054e67621cef7fca8c20493c8ebf97f82a285f32e6d78d7fbdd492b'
PREVIOUS_WORKFLOW_SHA256 = '2d9a3e99e20d9bde4ac30e1c0e5172c5f77cae4028cbc00ea25b9f5dbebb0da3'
HISTORICAL_WORKFLOW_SHA256 = '6e101deb0b31ea1d0b79fcffd3133fbcb0f30efb38edd79a623ed012bbf77921'
PREVIOUS_MODULE = 'scripts/ci/w1_qrom_closure_current_migration_v4.py'
PREVIOUS_MODULE_SHA256 = 'c853dd534cab8b73315e6f9d216930511dd1049b9659cf94c28922f03bf7bc36'
PREVIOUS_PROFILE = 'config/pon/w1-qrom-closure-current-migration-v4.json'
PREVIOUS_PROFILE_SHA256 = 'b8342cc2ba87f8bf93992e0ea9aa7d2568055fa7486bf1a1bee01758b0da6542'
TRANSITIONS = [{'before': 'name: PoN W1 QROM closure observations (current V4)', 'after': 'name: PoN W1 QROM closure observations (current V5)', 'count': 1}, {'before': '      - docs/specs/w1-qrom-closure-current-v4.md\n', 'after': '      - docs/specs/w1-qrom-closure-current-v4.md\n      - docs/specs/serde-source-evidence-ownership-v1.md\n', 'count': 1}, {'before': 'name: W1 QROM current V4 closure', 'after': 'name: W1 QROM current V5 closure', 'count': 1}, {'before': 'W1_CLOSURE_ROSTER_SHA256: 40a4d6f464a6c5108c76a556769b21fa2ebd7365181da1a7b9ef84786b0523a3', 'after': 'W1_CLOSURE_ROSTER_SHA256: de1e6dc4c6071335b3d3a2445fbce74033440526ee4998bb17598bbe74b3a116', 'count': 1}, {'before': 'Current V4 closure routing over unchanged V3 selected-source lifetime observation, actual V1/V2 refusals and the same complete 115-name roster only;', 'after': 'Current V5 routing over the one-lock V4 lifetime source observation, actual V1/V2/V3 refusals and the same complete 115-name roster only;', 'count': 1}, {'before': 'Check explicit current V4 routing and complete predecessor mapping', 'after': 'Check explicit current V5 routing and complete predecessor mapping', 'count': 1}, {'before': 'test_w1_qrom_closure_current_migration_v4.py', 'after': 'test_w1_qrom_closure_current_migration_v5.py', 'count': 1}, {'before': 'python3 scripts/ci/w1_qrom_closure_current_controls_v4.py', 'after': 'python3 scripts/ci/w1_qrom_closure_current_controls_v5.py', 'count': 2}, {'before': 'import w1_qrom_closure_current_controls_v4 as controls', 'after': 'import w1_qrom_closure_current_controls_v5 as controls', 'count': 3}, {'before': 'python3 scripts/w1_lifetime_current_observation_v3.py', 'after': 'python3 scripts/w1_lifetime_current_observation_v4.py', 'count': 1}, {'before': "observed['schema'] == 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION3'", 'after': "observed['schema'] == 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION4'", 'count': 1}, {'before': 'TRNM-W1-QROM-CLOSURE-CURRENT-CI4', 'after': 'TRNM-W1-QROM-CLOSURE-CURRENT-CI5', 'count': 1}, {'before': 'name: w1-qrom-current-closure-v4-', 'after': 'name: w1-qrom-current-closure-v5-', 'count': 1}, {'before': '      - name: Reproduce pinned observations and unknown project inputs\n        id: reproduce\n        if: always() && steps.preflight.outcome == \'success\'\n        shell: bash\n        run: |\n          set -euo pipefail\n          python3 scripts/w1_qrom_semantics_audit.py --out "$W1_CLOSURE_OUT/semantics.json"\n          python3 scripts/w1_lifetime_current_observation_v4.py', 'after': '      - name: Retain the preceding V3 source-load refusal for the new lock\n        id: previous_v3_refusal\n        if: always() && steps.preflight.outcome == \'success\'\n        shell: bash\n        run: |\n          set -euo pipefail\n          set +e\n          python3 scripts/w1_lifetime_current_observation_v3.py --root "$PWD" --expected-source "$EXPECTED_SOURCE" > "$W1_CLOSURE_OUT/previous-v3-reader.stdout" 2> "$W1_CLOSURE_OUT/previous-v3-reader.stderr"\n          code=$?\n          set -e\n          test "$code" -eq 2\n          python3 - "$code" <<\'PY\'\n          import json, os, sys\n          from pathlib import Path\n          sys.path.insert(0, \'scripts/ci\')\n          import w1_qrom_closure_current_controls_v5 as controls\n          out = Path(os.environ[\'W1_CLOSURE_OUT\'])\n          controls.require((out / \'previous-v3-reader.stdout\').read_bytes() == b\'\', \'V3 refusal emitted a success report\')\n          value = controls.strict_json((out / \'previous-v3-reader.stderr\').read_bytes())\n          expected = {\'production_activation\': False, \'consensus_admission\': False,\n              \'whole_chain_post_quantum_qualified\': False, \'actual_lifetime_failure_bound\': None,\n              \'coverage_exhaustiveness_proved\': False, \'composition_theorem_instantiated\': False,\n              \'post_quantum_soundness_qualified\': False, \'complete_w1_soundness_qualified\': False,\n              \'quantum_work_qualified\': False, \'native_execution_qualified\': False,\n              \'pq_signature_qualification_inferred\': False}\n          controls.require(set(value) == {\'schema\', \'status\', \'error\', \'qualification\'}\n              and value[\'schema\'] == \'TRNM-W1-LIFETIME-CURRENT-OBSERVATION3\'\n              and value[\'status\'] == \'REFUSED\'\n              and value[\'error\'] == \'current source identity mismatch: trillionnium/Cargo.lock\'\n              and type(value[\'qualification\']) is dict and set(value[\'qualification\']) == set(expected)\n              and all(value[\'qualification\'][key] is item for key, item in expected.items()),\n              \'unexpected preceding V3 source-load refusal\')\n          record = {\'schema\': \'TRNM-W1-LIFETIME-PREVIOUS-V3-REFUSAL4\',\n              \'expected_source\': os.environ[\'EXPECTED_SOURCE\'], \'exit_code\': int(sys.argv[1]),\n              \'previous_pins_relaxed\': False, \'previous_refusal\': value}\n          with (out / \'previous-v3-refusal.json\').open(\'x\') as stream:\n              json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)\n              stream.write(\'\\n\')\n          PY\n      - name: Reproduce pinned observations and unknown project inputs\n        id: reproduce\n        if: always() && steps.preflight.outcome == \'success\'\n        shell: bash\n        run: |\n          set -euo pipefail\n          python3 scripts/w1_qrom_semantics_audit.py --out "$W1_CLOSURE_OUT/semantics.json"\n          python3 scripts/w1_lifetime_current_observation_v4.py', 'count': 1}, {'before': "                      'previous_current_refusal', 'reproduce', 'source_after')", 'after': "                      'previous_current_refusal', 'previous_v3_refusal', 'reproduce', 'source_after')", 'count': 1}, {'before': "                               and all(previous['previous_refusal']['qualification'][k] is v for k, v in previous_qualification.items()), 'prior-current refusal record differs')\n              before = controls.strict_json((out / 'source-before.json').read_bytes())\n", 'after': "                               and all(previous['previous_refusal']['qualification'][k] is v for k, v in previous_qualification.items()), 'prior-current refusal record differs')\n              previous_v3 = controls.strict_json((out / 'previous-v3-refusal.json').read_bytes())\n              controls.require(set(previous_v3) == {'schema', 'expected_source', 'exit_code', 'previous_pins_relaxed', 'previous_refusal'}\n                  and previous_v3['schema'] == 'TRNM-W1-LIFETIME-PREVIOUS-V3-REFUSAL4'\n                  and previous_v3['expected_source'] == os.environ['EXPECTED_SOURCE']\n                  and type(previous_v3['exit_code']) is int and previous_v3['exit_code'] == 2\n                  and previous_v3['previous_pins_relaxed'] is False, 'preceding V3 receipt identity differs')\n              v3_refusal = previous_v3['previous_refusal']\n              controls.require(type(v3_refusal) is dict and set(v3_refusal) == {'schema', 'status', 'error', 'qualification'}\n                  and v3_refusal['schema'] == 'TRNM-W1-LIFETIME-CURRENT-OBSERVATION3'\n                  and v3_refusal['status'] == 'REFUSED'\n                  and v3_refusal['error'] == 'current source identity mismatch: trillionnium/Cargo.lock'\n                  and type(v3_refusal['qualification']) is dict and set(v3_refusal['qualification']) == set(expected_qualification)\n                  and all(v3_refusal['qualification'][key] is value for key, value in expected_qualification.items()),\n                  'preceding V3 refusal result or scope differs')\n              before = controls.strict_json((out / 'source-before.json').read_bytes())\n", 'count': 1}]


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
    module = ModuleType('_closure_v5_previous_v4')
    module.__file__ = str(root / PREVIOUS_MODULE)
    exec(compile(data, module.__file__, 'exec'), module.__dict__)
    return module

def version4_view(raw):
    controls.require(type(raw) is bytes and len(raw) <= 256 * 1024
        and sha(raw) == CURRENT_WORKFLOW_SHA256, 'unreviewed current workflow')
    text = raw.decode('utf-8')
    for row in reversed(TRANSITIONS):
        controls.require(text.count(row['after']) == row['count'], 'ambiguous current workflow transition')
        text = text.replace(row['after'], row['before'])
    previous = text.encode()
    controls.require(sha(previous) == PREVIOUS_WORKFLOW_SHA256, 'version4 workflow differs')
    return previous

def version3_view(raw):
    return previous_module().version3_view(version4_view(raw))

def historical_view(raw):
    return previous_module().historical_view(version4_view(raw))

def verify_current(root):
    raw = read_regular(root, PROFILE)
    controls.require(sha(raw) == PROFILE_SHA256, 'unreviewed migration profile')
    profile = controls.strict_json(raw)
    controls.require(profile['schema'] == 'TRNM-W1-QROM-CLOSURE-CURRENT-MIGRATION5'
        and profile['previous_required_tests'] == profile['current_required_tests'] == 115
        and controls.same_scope(profile['qualification']), 'migration scope differs')
    historical_view(read_regular(root, WORKFLOW, 256 * 1024))
    for path, digest in {**profile['preserved_files'], **profile['current_source_files']}.items():
        controls.require(sha(read_regular(root, path)) == digest, 'historical or selected source owner changed: ' + path)
    previous_raw = read_regular(root, PREVIOUS_PROFILE)
    controls.require(sha(previous_raw) == PREVIOUS_PROFILE_SHA256, 'previous migration profile changed')
    previous_profile = controls.strict_json(previous_raw)
    previous = previous_module()
    previous_rows = {r['path']: r for r in previous_profile['baseline_callers']}
    for row in profile['baseline_callers']:
        old = predecessor_caller(read_regular(root, row['path']), row)
        previous.predecessor_caller(old, previous_rows[row['path']])
    for row in previous_profile['additional_callers']:
        previous.predecessor_caller(read_regular(root, row['path']), row)
    roster = controls.load_roster(root, profile['current_roster_sha256'])
    controls.require(roster['expected_tests'] == 115, 'current named roster differs')
    return profile, roster
