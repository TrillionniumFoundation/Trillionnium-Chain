"""Fresh V63 source admission retaining every unsigned Release execution obligation.

The actual C1 checkout is a separate graph baseline. Native donor/original domains
and V1-V6 sources remain independent and unchanged.
"""
from __future__ import annotations
import hashlib
import importlib
import json
import os
import re
import subprocess
from pathlib import Path
import shutil
import stat
import tomllib
import types

from hia.platform.release_unsigned_full_v3 import contract as retained

DONOR, ORIGINAL = retained.DONOR, retained.ORIGINAL
RUST_TREE, ORIGINAL_CONFIG_TREE = retained.RUST_TREE, retained.ORIGINAL_CONFIG_TREE
PLATFORM = retained.PLATFORM
NEW_PLATFORM = "hia/platform/release_unsigned_current_graph_v7"
SCHEMA = "trnm.release-unsigned-current-graph-domains.v7"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v9"
GRAPH_SCHEMA = "trnm.current-native-input-source-graph.v63"
CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v63.py"
CURRENT_BRIDGE = "scripts/ci/hia_exact_current_graph_v63.py"
CURRENT_GRAPH = "scripts/ci/hia_exact_ci_graph_v63.py"
METADATA_SCHEMA = "trnm.current-native-input-default-metadata.v63"
BASELINE_ENV = "TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT"
BASELINE_COMMIT = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
BASELINE_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
SELECTED_GRAPHS = {
    "current_executor_profile_only": ("executor-profile-only", "trnm-executor", False),
    "current_executor_native_both": ("executor-native-both", "trnm-executor", True),
    "current_bench_profile_only": ("bench-profile-only", "trnm-bench", False),
    "current_bench_native_both": ("bench-native-both", "trnm-bench", True),
}
GRAPH_KEYS = frozenset(period + "_" + family + "_" + mode
    for period in ("old", "current") for family in ("workspace", "fuzz") for mode in ("default", "all")) | frozenset(SELECTED_GRAPHS)
