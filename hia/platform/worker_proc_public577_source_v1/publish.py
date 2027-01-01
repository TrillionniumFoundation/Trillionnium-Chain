"""Re-emit eighteen retained x64 carriers across the exact Worker proc transition."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import importlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.worker_registry_current_v1 import collector as original
from hia.platform.worker_registry_current_v1 import source_history as registry
from hia.platform.worker_proc_identity_consumer_v1 import publish as proc
from hia.platform.worker_proc_children_consumer_v1 import publish as children
from hia.platform.worker_proc_public577_source_v1 import source_history as history
from hia.platform.worker_proc_public577_source_v1 import registry_view
from hia.platform.registry_observed_outcome_epoch_v1 import source_epoch as registry_epoch

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_proc_public577_source_v1/"
SELF = PREFIX + "publish.py"
LOADED = Path(__file__).read_bytes()
WORKER = "trillionnium/crates/trnm-worker-agent/native/"
FIELD = "proc_public577_current_source_binding"
CHILDREN_FIELD = "proc_children_current_source_binding"
LEGACY_FIELD = "proc_current_source_binding"
PHYSICAL = (
    ("collector", "worker_collector_v1", "worker_collector"),
    ("group_signal", "worker_group_signal_v1", "worker_group_signal"),
    ("pidfd", "worker_pidfd_v1", "worker_pidfd"),
    ("waitid", "worker_waitid_v1", "worker_waitid"),
    ("pipe", "worker_pipe_borrowed_v1", "worker_pipe_drain"),
)
V61 = (
    "scripts/ci/hia_exact_ci_graph_v61.py",
    "scripts/ci/test_hia_exact_ci_graph_v61.py",
    "config/pon/hia-current-cargo-graph-v61.json",
    "hia/qualification/current-cargo-graph-v61/normalized-graphs.json.gz",
    "hia/qualification/current-cargo-graph-v61/historical-v60-dispatcher.yml",
    "hia/qualification/current-cargo-graph-v61/README.md",
    ".github/workflows/hia-current-cargo-graph-v61.yml",
    ".github/workflows/hia-current-cargo-graph-v56.yml",
)
EXTRA = (
    SELF, PREFIX + "source_history.py", history.CONTRACT,
    PREFIX + "registry_view.py", *registry_epoch.SOURCES,
    "hia/platform/worker_proc_source_v1/publish.py",
    "hia/platform/worker_proc_source_v1/README.md",
    *history.SOURCES,
    "hia/tests/worker_proc_public577_source_scope_v1.py",
    "hia/platform/worker_proc_arm_public577_source_v1/__init__.py",
    "hia/platform/worker_proc_arm_public577_source_v1/publish.py",
    "hia/tests/worker_proc_arm_public577_source_scope_v1.py",
    "hia/platform/node_integrated_public577_source_v1/__init__.py",
    "hia/platform/node_integrated_public577_source_v1/publish.py",
    "hia/tests/node_integrated_public577_source_scope_v1.py",
    "hia/tools/worker_node_public577_source_route_v1.py",
    "hia/tools/qualify.py", "hia/tools/component_partition.py",
    "hia/tools/qualify_components_ci.py",
    "hia/tests/test_worker_proc_source_publication.py",
    "hia/platform/node_integrated_source_v3/publish.py",
    "hia/platform/node_integrated_source_v3/README.md",
    "hia/tests/test_node_integrated_publication_v3.py",
    "hia/platform/worker_proc_arm_source_v1/publish.py",
    "hia/platform/worker_proc_arm_source_v1/CONTRACT.md",
    "hia/tests/test_worker_proc_arm_source_publication.py",
    "hia/tools/check_migration.py",
    "hia/tests/test_migration_external_worker_proc_witness_paths.py",
    "hia/tests/test_migration_external_node_witness_paths.py",
    "config/hia-migration-additions-v2.json",
    "config/pon/pq-cross-branch-corpus-v1.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    *V61,
)
need, read, identity, put, encoded = (
    original.need, original.read, original.identity, original.put, original.jb
)


def output_names(contract):
    names = set(original.output_names(contract))
    for label, _, stem in PHYSICAL:
        if label != "pipe":
            names.update(WORKER + stem + suffix for suffix in
                         ("_manifest.json", "_binding.rs", "_archive.hex"))
    need(len(names) == 56, "eighteen retained carrier output roster differs")
    return tuple(sorted(names))


def snapshot():
    need(ROOT == original.ROOT == proc.ROOT == children.ROOT == history.ROOT == checked.ROOT
         == registry_view.ROOT
         and Path(registry_epoch.__file__).resolve().parents[3] == ROOT,
         "source publishers belong to different physical checkouts")
    transition = history.contract()
    selected = {"identity": proc.verify_existing(), "children": children.verify_existing()}
    contract, previous, prior, retained_baseline = registry_view.capture_source_seed()
    names = set(previous) | set(EXTRA)
    for publication in selected.values():
        names.update(publication["sources"])
        names.update(publication["outputs"])
    for _, module_name, _ in PHYSICAL:
        producer = importlib.import_module("hia.platform." + module_name + ".static_build")
        names.update(producer.REQUIRED)
    names, imported = original.retained.python_inputs(names)
    outputs = output_names(contract)
    need(not names.intersection(outputs), "a native publication cannot bind itself")
    captured = {name: read(ROOT / checked.relative(name)) for name in sorted(names)}
    need(all(captured[name] == value for name, value in previous.items()),
         "retained complete source union changed during capture")
    need(all(captured[name][0] == raw for name, raw in imported.items())
         and captured[SELF][0] == LOADED, "executing publisher or imported source changed")
    need(all(identity(captured[name][0]) == pin for publication in selected.values()
             for kind in ("sources", "outputs") for name, pin in publication[kind].items()),
         "ordinary identity or children publication changed during source capture")
    head = registry.git(ROOT, "rev-parse", "HEAD").decode().strip()
    epoch_inputs, epoch_proof = registry_epoch.execution_view_inputs(
        ROOT, {name: captured[name] for name in registry_epoch.SOURCES}, head)
    collection = registry_view.verify_collection(
        captured, epoch_inputs, epoch_proof, contract, prior, retained_baseline)
    epoch = {"inputs": epoch_inputs, "proof": epoch_proof,
             "binding": registry_epoch.publication_binding(epoch_proof),
             "collection": collection, "head": head}
    unchanged(captured)
    need(registry.git(ROOT, "rev-parse", "HEAD").decode().strip() == head,
         "source head changed during registry source collection")
    return contract, transition, captured, prior, outputs, selected, epoch


def unchanged(captured):
    need(all(read(ROOT / name) == value for name, value in captured.items()),
         "physical source bytes or modes changed during native production")


def parent_output(name, names):
    need(name in names and name.endswith(("_archive.hex", "_direct.hex", "_sections.ld",
                                         "_manifest.json", "_binding.rs")),
         "unreviewed native parent output path")
    return subprocess.run(["git", "--no-replace-objects", "show", history.PARENT + ":" + name], cwd=ROOT,
                          check=True, capture_output=True, timeout=30).stdout


def mode_table(sources):
    lines = ["pub const SOURCES: &[(&str, u64, u32, &str)] = &["]
    for name, pin in sorted(sources.items()):
        checked.relative(name)
        need(set(pin) == {"bytes", "sha256", "mode"}, "exact physical source identity fields required")
        lines.extend(("    (", "        " + json.dumps(name) + ",", "        " + str(pin["bytes"]) + ",",
                      "        " + str(pin["mode"]) + ",", "        " + json.dumps(pin["sha256"]) + ",", "    ),"))
    return ("\n".join([*lines, "];"]) + "\n").encode()


def physical_binding(template, before, before_raw, current, current_raw):
    """Preserve the parent Rust binding except its exact source table and manifest constants."""
    prior = mode_table(before["source_map"])
    need(template.endswith(prior), "original physical binding source table differs")
    prefix = template[:-len(prior)]
    for old, new in (
        (f"pub const MANIFEST_BYTES: u64 = {len(before_raw)};",
         f"pub const MANIFEST_BYTES: u64 = {len(current_raw)};"),
        ('pub const MANIFEST_SHA256: &str =\n    "' + identity(before_raw)["sha256"] + '";',
         'pub const MANIFEST_SHA256: &str =\n    "' + identity(current_raw)["sha256"] + '";'),
    ):
        need(prefix.count(old.encode()) == 1, "exact original physical manifest constant differs")
        prefix = prefix.replace(old.encode(), new.encode(), 1)
    return prefix + mode_table(current["source_map"])


def run_command(output, name, argv, *, cwd=ROOT, environment=None, timeout=2400):
    argv = list(map(str, argv))
    started = time.monotonic()
    row = {"argv": argv, "cwd": str(cwd), "timed_out": False}
    try:
        result = subprocess.run(argv, cwd=cwd, env=environment or os.environ.copy(),
                                capture_output=True, timeout=timeout)
        row["returncode"] = result.returncode
        streams = {"stdout": result.stdout, "stderr": result.stderr}
    except subprocess.TimeoutExpired as error:
        row.update(returncode=None, timed_out=True)
        streams = {"stdout": error.stdout or b"", "stderr": error.stderr or b""}
    except BaseException as error:
        row.update(returncode=None, launch_error={"type": type(error).__name__, "message": str(error)})
        streams = {"stdout": b"", "stderr": b""}
    row["elapsed_seconds"] = time.monotonic() - started
    for stream, raw in streams.items():
        path = output / (name + "." + stream + ".raw")
        put(path, raw, 0o600)
        row[stream] = {"path": str(path), **identity(raw)}
    put(output / (name + ".command.json"), encoded(row), 0o600)
    need(row["returncode"] == 0 and not row["timed_out"] and "launch_error" not in row,
         "actual original producer failed: " + name)
    return row


def private_view(output, captured, baseline, transition, epoch):
    view = output / "prior-source"
    expected = {}
    for name, (raw, pin) in {**captured, **baseline}.items():
        payload = epoch["inputs"][name][0] if name in epoch["inputs"] else raw
        payload = history.inverse(name, payload, transition) if name in history.PATHS else payload
        put(view / name, payload, pin["mode"])
        expected[name] = (payload, {**pin, **identity(payload)})
    subprocess.run(["git", "init", "-q", "-b", "feature/chain-hia-native"], cwd=view, check=True)
    subprocess.run(["git", "remote", "add", "origin",
                    "https://github.com/TrillionniumFoundation/Trillionnium-Chain"], cwd=view, check=True)
    registry.attach_history(ROOT, view)
    need(all(read(view / name) == value for name, value in expected.items()),
         "exact private inverse source readback differs")
    put(output / "private-source-map.json", encoded({name: pin for name, (_, pin) in expected.items()}), 0o600)
    return view, expected


def rebound(before, raw, physical, transition, production_pin, epoch):
    value = copy.deepcopy(before)
    need(FIELD not in value and CHILDREN_FIELD not in value,
         "unchanged original emission unexpectedly claims this successor")
    need(set(before["sources"]) <= set(physical), "complete prior source names were reduced")
    previous = before.get(LEGACY_FIELD)
    need(previous is None or isinstance(previous, dict)
         and previous.get("schema") == "trnm.worker-proc-current-source.v1",
         "unreviewed identity predecessor proof")
    value["sources"] = physical
    value[FIELD] = {
        "schema": "trnm.worker-proc-public577-current-source.v1",
        "publisher": {"path": SELF, **physical[SELF]},
        "source_parent_commit": history.PARENT,
        "inverse_contract": {"path": history.CONTRACT, **identity(encoded(transition["public577"]))},
        "source_history": history.proof(transition),
        "predecessor_proc_source_binding": identity(encoded(previous)) if previous is not None else None,
        "actual_prior_view_production_result": production_pin,
        "actual_prior_view_manifest": identity(raw),
        "actual_prior_view_source_map": identity(encoded(before["sources"])),
        "physical_current_source_map": identity(encoded(physical)),
        "registry_observed_outcome_source_binding": epoch["binding"],
        "registry_execution_view_binding": epoch["collection"]["binding"],
        "current_registry_native_qualification": False,
        "original_producer_guards_changed": False,
        "native_archive_bytes_unchanged": True,
        "ordinary_worker_execution_claimed": False,
        "aarch64_execution_claimed": False,
    }
    return value


def assemble_retained(contract, files, physical, transition, production_pin, epoch):
    retained = original.retained
    manifests = {}
    order = [name for name in sorted(contract["profiles"]) if name != "log_append"] + ["log_append"]
    for profile in order:
        row = contract["profiles"][profile]
        manifest_name = retained.CURRENT + row["manifest"]
        binding_name = retained.CURRENT + row["binding"]
        raw = files[manifest_name]; before = history.exact_json(raw)
        need(identity(bytes.fromhex(files[retained.CURRENT + row["archive"]].decode()))
             == before["archive"] == row["archive_identity"], "retained native archive identity changed")
        value = rebound(before, raw, physical, transition, production_pin, epoch)
        if profile == "log_append":
            shared = value["shared_ack"]
            shared["manifest"] = identity(files[retained.CURRENT + "ack_append_source.json"])
            shared["binding_files"] = {name: identity(files[retained.CURRENT + name])
                                       for name in shared["binding_files"]}
            shared["source_inputs"] = len(physical)
            need(shared["archive"] == manifests["ack_append"]["archive"], "shared Ack archive differs")
        current_raw = encoded(value)
        files[binding_name] = retained.typed_binding(profile, files[binding_name], before, raw, value, current_raw)
        files[manifest_name] = current_raw
        manifests[profile] = value
    for directory, stem in original.INDEPENDENT:
        manifest_name = directory + stem + "_manifest.json"
        binding_name = directory + stem + "_binding.rs"
        raw = files[manifest_name]; before = history.exact_json(raw)
        value = rebound(before, raw, physical, transition, production_pin, epoch)
        current_raw = encoded(value)
        files[binding_name] = retained.basic_binding(files[binding_name], before, raw, value, current_raw)
        files[manifest_name] = current_raw


def physical_producer(output, label, module_name, stem, compiler, captured, baseline, commands, environment):
    folder = output / "physical" / label
    folder.parent.mkdir(exist_ok=True)
    commands[label] = run_command(output, "physical-" + label,
        [sys.executable, "-B", "-m", "hia.platform." + module_name + ".static_build",
         "--source-root", ROOT, "--output", folder, "--compiler", compiler], environment=environment)
    result_raw = read(folder / "result.json")[0]
    result = history.exact_json(result_raw)
    need(result["status"] == "PASS" and result["whole_worker_qualified"] is False,
         "actual physical native producer failed or exceeded scope")
    producer = importlib.import_module("hia.platform." + module_name + ".static_build")
    need(set(result["source_map"]) == set(producer.REQUIRED)
         and all(captured[name][1] == pin for name, pin in result["source_map"].items()),
         "actual physical native producer input map differs")
    expected = {WORKER + stem + suffix for suffix in ("_manifest.json", "_binding.rs", "_archive.hex")}
    need(set(result["metadata"]) == expected, "actual physical metadata roster differs")
    files = {}
    for name, pin in result["metadata"].items():
        path = folder / Path(name).name
        need(Path(pin["path"]) == path and read(path)[1] == {k: pin[k] for k in ("bytes", "sha256", "mode")},
             "actual physical native metadata path/readback differs")
        files[name] = read(path)[0]
    manifest_name, binding_name = (WORKER + stem + suffix for suffix in ("_manifest.json", "_binding.rs"))
    parent_raw = parent_output(manifest_name, baseline)
    need(files[binding_name] == physical_binding(parent_output(binding_name, baseline),
         history.exact_json(parent_raw), parent_raw, history.exact_json(files[manifest_name]), files[manifest_name]),
         "actual physical binding differs outside its exact manifest/source constants")
    archive_hex = files[WORKER + stem + "_archive.hex"]
    need(archive_hex == baseline[WORKER + stem + "_archive.hex"][0],
         "physical native rebuild changed retained archive bytes")
    archive_raw = bytes.fromhex(archive_hex.decode())
    need(identity(archive_raw) == {k: result["archive"][k] for k in ("bytes", "sha256")}
         and read(Path(result["archive"]["path"]))[0] == archive_raw,
         "physical archive evidence differs from its actual bytes")
    return files, {"result": identity(result_raw), "source_map": result["source_map"],
                   "archive": identity(archive_raw), "native_archive_bytes_unchanged": True,
                   "source_projection_used": False}


def verify_existing(root=ROOT):
    need(Path(root) == ROOT, "verify the executing physical source checkout")
    contract, transition, captured, _, names, selected, epoch = snapshot()
    sources = {name: identity(raw) for name, (raw, _) in captured.items()}
    files = {name: read(ROOT / name)[0] for name in names}
    retained = original.retained
    def proof_matches(manifest):
        proof = manifest[FIELD]
        previous = manifest.get(LEGACY_FIELD)
        expected = {
            "schema": "trnm.worker-proc-public577-current-source.v1",
            "publisher": {"path": SELF, **sources[SELF]},
            "source_parent_commit": history.PARENT,
            "inverse_contract": {"path": history.CONTRACT, **identity(captured[history.CONTRACT][0])},
            "source_history": history.proof(transition),
            "predecessor_proc_source_binding": identity(encoded(previous)) if previous is not None else None,
            "physical_current_source_map": identity(encoded(sources)),
            "registry_observed_outcome_source_binding": epoch["binding"],
            "registry_execution_view_binding": epoch["collection"]["binding"],
            "current_registry_native_qualification": False,
            "original_producer_guards_changed": False,
            "native_archive_bytes_unchanged": True,
            "ordinary_worker_execution_claimed": False,
            "aarch64_execution_claimed": False,
        }
        receipt_keys = {"actual_prior_view_production_result", "actual_prior_view_manifest",
                        "actual_prior_view_source_map"}
        need(set(proof) == set(expected) | receipt_keys
             and all(proof[key] == value and type(proof[key]) is type(value)
                     for key, value in expected.items()), "published transition binding differs")
        for key in receipt_keys:
            history.pin(proof[key])
    for name, raw in files.items():
        if name.endswith(("_archive.hex", "_direct.hex", "_sections.ld")):
            need(raw == parent_output(name, names), "published native bytes differ from the true parent")
    for profile, row in contract["profiles"].items():
        raw = files[retained.CURRENT + row["manifest"]]
        manifest = history.exact_json(raw)
        need(manifest["sources"] == sources, "published full Worker source closure is stale")
        proof_matches(manifest)
        binding = files[retained.CURRENT + row["binding"]]
        need(retained.typed_binding(profile, binding, manifest, raw, manifest, raw) == binding,
             "published typed Worker binding differs")
        if profile == "log_append":
            shared = manifest["shared_ack"]
            need(shared["manifest"] == identity(files[retained.CURRENT + "ack_append_source.json"])
                 and shared["binding_files"] == {name: identity(files[retained.CURRENT + name])
                                                for name in shared["binding_files"]},
                 "published shared Ack metadata differs")
    for directory, stem in original.INDEPENDENT:
        raw = files[directory + stem + "_manifest.json"]
        manifest = history.exact_json(raw)
        need(manifest["sources"] == sources,
             "published independent carrier source closure is stale")
        proof_matches(manifest)
        binding = files[directory + stem + "_binding.rs"]
        need(retained.basic_binding(binding, manifest, raw, manifest, raw) == binding,
             "published independent binding differs")
    for _, module_name, stem in PHYSICAL:
        producer = importlib.import_module("hia.platform." + module_name + ".static_build")
        manifest_name, binding_name = (WORKER + stem + suffix for suffix in ("_manifest.json", "_binding.rs"))
        raw = files[manifest_name]; manifest = history.exact_json(raw)
        need(manifest["status"] == "PASS_STATIC_BUILD"
             and manifest["source_map"] == {name: captured[name][1] for name in producer.REQUIRED},
             "published physical producer source map differs")
        old = parent_output(manifest_name, names)
        need(files[binding_name] == physical_binding(parent_output(binding_name, names),
             history.exact_json(old), old, manifest, raw), "published physical binding differs")
    unchanged(captured)
    need({"identity": proc.verify_existing(), "children": children.verify_existing()} == selected
         and history.contract() == transition
         and registry.git(ROOT, "rev-parse", "HEAD").decode().strip() == epoch["head"],
         "source changed during publication verification")
    return {"sources": sources, "source_modes": {name: pin["mode"] for name, (_, pin) in captured.items()},
            "outputs": {name: identity(raw) for name, raw in sorted(files.items())},
            "native_archive_count": 18, "ordinary_worker_execution_claimed": False,
            "registry_observed_outcome_source_binding": epoch["binding"],
            "registry_execution_view_binding": epoch["collection"]["binding"],
            "current_registry_native_qualification": False}


def build(output, compiler, toolchain, *, workers=3, install=False):
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "genuine Linux x86_64 production required")
    output, compiler, toolchain = (Path(value).absolute() for value in (output, compiler, toolchain))
    need(output.resolve() == output and not output.exists() and not output.is_symlink()
         and not output.is_relative_to(ROOT), "fresh canonical external publication output required")
    need(type(workers) is int and 1 <= workers <= 4, "one to four native production workers required")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT, check=True)
    compiler_raw = read(compiler)[0]
    need(identity(compiler_raw) == proc.COMPILER, "sealed native compiler differs")
    need(os.environ.get("HIA_TOOLCHAIN_ROOT") == str(toolchain), "explicit and environmental toolchain differ")
    toolchain_pin = proc.toolchain_identity()
    contract, transition, captured, prior, names, selected, epoch = snapshot()
    baseline = {name: read(ROOT / name) for name in names}
    need(all(pin["mode"] == 0o644 for _, pin in baseline.values()), "native publication mode differs")
    for name, (raw, _) in baseline.items():
        if name.endswith(("_archive.hex", "_direct.hex", "_sections.ld")):
            need(raw == parent_output(name, names), "retained native bytes differ from actual phase2 parent")
    physical = {name: identity(raw) for name, (raw, _) in captured.items()}
    output.mkdir(parents=True, mode=0o700)
    commands = {}
    result = {"schema": "trnm.worker-proc-public577-current-publication.v1", "status": "FAIL", "installed": False,
              "ordinary_worker_execution_qualified": False, "whole_chain_native": False,
              "production_activation": False, "aarch64_archives_refreshed": False,
              "node_archives_refreshed": False, "prior_publications": prior, "commands": commands}
    try:
        put(output / "physical-inputs.json", encoded({name: pin for name, (_, pin) in captured.items()}), 0o600)
        put(output / "source-map.json", encoded(physical), 0o600)
        put(output / "registry-source-epoch-observation.json", encoded(epoch["proof"]), 0o600)
        put(output / "registry-collection-source-gate.json", encoded(epoch["collection"]), 0o600)
        view, private_expected = private_view(output, captured, baseline, transition, epoch)
        env = dict(os.environ, PYTHONPATH=str(view), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
                   HIA_TOOLCHAIN_ROOT=str(toolchain), HIA_NATIVE_COMPILER=str(compiler),
                   HIA_NATIVE_COMPILER_SHA256=proc.COMPILER["sha256"])
        produced = output / "retained-production"
        commands["retained"] = run_command(output, "retained-fourteen",
            [sys.executable, "-B", "-m", "hia.platform.worker_registry_current_v1.collector",
             "--output", produced, "--compiler", compiler, "--toolchain-root", toolchain,
             "--workers", str(workers)], cwd=view, environment=env, timeout=7200)
        need(all(read(view / name) == value for name, value in private_expected.items()),
             "private exact source view changed during original production")
        production_raw = read(produced / "result.json")[0]
        production = history.exact_json(production_raw)
        original_names = original.output_names(contract)
        need(production["status"] == "FOURTEEN_X64_CARRIERS_EMITTED_COLLECTOR_CLOSURE_BOUND"
             and production["native_archives_byte_identical"] and set(production["files"]) == set(original_names),
             "all fourteen original native emissions are required")
        files = {name: read(produced / "publication" / name)[0] for name in original_names}
        need(all(identity(raw) == production["files"][name] for name, raw in files.items()),
             "actual retained production readback differs")
        retained_raw = read(produced / "retained-production/result.json")[0]
        retained_result = history.exact_json(retained_raw)
        need(production["retained_production"] == identity(retained_raw)
             and retained_result["status"] == "FOURTEEN_X64_CARRIERS_REBUILT_AND_BOUND"
             and retained_result["registry_current_source_binding"] == epoch["collection"]["binding"],
             "actual original native registry view binding differs")
        for name, raw in files.items():
            if name.endswith("_manifest.json") or name.endswith("_source.json"):
                value = history.exact_json(raw)
                if "sources" in value:
                    need(all(path in private_expected and pin == identity(private_expected[path][0])
                             for path, pin in value["sources"].items()),
                         "actual retained native source map differs from its execution view")
        assemble_retained(contract, files, physical, transition, identity(production_raw), epoch)
        physical_reports = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(physical_producer, output, label, module, stem, compiler,
                                  captured, baseline, commands, dict(env, PYTHONPATH=str(ROOT))): label
                       for label, module, stem in PHYSICAL}
            failures = {}
            for future in as_completed(futures):
                label = futures[future]
                try:
                    generated, proof = future.result()
                    need(label == "pipe" or not set(generated).intersection(files), "physical native output overlap")
                    files.update(generated); physical_reports[label] = proof
                except BaseException as error:
                    failures[label] = {"type": type(error).__name__, "message": str(error)}
            result["physical_failures"] = failures
            need(not failures, "actual physical producers failed: " + repr(failures))
        need(set(files) == set(names), "complete eighteen-carrier generated roster differs")
        for name, raw in files.items():
            if name.endswith(("_archive.hex", "_direct.hex", "_sections.ld")):
                need(raw == baseline[name][0], "retained native product changed")
        unchanged(captured)
        need({"identity": proc.verify_existing(), "children": children.verify_existing()} == selected
             and history.contract() == transition
             and registry.git(ROOT, "rev-parse", "HEAD").decode().strip() == epoch["head"]
             and read(compiler)[0] == compiler_raw and proc.toolchain_identity() == toolchain_pin,
             "source transition, proc publication or toolchain changed")
        need(all(read(ROOT / name) == value for name, value in baseline.items()),
             "active native destination changed during production")
        for name, raw in sorted(files.items()):
            put(output / "publication" / name, raw, baseline[name][1]["mode"])
        if install:
            original.install_files(files, baseline, captured)
            unchanged(captured)
        result.update(status="EIGHTEEN_X64_CARRIERS_EMITTED_PROC_CLOSURE_BOUND", installed=install,
                      source_count=len(physical), source_map_identity=identity(encoded(physical)),
                      files={name: identity(raw) for name, raw in sorted(files.items())},
                      source_bytes_and_modes_unchanged=True, native_archives_byte_identical=True,
                      retained_actual_production=identity(production_raw), physical_producers=physical_reports,
                      private_inverse_paths=sorted({*history.PATHS, "hia/components.json"}),
                      parent_commit=history.PARENT,
                      parent_tree=history.PARENT_TREE, source_history=history.proof(transition),
                      registry_observed_outcome_source_binding=epoch["binding"],
                      registry_execution_view_binding=epoch["collection"]["binding"],
                      registry_source_observation=identity(encoded(epoch["proof"])),
                      registry_collection_source_gate=identity(encoded(epoch["collection"])),
                      current_registry_native_qualification=False,
                      toolchain=toolchain_pin,
                      native_host={"system": platform.system(), "machine": platform.machine()})
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result["commands"] = {path.name.removesuffix(".command.json"): history.exact_json(read(path)[0])
                              for path in sorted(output.glob("*.command.json"))}
        put(output / "result.json", encoded(result), 0o600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--toolchain-root", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output, args.compiler, args.toolchain_root, workers=args.workers, install=args.install)
    print(json.dumps({"status": result["status"], "source_count": result["source_count"],
                      "generated_files": len(result["files"]), "installed": result["installed"]}))


if __name__ == "__main__":
    main()
