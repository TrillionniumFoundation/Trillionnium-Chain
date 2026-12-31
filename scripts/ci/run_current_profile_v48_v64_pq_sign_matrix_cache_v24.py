#!/usr/bin/env python3
'Execute retained pq-sign-matrix-cache-v24 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import json
from pathlib import Path
import sys
import traceback

import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_sign_matrix_cache_v24.readback import validate


def qualify(input_receipt, expected_head, output, original_root):
    output, original_root = Path(output).resolve(), Path(original_root).resolve(strict=True)
    inputs.require(not output.exists() and not output.is_relative_to(ROOT)
                   and not output.is_relative_to(original_root), 'Fresh external CI evidence required')
    output.mkdir(parents=True)
    result = {'schema': 'trnm.hia-current-profile.pq-sign-matrix-cache-v24.v48-v64', 'status': 'FAIL',
              'expected_head': expected_head, 'owned_signing_corpus_qualified': False,
              'source_unchanged': False, 'old_results_reused': False,
              'full_authentication_qualified': False, 'witness_deadline_qualified': False,
              'whole_chain_native': False, 'production_activation': False}
    before = None
    try:
        prepared, env = current_profile.load_inputs('pq-sign-matrix-cache-v24', input_receipt, ROOT, expected_head)
        scoped = {'RUSTC': prepared['tools']['rustc']['path'], 'CARGO_PROFILE_DEV_DEBUG': '0'}
        inputs.require(all(prepared['env'][key] == value and env[key] == value for key, value in scoped.items()),
                       'Prepared Rust compilation environment changed')
        for key in scoped:
            del env[key]
        result['prepared_build_only_environment'] = scoped
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        gate = output / 'qualification'
        process = inputs.run(output, 'fresh-owned-signing-and-original',
            [sys.executable, '-B', '-m', 'hia.platform.pq_sign_matrix_cache_v24.qualify',
             '--output', gate, '--original-root', original_root,
             '--rust-bin', Path(prepared['tools']['rustc']['path']).parent],
            cwd=ROOT, env=env, timeout=1800, check=False)
        result['gate_exit_code'] = process.returncode
        inputs.require(process.returncode == 0, 'Actual fresh owned signing gate failed')
        result['readback'] = validate(gate, ROOT)
        observed = json.loads((gate / 'result.json').read_bytes())
        inputs.require(observed['producer_head_observed'] == expected_head
                       and observed['producer_dirty_observed'] == '',
                       'The native producer was not the exact clean triggering commit')
        for name, identity in observed['source_before'].items():
            expected = before['sources'][name]
            inputs.require(identity == {key: expected[key] for key in ('bytes', 'sha256')},
                           'Actual qualification source differs from the triggering commit: ' + name)
        result['qualification_receipt'] = inputs.identity(gate / 'result.json')
        current_profile.load_inputs('pq-sign-matrix-cache-v24', input_receipt, ROOT, expected_head)
        result['status'] = 'PENDING_SOURCE_INTERVAL'
    except Exception as error:
        result.update(status='FAIL', failure=repr(error))
        (output / 'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / 'producer-after.json', after)
                inputs.require(before == after, 'Actual producer source changed during qualification')
                result['source_unchanged'] = True
            except Exception as error:
                result.update(status='FAIL', source_interval_failure=repr(error))
        if result['status'] == 'PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS', owned_signing_corpus_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--original-root', type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.inputs, args.expected_head, args.output, args.original_root)
    print(json.dumps({key: report[key] for key in
                      ('status', 'expected_head', 'owned_signing_corpus_qualified')}, sort_keys=True))
    raise SystemExit(0 if report['status'] == 'PASS' else 1)