RETAINED_V3 = {
    "hia/platform/release_unsigned_full_v3/contract.py": {
        "bytes": 5166, "sha256": "530aba7902112d1d2ce8e541246de761008895580dff19b3411985a3df27f1d0"},
    "hia/platform/release_unsigned_full_v3/current.py": {
        "bytes": 18778, "sha256": "0d866cef2171d7021ec0e6f80e3b49c5b6b1ec14d416e80a816716f12007621d"},
    "scripts/ci/hia_release_unsigned_full_v3.py": {
        "bytes": 20982, "sha256": "ff855f8a9039e85364228e63bb4ba7888e508143df9aac03070caa5047c20f62"},
}
RETAINED_V4 = {'hia/platform/release_unsigned_current_graph_v4/__init__.py': {'bytes': 80, 'sha256': '12b5b43d2ada8c982615136a9aac79a8af6cfa36d0d411347bbf95a87da25bee'}, 'hia/platform/release_unsigned_current_graph_v4/contract.py': {'bytes': 10681, 'sha256': '3ecd5a17da417163e20e287cf8110e5221a568cf2141efa26b3817ac9a161bc6'}, 'hia/platform/release_unsigned_current_graph_v4/current.py': {'bytes': 19212, 'sha256': '1307442c4dbee4bd7751ecdf4641fe3ec7143b472a883ad83d99e1d5bae44c2a'}, 'hia/platform/release_unsigned_current_graph_v4/README.md': {'bytes': 5317, 'sha256': 'd70cd1a949b8915a21ab269e954f9b54bcca5a8bab2e85ae54834b3c0c455e1c'}, 'scripts/ci/hia_release_unsigned_full_v4.py': {'bytes': 24441, 'sha256': '40ddc340b1e70a50f9a9047b56cb472b348317dbfa6a6e4d9a3c2dffedbb37be'}, 'scripts/ci/test_hia_release_unsigned_full_v4.py': {'bytes': 18646, 'sha256': '40e81115b8980c54c38760b017e0595c9746359aa0fca413064beafe02ee7d07'}}
RETAINED_PUBLIC_V5 = {'hia/platform/release_unsigned_current_graph_v5/README.md': {'bytes': 3237, 'sha256': '8dd12247c6b1608ff5074d537a6e67e05424bdffaf4273adeed1e59da1ce79b9'}, 'hia/platform/release_unsigned_current_graph_v5/__init__.py': {'bytes': 61, 'sha256': 'a7ae5baece81472dbca765d47207a2bfe1e599dd0688bbd69c8af26511d0e4ca'}, 'hia/platform/release_unsigned_current_graph_v5/contract.py': {'bytes': 9632, 'sha256': '845214f43883891b571de0cb2030b444c0744fec500f1c1aae69eb7232ecb2c7'}, 'hia/platform/release_unsigned_current_graph_v5/current.py': {'bytes': 159, 'sha256': 'b01f13ce53462ce11e65fc2d9ac1ef7fa6734e44d03800b4b718f675ed753f0a'}, 'scripts/ci/hia_release_unsigned_full_v5.py': {'bytes': 366, 'sha256': '31b88cde3846bf23d1581d6dae58e14a5687e9142a62b47a0c117533f41d1b6e'}, 'scripts/ci/test_hia_release_unsigned_full_v5.py': {'bytes': 7958, 'sha256': '1589d113da8c68c521c0a3a0df65bb575cef8fab4a97b6e20a4fa29acdb0b171'}, '.github/workflow-history/exact-source-v1/release-unsigned-current-graph-v5.yml': {'bytes': 8640, 'sha256': 'f7c8e336a29ec496ec8b2bc9224aec199d8ea00a75413c9250a816ba74ab376a'}}
PUBLIC_V5_HEAD = "dca41bf0a11451e7e19f01f49708eae26124713a"
RETAINED_V6 = {
    "hia/platform/release_unsigned_current_graph_v6/__init__.py": {
        "bytes": 73,
        "sha256": "f248f57ac73280d105f015658a8b5cd99bdc34e89ecbde1f0ed0732ce7727a4f"
    },
    "hia/platform/release_unsigned_current_graph_v6/contract.py": {
        "bytes": 14070,
        "sha256": "5c59b6d21efeb469ffaa20251336d00b0dc942f811ee5644604c2c28e119fb62"
    },
    "hia/platform/release_unsigned_current_graph_v6/current.py": {
        "bytes": 19213,
        "sha256": "c03a7a81fb9bdedf638086bfcd7ac110cdcd68746f80d48ec4797ba7586fbe4e"
    },
    "hia/platform/release_unsigned_current_graph_v6/README.md": {
        "bytes": 2498,
        "sha256": "07619205ce2edbb2c1242a068ba48994398e6488868efe6b6921d8c8fc3fbe2b"
    },
    "scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py": {
        "bytes": 24448,
        "sha256": "5cecb04507f9cb01c6c8198b6643614226e19aaa72e602023124b57920e1a085"
    },
    "scripts/ci/test_hia_release_unsigned_current_v6.py": {
        "bytes": 14986,
        "sha256": "22dba92db32f9bbba85ee4da866b04d7ecf600f95e1d7adf7ee9c6407d851f5c"
    }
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
    'scripts/ci/hia_current_graph_compat_v37.py',
    'scripts/ci/test_hia_current_graph_compat_v37.py',
    'scripts/ci/hia_exact_ci_graph_v37.py',
    'scripts/ci/test_hia_exact_ci_graph_v37.py',
    'scripts/ci/test_hia_exact_ci_inputs_v37.py',
)
OWN_FILES = (*OWN_FILES, *RETAINED_V4, *RETAINED_PUBLIC_V5,
    "scripts/ci/hia_current_profile_v42.py", "scripts/ci/hia_current_profiles_v42.json",
    "scripts/ci/hia_current_profile_adapters_v42.json",
    "scripts/ci/hia_current_graph_compat_v42.py",
    "scripts/ci/hia_exact_ci_graph_v42.py", "scripts/ci/test_hia_exact_ci_graph_v42.py",
    "scripts/ci/test_hia_release_unsigned_current_v6.py",
    ".github/workflows/hia-current-profiles-v42.yml",
    "scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py")
