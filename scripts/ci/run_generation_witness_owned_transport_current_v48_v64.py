#!/usr/bin/env python3
"""Execute the original V25 Witness domain under the separately admitted V48/V64 graph.

This new receipt namespace retains the complete original ordinary/Unix-error
execution and validators. It grants no M12/Node feature-matrix qualification.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import stat
import sys
import traceback
import types

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
if __name__ == "__main__":
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / "hia_exact_ci_python.py":
        raise RuntimeError("Canonical Python entry belongs to another producer")
    python_entry.reexec_canonical_python()
import hia_exact_ci_inputs_current_v48_v64 as inputs
import hia_current_profiles_current_v48_v64 as current_profile
import hia_current_graph_compat_current_v48_v64 as compat
if Path(compat.__file__).resolve(strict=True) != CI_ROOT / 'hia_current_graph_compat_current_v48_v64.py':
    raise RuntimeError('Current graph pair reader belongs to another producer')
inputs.require(Path(inputs.__file__).resolve(strict=True) == CI_ROOT / "hia_exact_ci_inputs_current_v48_v64.py",
               "Current input admission belongs to another producer")

SCHEMA = "trnm.generation-witness-owned-transport-current-public-ci.v48-v64"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v64"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
RETAINED_DRIVER = "scripts/ci/run_generation_witness_owned_transport_v25.py"
RETAINED_DRIVER_SHA256 = "5e773afb766585376bdc6284f05c1194a3d5f640cc7d1ce056d360534dfd04db"
CI_FILES = (
    'scripts/ci/run_generation_witness_owned_transport_current_v2.py',
    'scripts/ci/test_generation_witness_owned_transport_current_v2.py',
    'scripts/ci/run_generation_witness_owned_transport_current_v1.py',
    'scripts/ci/run_generation_witness_owned_transport_v25.py',
    '.github/workflows/generation-witness-owned-transport-current-v2.yml',
    '.github/workflows/generation-witness-owned-transport-v25.yml',
    'scripts/ci/run_generation_witness_request_v16.py',
    'scripts/ci/hia_exact_ci_inputs.py',
    'scripts/ci/hia_exact_ci_inputs_v41.py',
    'scripts/ci/hia_current_graph_compat_v41.py',
    'scripts/ci/hia_exact_ci_python.py',
    'scripts/ci/hia_exact_ci_compiler.py',
    'scripts/ci/hia_exact_ci_graph_v32.py',
    'scripts/ci/hia_exact_ci_graph_v33.py',
    'scripts/ci/hia_exact_ci_graph_v37.py',
    'scripts/ci/hia_exact_ci_graph_v39.py',
    'scripts/ci/hia_exact_ci_graph_v40.py',
    'scripts/ci/hia_exact_ci_graph_v41.py',
    'scripts/ci/test_hia_exact_ci_graph_v41.py',
    'scripts/ci/test_hia_exact_ci_inputs_v41.py',
)
CI_FILES = tuple(dict.fromkeys((*CI_FILES,
    *current_profile.source_files("generation-witness-owned-transport-current-v3"))))


def retained_driver():
    """Load unchanged original explicit-parameter readers from their exact source bytes."""
    path = ROOT / RETAINED_DRIVER
    info = path.lstat()
    inputs.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                   and path.resolve(strict=True) == path,
                   "Retained V25 reader is not an ordinary producer file")
    raw = path.read_bytes()
    inputs.require(len(raw) == 10017 and hashlib.sha256(raw).hexdigest() == RETAINED_DRIVER_SHA256,
                   "Retained V25 reader differs from its independent original source")
    module = types.ModuleType("trnm_retained_v25_public_readers")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    inputs.require(module.__file__ == str(path) and module.ROOT == ROOT
                   and Path(module.inputs.__file__).resolve(strict=True) == CI_ROOT / "hia_exact_ci_inputs.py"
                   and Path(module.original_lineage.__file__).resolve(strict=True) ==
                       CI_ROOT / "run_generation_witness_request_v16.py"
                   and module.original_lineage.ROOT == ROOT,
                   "Retained V25 reader dependencies belong to another producer")
    return module


def require_current_profile(prepared):
    """Pair a fully validated input with this route's sole current namespace."""
    selected = compat.input_profile(prepared)
    inputs.require(selected["input_schema"] == INPUT_SCHEMA
                   and prepared["producer_graph"]["schema"] == GRAPH_SCHEMA,
                   "Current Witness V3 requires its exact V48/V64 source authority")
    compat.metadata_profile(prepared["producer_graph"], prepared["producer_metadata"])
    return selected


def load_current_inputs(path, expected_head):
    """Validate the genuine V48/V64 reader and the complete current source relation."""
    prepared, env = current_profile.load_inputs(
        "generation-witness-owned-transport-current-v3", path, ROOT, expected_head)
    require_current_profile(prepared)
    return prepared, env


