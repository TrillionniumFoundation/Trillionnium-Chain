"""Local semantic-only execution guard; the repository's full gate stays intact."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

REPOSITORY = Path('/workspace/scratch/1e67c7876368/Trillionnium-Chain')
sys.path.insert(0, str(REPOSITORY))
from hia.platform.state_import_row_stream import qualify as qualification

class FocusedScopeBoundary(RuntimeError):
    pass

def identity(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    own = Path(__file__).absolute()
    owner_source = Path(qualification.__file__).absolute()
    before = {'local_driver': identity(own), 'canonical_full_qualifier': identity(owner_source)}
    invocation = {'python': sys.executable, 'argv': sys.argv, 'cwd': str(Path.cwd()),
                  'environment': {name: os.environ.get(name) for name in (
                      'HIA_TOOLCHAIN_ROOT', 'HIA_NATIVE_COMPILER', 'HIA_NATIVE_COMPILER_SHA256',
                      'CARGO_HOME', 'TRNM_HIA_RUSTC', 'TRNM_HIA_CARGO', 'PYTHONDONTWRITEBYTECODE')}}
    real_session = qualification.Session
    attempts = []
    def scoped_session(*positional, **keywords):
        if keywords.get('trace') or keywords.get('inject_mremap'):
            attempts.append({'output': str(positional[1]), 'requested': keywords,
                             'child_created': False, 'reason': 'parent authorized normal local semantics only'})
            raise FocusedScopeBoundary('mandatory physical phase remains unexecuted under the explicit local scope')
        return real_session(*positional, **keywords)
    qualification.Session = scoped_session
    try:
        report = qualification.qualify(args.output)
    finally:
        qualification.Session = real_session
    after = {'local_driver': identity(own), 'canonical_full_qualifier': identity(owner_source)}
    accepted = (before == after and report['status'] == 'FAIL'
                and report['semantic_status'] == 'PASS' and report['source_after']['status'] == 'PASS'
                and report['controls_total'] == 8 and len(report['oracle_cases']) == 22
                and len(report['sqlite_cases']) == 3 and len(attempts) == 1
                and report['primary_error'].startswith('FocusedScopeBoundary(')
                and all(p['clean_close'] and p['exit_code'] == 0 for p in report['processes']))
    focused = {'schema': 'trnm.state-import-row-stream-focused-semantics.v1',
               'status': 'SEMANTIC_PASS' if accepted else 'FAIL',
               'full_qualification_passed': False, 'canonical_full_report_status': report['status'],
               'physical_status': 'NOT_EXECUTED_BY_AUTHORIZED_SCOPE',
               'original_physical_gate_retained': True, 'local_scope_guard': attempts,
               'source_before': before, 'source_after': after, 'actual_invocation': invocation,
               'native_build': report['build'], 'controls': report['controls'],
               'oracle_cases': report['oracle_cases'], 'processes': report['processes'],
               'sqlite_cases': report['sqlite_cases'], 'private_controls': report['private_controls'],
               'primary_error': report['primary_error'],
               'single_production_snapshot_owner': False, 'production_activation': False}
    (args.output / 'focused-semantics.json').write_text(json.dumps(focused, indent=2, sort_keys=True) + '\n')
    (args.output / 'focused-runner.py').write_bytes(own.read_bytes())
    print(json.dumps({k: focused[k] for k in ('status', 'full_qualification_passed', 'physical_status', 'primary_error')}, sort_keys=True))
    return 0 if accepted else 1

if __name__ == '__main__':
    raise SystemExit(main())
