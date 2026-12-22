"""Current V49 / inputs.v9 admission with unchanged unsigned Release obligations.

The complete V6 source domain and its V42 readers retain their bytes and refusal
semantics. Two reviewed inactive Worker feature declarations do not qualify
Worker execution or relabel any historical native result.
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
from scripts.ci import hia_current_graph_compat_v49 as compat
from scripts.ci import hia_current_profile_v49 as current_profile

DONOR, ORIGINAL = retained.DONOR, retained.ORIGINAL
RUST_TREE, ORIGINAL_CONFIG_TREE = retained.RUST_TREE, retained.ORIGINAL_CONFIG_TREE
PLATFORM = retained.PLATFORM
NEW_PLATFORM = "hia/platform/release_unsigned_current_graph_v7"
SCHEMA = "trnm.release-unsigned-current-graph-domains.v7"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v9"
GRAPH_SCHEMA = "trnm.worker-decisions-producer-graph.v49"
CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v49.py"
CURRENT_INPUTS_IDENTITY = {'bytes': 28636, 'sha256': 'daba9382fcb0c462effdb2a5b39b79bff5234401f68a866c0b20ea13ee805c57'}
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
RETAINED_V6_HEAD = "d077af73296b4e61f07aff93afbcd64073fa36ed"
RETAINED_V6 = {'hia/platform/release_unsigned_current_graph_v6/__init__.py': {'bytes': 73,
                                                                'sha256': 'f248f57ac73280d105f015658a8b5cd99bdc34e89ecbde1f0ed0732ce7727a4f'},
 'hia/platform/release_unsigned_current_graph_v6/contract.py': {'bytes': 14070,
                                                                'sha256': '5c59b6d21efeb469ffaa20251336d00b0dc942f811ee5644604c2c28e119fb62'},
 'hia/platform/release_unsigned_current_graph_v6/current.py': {'bytes': 19213,
                                                               'sha256': 'c03a7a81fb9bdedf638086bfcd7ac110cdcd68746f80d48ec4797ba7586fbe4e'},
 'hia/platform/release_unsigned_current_graph_v6/README.md': {'bytes': 2498,
                                                              'sha256': '07619205ce2edbb2c1242a068ba48994398e6488868efe6b6921d8c8fc3fbe2b'},
 'scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py': {'bytes': 24448,
                                                                       'sha256': '5cecb04507f9cb01c6c8198b6643614226e19aaa72e602023124b57920e1a085'},
 'scripts/ci/test_hia_release_unsigned_current_v6.py': {'bytes': 14986,
                                                        'sha256': '22dba92db32f9bbba85ee4da866b04d7ecf600f95e1d7adf7ee9c6407d851f5c'},
 'scripts/ci/hia_current_profile_v42.py': {'bytes': 21984,
                                           'sha256': '75228031e5b26e9b2dbda20df97ea621f57627a93328c6d5cd44c27be71d1726'},
 'scripts/ci/hia_current_profiles_v42.json': {'bytes': 35790,
                                              'sha256': '6134cc2c9231b88a6b4c1b208f30191525a4dbf91514e373d6e2ef158561ad19'},
 'scripts/ci/hia_current_profile_adapters_v42.json': {'bytes': 179323,
                                                      'sha256': '4c584560942cf545252fe00af69c541d2a0556ed423c8005a2ae6a291114248a'},
 'scripts/ci/hia_current_graph_compat_v42.py': {'bytes': 7850,
                                                'sha256': '3b7aebeb98de480e597f50384fda266171392a0e30ce5a4e8b6ec207492e6584'},
 'scripts/ci/hia_exact_ci_graph_v42.py': {'bytes': 15217,
                                          'sha256': '0580067ab340239309ea42b10cf0cb8433bdce6c7f79280c79223b532213396c'},
 'scripts/ci/hia_exact_ci_inputs_v42.py': {'bytes': 27909,
                                           'sha256': 'ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415'}}
WORKER_FEATURE_DECLARATIONS = {
    "trillionnium/crates/trnm-worker-agent/Cargo.toml": {
        "worker-decisions-candidate": [
            "dep:trnm-worker-task-state-boundary",
            "trnm-worker-task-state-boundary/decisions-candidate",
        ]},
    "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml": {
        "decisions-candidate": []},
}
INACTIVE_WORKER_FEATURE_DECLARATIONS = {
    "trnm-worker-agent": WORKER_FEATURE_DECLARATIONS[
        "trillionnium/crates/trnm-worker-agent/Cargo.toml"],
    "trnm-worker-task-state-boundary": WORKER_FEATURE_DECLARATIONS[
        "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml"],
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
    "scripts/ci/hia_current_profile_v49.py", "scripts/ci/hia_current_profiles_v49.json",
    "scripts/ci/hia_current_profile_adapters_v49.json",
    "scripts/ci/hia_current_graph_compat_v49.py",
    "scripts/ci/hia_exact_ci_graph_v49.py", "scripts/ci/test_hia_exact_ci_graph_v49.py",
    "scripts/ci/test_hia_exact_ci_inputs_v49.py",
    "scripts/ci/test_hia_release_unsigned_current_v7.py",
    "scripts/ci/run_current_profile_v49_release_unsigned_current_v7.py")))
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
        "retained_v6_sources": {name: sources[name] for name in RETAINED_V6},
        "retained_v6_historical_head": RETAINED_V6_HEAD,
        "qualifier_sources": {name: preserved["producer"]["sources"][name] for name in OWN_FILES},
        "old_qualification_relabelled": False, "old_module_globals_modified": False,
        "original_reference_commit": ORIGINAL, "hia_donor_commit": DONOR,
    }


def reviewed_worker_feature_declarations(graph):
    """Exact source declarations; this does not execute their native profile."""
    require(type(graph) is dict and graph.get("schema") == GRAPH_SCHEMA,
            "Current V7 Release requires its exact V49 graph")
    require(graph.get("worker_feature_declarations") == WORKER_FEATURE_DECLARATIONS
            and graph.get("worker_candidate_features_enabled") is False,
            "Current V7 Release requires exactly the two inactive Worker declarations")
    return graph["worker_feature_declarations"]


def current_input_reader(root, expected_head):
    """Bind the new actual reader to the exact triggering Git checkout."""
    require(Path(compat.__file__).resolve(strict=True) ==
            Path(root).resolve(strict=True) / "scripts/ci/hia_current_graph_compat_v49.py",
            "Current graph pair authority belongs to another producer")
    require(CURRENT_INPUTS_IDENTITY == compat.V49_READER_IDENTITY,
            "The separate V49 reader pin was changed")
    return compat.load_reader(root, expected_head)


def producer_graph(root, expected_head, reader):
    require(Path(reader.__file__).resolve(strict=True) == Path(root) / CURRENT_INPUTS,
            "Current input authority belongs to another producer")
    graph, authority = reader.producer_graph(root, expected_head)
    reviewed_worker_feature_declarations(graph)
    compat.require_authority(root, graph, authority)
    return graph, authority


def load_current_inputs(path, root, expected_head, reader, graph):
    require(Path(reader.__file__).resolve(strict=True) == Path(root) / CURRENT_INPUTS,
            "The actual current Release input reader belongs to another source")
    reviewed_worker_feature_declarations(graph)
    prepared, env = current_profile.load_inputs("release-unsigned-current-v6", path, root, expected_head)
    require(type(prepared) is dict and prepared.get("schema") == INPUT_SCHEMA,
            "Current V7 Release requires genuine exact inputs.v9")
    compat.input_profile(prepared, graph)
    validate_current_metadata_report(graph, prepared.get("producer_metadata"))
    return prepared, env


def validate_current_metadata(root, graph, metadata, env, authority):
    compat.require_authority(root, graph, authority)
    observed = authority.validate_metadata(root, graph, metadata, env['CARGO_HOME'])
    validate_current_metadata_report(graph, observed)
    return observed


def validate_current_metadata_report(graph, observation):
    """Bind exact new declarations to the actual inactive default observation."""
    reviewed_worker_feature_declarations(graph)
    require(type(observation) is dict
            and observation.get("worker_candidate_features_enabled") is False
            and type(observation.get("actual_inactive_feature_declarations")) is dict
            and observation["actual_inactive_feature_declarations"].get("v49")
                == INACTIVE_WORKER_FEATURE_DECLARATIONS,
            "Current V7 Release metadata omitted or enabled the reviewed Worker declarations")
    return compat.metadata_profile(graph, observation)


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
    return {"schema": "trnm.release-unsigned-current-registry.v7",
            "all_locked_archives": archives, "resolved_registry_sources": resolved,
            "actual_default_metadata": current_metadata,
            "current_producer_graph": graph,
            "original_registry_source_reader_unchanged": True,
            "original_28_package_admission_modified": False}