def qualify(input_receipt, expected_head, output, original_root):
    output, original_root = Path(output).resolve(), Path(original_root).resolve(strict=True)
    inputs.require(not output.exists() and not output.is_relative_to(ROOT)
                   and not output.is_relative_to(original_root), 'Fresh external CI evidence is required')
    output.mkdir(parents=True)
    module = importlib.import_module('hia.platform.generation_witness_owned_transport_v25.qualify')
    result = {'schema': SCHEMA, 'status': 'FAIL',
              'expected_head': expected_head, 'ordinary_owned_transport_qualified': False,
              'unix_error_domain_qualified': False,
              'old_results_reused': False, 'source_unchanged': False,
              'native_profile': 'hia.platform.generation_witness_owned_transport_v25.qualify',
              **{flag: False for flag in module.FALSE_FLAGS}}
    before = lineage_before = original_before = None
    try:
        inputs.require(module.ROOT == ROOT and Path(module.__file__).resolve(strict=True) ==
                       ROOT / 'hia/platform/generation_witness_owned_transport_v25/qualify.py',
                       'Retained native qualifier belongs to another producer')
        prepared, env = load_current_inputs(input_receipt, expected_head)
        scoped = {'RUSTC': prepared['tools']['rustc']['path'], 'CARGO_PROFILE_DEV_DEBUG': '0'}
        inputs.require(all(prepared['env'][key] == value and env[key] == value for key, value in scoped.items()),
                       'The prepared original Rust build environment changed')
        for key in scoped:
            del env[key]
        result['prepared_build_only_environment'] = scoped
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        result['ci_sources'] = {name: before['sources'][name] for name in CI_FILES}
        retained = retained_driver()
        result['retained_reader_source'] = inputs.identity(ROOT / RETAINED_DRIVER)
        result['current_input_receipt'] = {
            'schema': prepared['schema'], 'producer_graph_schema': prepared['producer_graph']['schema'],
            'workspace_members': prepared['workspace_members'], **inputs.identity(input_receipt)}
        lineage_before = retained.original_lineage.lineage_snapshot()
        inputs.save(output / 'original-lineage-before.json', lineage_before)
        original_before = module.original_snapshot(original_root)
        inputs.save(output / 'original-before.json', original_before)
        gate = output / 'qualification'
        process = inputs.run(output, 'actual-owned-typed-unix',
            [sys.executable, '-B', '-m', 'hia.platform.generation_witness_owned_transport_v25.qualify',
             '--original-root', original_root, '--output', gate], cwd=ROOT, env=env, timeout=2400, check=False)
        result['gate_exit_code'] = process.returncode
        observed = None
        if (gate / 'result.json').is_file():
            result['qualification_receipt'] = inputs.identity(gate / 'result.json')
            observed = json.loads((gate / 'result.json').read_bytes())
            result['gate_status'] = observed.get('status')
        inputs.require(process.returncode == 0 and observed is not None,
                       'Fresh ordinary and fixed Unix-error typed transport failed: ' +
                       str(observed.get('error') if observed else 'no terminal qualification receipt'))
        evidence = retained.validate_observation(gate, observed, original_root)
        source_map = dict(before['sources'])
        source_map.update({name: {key: value[key] for key in ('bytes', 'sha256')}
                           for name, value in lineage_before['formal_inputs'].items()})
        maps = [observed['sources'], *(value['sources'] for value in evidence['builds'].values())]
        for sources in maps:
            inputs.require(type(sources) is dict and sources, 'Missing an actual native source roster')
            for name, expected in sources.items():
                path = Path(name)
                inputs.require(path.is_absolute() and path.resolve(strict=True) == path and path.is_relative_to(ROOT),
                               'An actual producer input escaped its admitted root')
                retained.exact(expected, source_map[path.relative_to(ROOT).as_posix()],
                      'A native input differs from the exact triggering commit')
                retained.exact(inputs.identity(path), expected, 'A native input changed after actual execution')
        result['validated_evidence'] = {'census': evidence['census'], 'error_census': evidence['error_census'],
            'all_actual_native_objects_rechecked': evidence['all_actual_native_objects_rechecked'],
            'actual_native_and_original_process_order_verified': True,
            'new_native_calls_in_readback': 0}
        result['reader_rejections'] = retained.validate_receipt_rejections(gate, observed, original_root)
        retained.exact(observed['original_source'], original_before, 'The actual original source domain differs')
        load_current_inputs(input_receipt, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_counts=observed['census'],
                      actual_error_counts=observed['error_census'],
                      native_images={name: value['image'] for name, value in observed['builds'].items()})
    except Exception as error:
        result.update(status='FAIL', failure=repr(error))
        (output / 'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None and lineage_before is not None and original_before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                lineage_after = retained.original_lineage.lineage_snapshot()
                original_after = module.original_snapshot(original_root)
                inputs.save(output / 'producer-after.json', after)
                inputs.save(output / 'original-lineage-after.json', lineage_after)
                inputs.save(output / 'original-after.json', original_after)
                inputs.require(before == after and lineage_before == lineage_after and original_before == original_after,
                               'The actual producer/original source interval changed')
                result['source_unchanged'] = True
            except Exception as error:
                result.update(status='FAIL', source_interval_failure=repr(error))
                (output / 'source-interval-failure.txt').write_text(traceback.format_exc())
        if result['status'] == 'PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS', ordinary_owned_transport_qualified=True, unix_error_domain_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--original-root', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output, args.original_root)
    summary = {key: result[key] for key in ('status', 'expected_head', 'ordinary_owned_transport_qualified',
                                         'unix_error_domain_qualified')}
    if result['status'] != 'PASS':
        summary['failure'] = result.get('failure', result.get('source_interval_failure'))
    print(json.dumps(summary))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