OWN_FILES = tuple(dict.fromkeys((*OWN_FILES, *RETAINED_V6,
    CURRENT_BRIDGE, CURRENT_GRAPH,
    "scripts/ci/run_current_profile_v63_release_unsigned_current_v7.py",
    "scripts/ci/test_hia_release_unsigned_current_v7.py",
    NEW_PLATFORM + "/source-transition.json")))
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
    for name, expected in {**RETAINED_V3, **RETAINED_V4, **RETAINED_PUBLIC_V5, **RETAINED_V6}.items():
        observed[name] = identity(root / name)
        require(observed[name] == expected, "Unchanged retained Release source differs: " + name)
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
        "retained_v3_v4_sources": sources,
        "retained_public_v5_sources": {name: sources[name] for name in RETAINED_PUBLIC_V5},
        "public_v5_historical_head": PUBLIC_V5_HEAD,
        "retained_current_v6_sources": {name: sources[name] for name in RETAINED_V6},
        "required_graph_baseline_commit": BASELINE_COMMIT,
        "required_graph_baseline_tree": BASELINE_TREE,
        "qualifier_sources": {name: preserved["producer"]["sources"][name] for name in OWN_FILES},
        "old_qualification_relabelled": False, "old_module_globals_modified": False,
        "original_reference_commit": ORIGINAL, "hia_donor_commit": DONOR,
    }


def canonical_value(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def data_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def same_value(left, right):
    return canonical_value(left) == canonical_value(right)


def _pin(value):
    require(type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] >= 0
            and type(value["sha256"]) is str
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
            "Exact byte-count/SHA256 identity required")
    return value


def validate_graph_descriptor(graph):
    """Validate readback structure; fresh V63 binding supplies actual authority."""
    fields = {"schema", "source_root", "expected_head", "source_tree",
              "historical_commit", "historical_tree", "historical_root",
              "authority", "normalized_graph_archive", "full_source_binding",
              "reader_closure", "default_normalized_graph", "producer_lock",
              "workspace_members", "locked_registry_packages", "resolved_registry_packages",
              "native_execution_qualified", "whole_chain_native", "graph_keys",
              "normalized_graphs", "selected_consumers", "authority_graph_count",
              "metadata_capture_contract"}
    require(type(graph) is dict and set(graph) == fields
            and graph["schema"] == GRAPH_SCHEMA
            and graph["historical_commit"] == BASELINE_COMMIT
            and graph["historical_tree"] == BASELINE_TREE,
            "Release V7 requires the exact V63 descriptor and genuine C1 baseline")
    for key in ("expected_head", "source_tree"):
        require(type(graph[key]) is str and re.fullmatch(r"[0-9a-f]{40}", graph[key]) is not None,
                "Exact committed current graph identity required")
    for key in ("source_root", "historical_root"):
        value = graph[key]
        require(type(value) is str and Path(value).is_absolute()
                and Path(value).as_posix() == value and ".." not in Path(value).parts,
                "Canonical actual graph source roots required")
    source, baseline = Path(graph["source_root"]), Path(graph["historical_root"])
    require(source != baseline and not source.is_relative_to(baseline)
            and not baseline.is_relative_to(source), "Independent C1 graph baseline required")
    for key, expected in (("workspace_members", 30), ("locked_registry_packages", 162),
                          ("resolved_registry_packages", 157), ("authority_graph_count", 12)):
        require(type(graph[key]) is int and graph[key] == expected,
                "Current graph integer roster differs: " + key)
    require(graph["native_execution_qualified"] is False and graph["whole_chain_native"] is False,
            "Source graph admission cannot claim native execution")
    require(type(graph["graph_keys"]) is list and graph["graph_keys"] == sorted(GRAPH_KEYS)
            and type(graph["normalized_graphs"]) is dict
            and set(graph["normalized_graphs"]) == GRAPH_KEYS,
            "All twelve graph identities are required")
    for pin in graph["normalized_graphs"].values():
        _pin(pin)
    for key in ("authority", "normalized_graph_archive", "full_source_binding",
                "default_normalized_graph", "producer_lock"):
        _pin(graph[key])
    require(same_value(graph["default_normalized_graph"],
                       graph["normalized_graphs"]["current_workspace_default"]),
            "Default graph identity differs from complete authority")
    require(type(graph["reader_closure"]) is dict and graph["reader_closure"],
            "Complete executed reader closure required")
    for name, pin in graph["reader_closure"].items():
        canonical(name)
        _pin(pin)
    require(type(graph["selected_consumers"]) is dict
            and set(graph["selected_consumers"]) == set(SELECTED_GRAPHS),
            "All four selected consumer graph roles are required")
    for key, (role, consumer, both) in SELECTED_GRAPHS.items():
        wanted = "local:crates/" + consumer + "@0.1.0"
        expected = {"role": role, "consumer": consumer,
                    "normalized_graph": graph["normalized_graphs"][key],
                    "resolve_root": wanted, "workspace_default_members": [wanted],
                    "executor_features": ["hia-profile-native"] + (["hia-schedule-native"] if both else [])}
        require(same_value(graph["selected_consumers"][key], expected),
                "Selected consumer role/feature identity differs: " + key)
    require(same_value(graph["metadata_capture_contract"],
                       {"metadata_commands": 12, "tool_version_commands": 2, "raw_streams": 28}),
            "Complete authority capture scope differs")
    canonical_value(graph)
    return {"input_schema": INPUT_SCHEMA, "graph_schema": GRAPH_SCHEMA,
            "metadata_schema": METADATA_SCHEMA, "data_only_readback": True}


