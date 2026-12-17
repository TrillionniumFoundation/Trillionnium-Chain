"""Independent current V33 Cargo admission with unchanged unsigned Release source domains.

The retained V1/V2/V3 guards remain at their original paths.  This namespace
admits the current graph explicitly; it never asks an old 28-package guard to
accept a new producer or changes any original module's globals.
"""
from __future__ import annotations
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import stat
import tomllib
import types

from hia.platform.release_unsigned_full_v3 import contract as retained

DONOR, ORIGINAL = retained.DONOR, retained.ORIGINAL
RUST_TREE, ORIGINAL_CONFIG_TREE = retained.RUST_TREE, retained.ORIGINAL_CONFIG_TREE
PLATFORM = retained.PLATFORM
NEW_PLATFORM = "hia/platform/release_unsigned_current_graph_v4"
SCHEMA = "trnm.release-unsigned-current-graph-domains.v4"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v3"
GRAPH_SCHEMA = "trnm.generation-local-mutation-producer-graph.v33"
CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v32.py"
CURRENT_INPUTS_IDENTITY = {
    "bytes": 26642, "sha256": "5efc111509741359da45d7cac5b1f767e8f55863e49d8f62f8bf157c6957fe97"}
RETAINED_V3 = {
    "hia/platform/release_unsigned_full_v3/contract.py": {
        "bytes": 5166, "sha256": "530aba7902112d1d2ce8e541246de761008895580dff19b3411985a3df27f1d0"},
    "hia/platform/release_unsigned_full_v3/current.py": {
        "bytes": 18778, "sha256": "0d866cef2171d7021ec0e6f80e3b49c5b6b1ec14d416e80a816716f12007621d"},
    "scripts/ci/hia_release_unsigned_full_v3.py": {
        "bytes": 20982, "sha256": "ff855f8a9039e85364228e63bb4ba7888e508143df9aac03070caa5047c20f62"},
}
OWN_FILES = (
    NEW_PLATFORM + "/__init__.py", NEW_PLATFORM + "/contract.py",
    NEW_PLATFORM + "/current.py", NEW_PLATFORM + "/README.md",
    "scripts/ci/hia_release_unsigned_full_v4.py",
    "scripts/ci/test_hia_release_unsigned_full_v4.py",
    ".github/workflows/release-unsigned-source-pair-v3.yml",
    CURRENT_INPUTS, "scripts/ci/hia_exact_ci_python.py", "scripts/ci/test_hia_exact_ci_python.py",
    "scripts/ci/hia_exact_ci_graph_v32.py",
    "scripts/ci/hia_exact_ci_graph_v33.py", "scripts/ci/test_hia_exact_ci_graph_v33.py",
)
require, identity, save, read, canonical = (
    retained.require, retained.identity, retained.save, retained.read, retained.canonical)
tooling, tools_snapshot = retained.tooling, retained.tools_snapshot
graph_admission, save_domains = retained.graph_admission, retained.save_domains


def retained_sources(root):
    root = Path(root).resolve(strict=True)
    require(Path(retained.__file__).resolve(strict=True) ==
            root / "hia/platform/release_unsigned_full_v3/contract.py",
            "Retained V3 contract came from another actual producer")
    observed = {}
    for name, expected in RETAINED_V3.items():
        observed[name] = identity(root / name)
        require(observed[name] == expected, "Unchanged retained V3 source differs: " + name)
    return observed


def legacy(root):
    """Keep the complete original helper/reader return pair unchanged."""
    retained_sources(root)
    return retained.legacy(root)


def capture_domains(root, donor, expected_head, helper):
    """Compose a new domain record around the unchanged original V3 admission."""
    preserved = retained.capture_domains(root, donor, expected_head, helper)
    sources = retained_sources(root)
    require(all(preserved["producer"]["sources"].get(name) == expected
                for name, expected in sources.items()), "V3 helper escaped the actual producer interval")
    require(all(name in preserved["producer"]["sources"] for name in OWN_FILES),
            "The complete current-graph qualification source is not committed")
    return {
        "schema": SCHEMA,
        "producer": preserved["producer"], "hia_donor": preserved["hia_donor"],
        "relation": preserved["relation"],
        "retained_v3_admission": {
            key: value for key, value in preserved.items()
            if key not in ("producer", "hia_donor", "relation")},
        "retained_v3_sources": sources,
        "qualifier_sources": {name: preserved["producer"]["sources"][name] for name in OWN_FILES},
        "old_qualification_relabelled": False, "old_module_globals_modified": False,
        "original_reference_commit": ORIGINAL, "hia_donor_commit": DONOR,
    }


def current_input_reader(root):
    """Compile the pinned current input reader from its actual source bytes."""
    root = Path(root).resolve(strict=True)
    path = root / CURRENT_INPUTS
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "Current input reader is not an ordinary actual producer file")
    raw = path.read_bytes()
    require({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == CURRENT_INPUTS_IDENTITY,
            "Current V33 input authority changed")
    module = types.ModuleType("trnm_release_v4_current_inputs")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.__file__ == str(path), "Current input authority changed its source root")
    return module


