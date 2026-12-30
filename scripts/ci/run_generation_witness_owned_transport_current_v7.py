#!/usr/bin/env python3
"""Execute the original V25 Witness domain under the separately admitted merged V66 graph.

This new receipt namespace retains the complete original ordinary/Unix-error
execution and validators. It grants no M12/Node feature-matrix qualification.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import re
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

# Bootstrap only actual current Git bytes, then use the complete verified import
# census. Repository pyc files and ambient same-name objects are not admitted.
def _committed_module(name):
    import hashlib
    import stat
    import subprocess
    import types
    path = CI_ROOT / (name + ".py")
    before = path.lstat()
    if path.resolve(strict=True) != path or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Nonordinary current bootstrap source: " + name)
    raw = path.read_bytes()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    command = ["/usr/bin/git", "--no-replace-objects"]
    head = subprocess.check_output([*command, "rev-parse", "HEAD"], cwd=ROOT, env=env).decode().strip()
    relative = "scripts/ci/" + name + ".py"
    row = subprocess.check_output([*command, "ls-tree", "-z", head, "--", relative], cwd=ROOT, env=env)
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
    mode = "100755" if before.st_mode & 0o111 else "100644"
    if row != (mode + " blob " + oid + "\t" + relative).encode() + b"\0":
        raise ValueError("Bootstrap source differs from actual current Git: " + name)
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid", "st_gid", "st_mtime_ns", "st_ctime_ns")
    after = path.lstat()
    if tuple(getattr(before, key) for key in fields) != tuple(getattr(after, key) for key in fields):
        raise ValueError("Bootstrap source changed while reading")
    module = types.ModuleType("trnm_generation_bootstrap_" + name)
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    if module.__file__ != str(path):
        raise ValueError("Bootstrap source changed its own path")
    return module


graph_compat = _committed_module("hia_current_graph_compat_v66")
_ACTUAL_HEAD = graph_compat.git(ROOT, "rev-parse", "HEAD").decode().strip()
inputs = graph_compat.load_reader(ROOT, _ACTUAL_HEAD)
if __name__ == "__main__":
    with inputs.verified_imports(ROOT, _ACTUAL_HEAD):
        python_entry = importlib.import_module("hia_exact_ci_python")
        inputs.require(Path(python_entry.__file__).resolve(strict=True) ==
                       CI_ROOT / "hia_exact_ci_python.py",
                       "Canonical Python entry belongs to another producer")
        python_entry.reexec_canonical_python()

SCHEMA = "trnm.generation-witness-owned-transport-current-public-ci.v7"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v12"
GRAPH_SCHEMA = "trnm.current-native-input-source-graph.v66"
METADATA_SCHEMA = "trnm.current-native-input-default-metadata.v66"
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
    'scripts/ci/run_generation_witness_owned_transport_current_v3.py',
    'scripts/ci/test_generation_witness_owned_transport_current_v3.py',
    'scripts/ci/run_generation_witness_owned_transport_current_v4.py',
    'scripts/ci/test_generation_witness_owned_transport_current_v4.py',
    'scripts/ci/hia_exact_ci_inputs_v63.py',
    'scripts/ci/hia_exact_current_graph_v63.py',
    'scripts/ci/hia_exact_ci_graph_v63.py',
    'scripts/ci/hia_exact_c1_baseline_v63.py',
    'scripts/ci/hia_selected_consumer_graph_v63.py',
    '.github/workflows/generation-witness-owned-transport-current-v4.yml'
)))

CI_FILES = tuple(dict.fromkeys((*CI_FILES,
    "scripts/ci/run_generation_witness_owned_transport_current_v5.py",
    "scripts/ci/test_generation_witness_owned_transport_current_v5.py",
    ".github/workflows/generation-witness-owned-transport-current-v5.yml",
    "scripts/ci/hia_current_graph_compat_v64.py",
    "scripts/ci/hia_exact_ci_inputs_v64.py",
    "scripts/ci/hia_exact_current_graph_v64.py",
    "scripts/ci/hia_exact_ci_graph_v64.py",
    "scripts/ci/hia_genuine_graph_domains_v64.py",
    "scripts/ci/hia_verified_imports_v64.py"
)))
CI_FILES = tuple(dict.fromkeys((*CI_FILES,
    'scripts/ci/run_generation_witness_owned_transport_current_v6.py',
    'scripts/ci/test_generation_witness_owned_transport_current_v6.py',
    '.github/workflows/generation-witness-owned-transport-current-v6.yml',
    'scripts/ci/hia_current_graph_compat_v65.py',
    'scripts/ci/hia_exact_ci_inputs_v65.py',
    'scripts/ci/hia_exact_current_graph_v65.py',
    'scripts/ci/hia_exact_ci_graph_v65.py',
    'scripts/ci/hia_genuine_graph_domains_v65.py',
    'scripts/ci/hia_verified_imports_v65.py'
)))

CI_FILES = tuple(dict.fromkeys((*CI_FILES,
    'scripts/ci/run_generation_witness_owned_transport_current_v7.py',
    'scripts/ci/test_generation_witness_owned_transport_current_v7.py',
    '.github/workflows/generation-witness-owned-transport-current-v7.yml',
    'scripts/ci/hia_current_graph_compat_v66.py',
    'scripts/ci/hia_exact_ci_inputs_v66.py',
    'scripts/ci/hia_exact_current_graph_v66.py',
    'scripts/ci/hia_exact_ci_graph_v66.py',
    'scripts/ci/hia_genuine_graph_domains_v66.py',
    'scripts/ci/hia_verified_imports_v66.py'
)))
HISTORICAL_ROOT_FIELDS = {role: ("graph_" + argument, environment)
    for role, argument, environment in graph_compat.ROOT_PARAMETERS}


def require_historical_context(prepared):
    """Readback binds all eleven actual roots after the complete V66 input reader."""
    graph = prepared["producer_graph"]
    graph_compat.input_profile(prepared)
    graph_compat.metadata_profile(graph, prepared["producer_metadata"])
    roots, env = graph.get("historical_roots"), prepared.get("env")
    inputs.require(type(roots) is dict and set(roots) == set(HISTORICAL_ROOT_FIELDS)
                   and type(env) is dict,
                   "Current Witness V7 requires ten explicit genuine historical roots")
    paths = [Path(prepared["root"])]
    for role, (field, key) in HISTORICAL_ROOT_FIELDS.items():
        value = roots[role]
        inputs.require(type(value) is str and Path(value).is_absolute()
                       and Path(value).as_posix() == value and ".." not in Path(value).parts
                       and prepared.get(field) == value and env.get(key) == value,
                       "Current Witness V7 historical receipt/environment root differs: " + role)
        paths.append(Path(value))
    inputs.require(all(left != right and not left.is_relative_to(right)
                       and not right.is_relative_to(left)
                       for index, left in enumerate(paths) for right in paths[index + 1:]),
                   "Current Witness V7 requires independent historical roots")
    baseline_head, baseline_tree = graph_compat.ROOTS["baseline"]
    inputs.require(graph.get("historical_root") == roots["baseline"]
                   and graph.get("historical_commit") == baseline_head
                   and graph.get("historical_tree") == baseline_tree,
                   "Current Witness V7 genuine C1 context differs")
    return roots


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
    """Check this route's receipt shape after the complete V66 input reader."""
    inputs.require(type(prepared) is dict, "Current Witness V7 requires a complete V12 receipt")
    graph, metadata = prepared.get("producer_graph"), prepared.get("producer_metadata")
    inputs.require(type(graph) is dict and type(metadata) is dict,
                   "Current Witness V7 requires graph and metadata records")
    inputs.require(prepared.get("schema") == INPUT_SCHEMA
                   and graph.get("schema") == GRAPH_SCHEMA
                   and metadata.get("schema") == METADATA_SCHEMA,
                   "Current Witness V7 requires the exact V12/V66 namespace")
    head = prepared.get("expected_head")
    inputs.require(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head) is not None
                   and graph.get("expected_head") == head and metadata.get("expected_head") == head,
                   "Current Witness V7 source heads differ")
    inputs.require(prepared.get("status") == "PASS" and prepared.get("source_unchanged") is True,
                   "Current Witness V7 input preparation did not complete")
    inputs.require(type(prepared.get("root")) is str
                   and graph.get("source_root") == prepared["root"],
                   "Current Witness V7 source roots differ")
    for field in ("workspace_members", "locked_registry_packages", "resolved_registry_packages"):
        value = graph.get(field)
        inputs.require(type(value) is int and value > 0
                       and type(metadata.get(field)) is int and metadata[field] == value,
                       "Current Witness V7 typed graph and metadata counts differ: " + field)
    inputs.require(type(prepared.get("workspace_members")) is int
                   and prepared["workspace_members"] == graph["workspace_members"]
                   and type(prepared.get("locked_archive_count")) is int
                   and prepared["locked_archive_count"] == graph["locked_registry_packages"],
                   "Current Witness V7 prepared graph counts differ")
    inputs.require(type(metadata.get("locked_archives")) is dict
                   and len(metadata["locked_archives"]) == graph["locked_registry_packages"],
                   "Current Witness V7 locked archive roster is incomplete")
    for record in (metadata.get("source_graph"), metadata.get("normalized_graph"),
                   graph.get("default_normalized_graph")):
        inputs.require(type(record) is dict and set(record) == {"bytes", "sha256"}
                       and type(record["bytes"]) is int and record["bytes"] > 0
                       and type(record["sha256"]) is str
                       and re.fullmatch(r"[0-9a-f]{64}", record["sha256"]) is not None,
                       "Current Witness V7 canonical identity is malformed")
    raw = json.dumps(graph, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                     allow_nan=False).encode()
    inputs.require(metadata["source_graph"] == {
                       "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                   and metadata["normalized_graph"] == graph["default_normalized_graph"],
                   "Current Witness V7 complete graph identities differ")
    inputs.require(metadata.get("metadata_value_verified") is True
                   and metadata.get("raw_command_receipt_required") is True
                   and metadata.get("registry_extracted_sources_verified") is False
                   and metadata.get("native_execution_qualified") is False
                   and graph.get("native_execution_qualified") is False
                   and graph.get("whole_chain_native") is False,
                   "Current Witness V7 input proof scope differs")
    require_historical_context(prepared)
    return {"input_schema": INPUT_SCHEMA, "graph_schema": GRAPH_SCHEMA,
            "metadata_schema": METADATA_SCHEMA, "authority": "scripts/ci/hia_exact_ci_graph_v66.py"}


def load_current_inputs(path, expected_head):
    """Validate the actual V12 source, tools, commands and complete V66 metadata first."""
    prepared, env = inputs.load_inputs(path, ROOT, expected_head)
    require_current_profile(prepared)
    inputs.require(prepared["expected_head"] == expected_head and prepared["root"] == str(ROOT),
                   "Current Witness V7 input belongs to another actual producer")
    return prepared, env


def _qualify_current(input_receipt, expected_head, output, original_root):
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

def qualify(input_receipt, expected_head, output, original_root):
    """Execute the complete retained body within the committed fresh import census."""
    with inputs.verified_imports(ROOT, expected_head):
        return _qualify_current(input_receipt, expected_head, output, original_root)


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