def _git(root, *arguments):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *arguments],
        cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)


def _committed_source(root, expected_head, name):
    path = root / name
    before = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1 and before.st_size <= 8 << 20,
            "Ordinary committed input admission source required")
    raw = path.read_bytes()
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                            value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    require(stamp(path.lstat()) == stamp(before) and len(raw) == before.st_size,
            "Current input source changed during read")
    entries = [row for row in _git(root, "ls-tree", "-z", expected_head, "--", name).split(b"\0") if row]
    require(len(entries) == 1, "Unique committed current input source required")
    header, filename = entries[0].split(b"\t", 1)
    mode, kind, oid = header.decode().split()
    observed = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                            usedforsecurity=False).hexdigest()
    require(filename.decode() == name and kind == "blob" and mode in ("100644", "100755")
            and observed == oid and bool(before.st_mode & 0o111) == (mode == "100755"),
            "Current input source bytes or executable mode differ from actual Git")
    return raw


def current_input_reader(root, expected_head):
    """Load current inputs from the real triggering Git object without cached pyc."""
    root = Path(root).resolve(strict=True)
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and _git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Immutable actual current producer head required")
    raw = _committed_source(root, expected_head, CURRENT_INPUTS)
    module = types.ModuleType("release_unsigned_v7_current_inputs")
    module.__file__ = str(root / CURRENT_INPUTS)
    module.__package__ = ""
    exec(compile(raw, module.__file__, "exec", dont_inherit=True), module.__dict__)
    require(module.__file__ == str(root / CURRENT_INPUTS) and module.SCHEMA == INPUT_SCHEMA
            and module.BASELINE_ENV == BASELINE_ENV
            and all(callable(getattr(module, name, None)) for name in
                    ("source_snapshot", "producer_graph", "load_inputs",
                     "revalidate_producer_graph", "validate_producer_metadata"))
            and _committed_source(root, expected_head, CURRENT_INPUTS) == raw,
            "Current V63 input reader source or public contract changed")
    return module


def baseline_checkout(root, baseline_root):
    root, baseline = Path(root).resolve(strict=True), Path(baseline_root).resolve(strict=True)
    require(root != baseline and not root.is_relative_to(baseline)
            and not baseline.is_relative_to(root), "Separate genuine C1 checkout required")
    require(_git(baseline, "rev-parse", "HEAD").decode().strip() == BASELINE_COMMIT
            and _git(baseline, "rev-parse", "HEAD^{tree}").decode().strip() == BASELINE_TREE,
            "Release V7 baseline is not the genuine C1 commit/tree")
    return baseline


def producer_graph(root, expected_head, baseline_root):
    reader = current_input_reader(root, expected_head)
    baseline = baseline_checkout(root, baseline_root)
    graph, _ = reader.producer_graph(root, expected_head, baseline)
    validate_graph_descriptor(graph)
    require(graph["source_root"] == str(Path(root).resolve(strict=True))
            and graph["expected_head"] == expected_head
            and graph["historical_root"] == str(baseline),
            "Current Release graph belongs to another source/baseline")
    return graph


def revalidate_current_graph(root, expected_head, graph, baseline_root):
    validate_graph_descriptor(graph)
    baseline = baseline_checkout(root, baseline_root)
    reader = current_input_reader(root, expected_head)
    after = reader.revalidate_producer_graph(root, expected_head, graph, baseline)
    require(same_value(after, graph) and graph["historical_root"] == str(baseline),
            "Complete current Release graph changed")
    return after