def producer_graph(root, expected_head, reader):
    require(Path(reader.__file__).resolve(strict=True) == Path(root) / CURRENT_INPUTS,
            "Current input authority belongs to another producer")
    graph, authority = reader.producer_graph(root, expected_head)
    require(graph is not None and graph["schema"] == GRAPH_SCHEMA
            and graph["workspace_members"] == 29 and graph["registry_packages"] == 162,
            "This current namespace requires the complete independently admitted V33 graph")
    return graph, authority


def load_current_inputs(path, root, expected_head, reader, graph):
    prepared, env = reader.load_inputs(path, root, expected_head)
    require(prepared["schema"] == INPUT_SCHEMA and prepared["producer_graph"] == graph
            and prepared["workspace_members"] == 29,
            "Current Release received another input qualification namespace")
    return prepared, env


def validate_current_metadata(root, graph, metadata, env, authority):
    require(graph["schema"] == GRAPH_SCHEMA and graph["workspace_members"] == 29,
            "Missing the independently admitted current V33 graph")
    require(Path(authority.__file__).resolve(strict=True) ==
            Path(root) / "scripts/ci/hia_exact_ci_graph_v33.py",
            "Current metadata authority belongs to another producer")
    return authority.validate_metadata(root, graph, metadata, env["CARGO_HOME"])


def metadata_command_snapshot(root, output, cargo, metadata):
    """Bind the actual complete metadata to its original command and raw bytes."""
    directory = output / "commands/complete-locked-metadata"
    command = read(directory / "command.json")
    raw = (directory / "stdout.raw").read_bytes()
    stderr = (directory / "stderr.raw").read_bytes()
    executable = Path(cargo).resolve(strict=True)
    require(command["argv"] == [str(executable), "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", str(root / "trillionnium/Cargo.toml")]
            and command["cwd"] == str(root / "trillionnium")
            and command["exit_code"] == 0 and command["timed_out"] is False
            and command["timeout_seconds"] == 60
            and command["tool_before"] == command["tool_after"] == identity(executable)
            and command["stdout"] == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            and command["stderr"] == {"bytes": len(stderr), "sha256": hashlib.sha256(stderr).hexdigest()},
            "Actual current Cargo metadata command or output changed")
    require(read(directory / "stdout.raw") == metadata,
            "The current graph was not the complete retained actual Cargo output")
    return {leaf: identity(directory / leaf) for leaf in ("command.json", "stdout.raw", "stderr.raw")}


def registry_snapshot(root, metadata, directory, env, graph, authority):
    """Keep complete graph checks plus the original full cached-source/archive reader."""
    current_metadata = validate_current_metadata(root, graph, metadata, env, authority)
    lock = (root / "trillionnium/Cargo.lock").read_bytes()
    require({"bytes": len(lock), "sha256": hashlib.sha256(lock).hexdigest()} == graph["producer_lock"],
            "Current lock differs from the complete admitted graph")
    locked = {(row["name"], row["version"]): row
              for row in tomllib.loads(lock.decode())["package"]}
    packages = {(row["name"], row["version"]): row for row in metadata["packages"]}
    require(set(packages) <= set(locked) and len(packages) == len(metadata["packages"])
            and all(row["source"] == locked[key].get("source") for key, row in packages.items()),
            "Current resolved graph differs from the complete admitted lock")
    home = Path(env["CARGO_HOME"]).resolve(strict=True)
    for row in packages.values():
        if row["source"] is not None:
            require(row["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                    and Path(row["manifest_path"]).resolve(strict=True).is_relative_to(home / "registry/src"),
                    "Resolved dependency has a foreign source")
    gate = importlib.import_module("hia.tests.test_worker_commitment_hash")
    require(Path(gate.__file__).resolve(strict=True) == root / "hia/tests/test_worker_commitment_hash.py",
            "Original dependency source reader came from another producer")
    directory.mkdir(parents=True, exist_ok=True)
    resolved = gate.registry_inputs(metadata, lock, directory)
    archives = {}
    for (name, version), row in locked.items():
        if "source" not in row:
            continue
        require(row["source"] == "registry+https://github.com/rust-lang/crates.io-index",
                "Locked dependency has a foreign source")
        label = name + "-" + version + ".crate"
        paths = list((home / "registry/cache").glob("*/" + label))
        require(len(paths) == 1 and identity(paths[0])["sha256"] == row["checksum"],
                "Actual official locked archive differs: " + label)
        retained_archive = directory / label
        if not retained_archive.exists():
            shutil.copyfile(paths[0], retained_archive)
        require(identity(retained_archive) == identity(paths[0]),
                "Retained official locked archive differs: " + label)
        archives[label] = identity(retained_archive)
    require(len(archives) == 162 and len(resolved) == 157,
            "Complete current locked or active registry roster changed")
    return {"schema": "trnm.release-unsigned-current-registry.v4",
            "all_locked_archives": archives, "resolved_registry_sources": resolved,
            "actual_default_metadata": current_metadata,
            "current_producer_graph": graph,
            "original_registry_source_reader_unchanged": True,
            "original_28_package_admission_modified": False}