def load_current_inputs(path, root, expected_head, graph):
    validate_graph_descriptor(graph)
    reader = current_input_reader(root, expected_head)
    baseline = baseline_checkout(root, graph["historical_root"])
    prepared, env = reader.load_inputs(path, root, expected_head)
    require(type(prepared) is dict and prepared.get("schema") == INPUT_SCHEMA
            and prepared.get("status") == "PASS" and prepared.get("expected_head") == expected_head
            and same_value(prepared.get("producer_graph"), graph)
            and type(prepared.get("workspace_members")) is int
            and prepared["workspace_members"] == graph["workspace_members"]
            and prepared.get("graph_baseline_root") == str(baseline)
            and env.get(BASELINE_ENV) == str(baseline),
            "Prepared V9 inputs belong to another complete V63 source graph")
    validate_current_metadata_report(graph, prepared["producer_metadata"])
    return prepared, env


def validate_current_metadata(root, graph, metadata, env):
    validate_graph_descriptor(graph)
    baseline = baseline_checkout(root, graph["historical_root"])
    reader = current_input_reader(root, graph["expected_head"])
    observed = reader.validate_producer_metadata(
        root, graph["expected_head"], graph, metadata, env["CARGO_HOME"], baseline)
    validate_current_metadata_report(graph, observed)
    return observed


def validate_current_metadata_report(graph, observation):
    """Readback binds exact V63 typed values; actual admission remains fresh."""
    selected = validate_graph_descriptor(graph)
    fields = {"schema", "expected_head", "source_graph", "normalized_graph",
              "workspace_members", "resolved_registry_packages", "locked_registry_packages",
              "locked_archives", "metadata_value_verified", "raw_command_receipt_required",
              "registry_extracted_sources_verified", "native_execution_qualified"}
    require(type(observation) is dict and set(observation) == fields
            and observation["schema"] == METADATA_SCHEMA
            and observation["expected_head"] == graph["expected_head"]
            and same_value(observation["source_graph"], data_identity(canonical_value(graph)))
            and same_value(observation["normalized_graph"], graph["default_normalized_graph"]),
            "Exact current graph/default metadata identity pair required")
    for key in ("workspace_members", "resolved_registry_packages", "locked_registry_packages"):
        require(type(observation[key]) is int and observation[key] == graph[key],
                "Current metadata integer roster differs: " + key)
    require(observation["metadata_value_verified"] is True
            and observation["raw_command_receipt_required"] is True
            and observation["registry_extracted_sources_verified"] is False
            and observation["native_execution_qualified"] is False,
            "Metadata receipt scope or qualification flags differ")
    require(type(observation["locked_archives"]) is dict
            and len(observation["locked_archives"]) == graph["locked_registry_packages"],
            "Complete official locked archive identities required")
    for name, pin in observation["locked_archives"].items():
        canonical(name)
        require("/" not in name and name.endswith(".crate"), "Canonical official archive name required")
        _pin(pin)
    return selected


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
            and type(command["exit_code"]) is int and command["exit_code"] == 0
            and command["timed_out"] is False
            and command["timeout_seconds"] == 60
            and command["tool_before"] == command["tool_after"] == identity(executable)
            and command["stdout"] == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            and command["stderr"] == {"bytes": len(stderr), "sha256": hashlib.sha256(stderr).hexdigest()},
            "Actual current Cargo metadata command or output changed")
    require(read(directory / "stdout.raw") == metadata,
            "The current graph was not the complete retained actual Cargo output")
    return {leaf: identity(directory / leaf) for leaf in ("command.json", "stdout.raw", "stderr.raw")}


def registry_snapshot(root, metadata, directory, env, graph):
    """Keep complete graph checks plus the original full cached-source/archive reader."""
    current_metadata = validate_current_metadata(root, graph, metadata, env)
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
    return {"schema": "trnm.release-unsigned-current-registry.v7",
            "all_locked_archives": archives, "resolved_registry_sources": resolved,
            "actual_default_metadata": current_metadata,
            "current_producer_graph": graph,
            "original_registry_source_reader_unchanged": True,
            "original_28_package_admission_modified": False}
