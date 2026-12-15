"""Exact current, frozen-HIA and original-Rust domains for unsigned qualification v2.

This file does not normalize a legacy graph, replace a producer path, or modify
the original generator. The old builder's documented --repository argument is
the only selection mechanism for the distinct historical HIA donor.
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tomllib

DONOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
ORIGINAL = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
RUST_TREE = "590c080d68b458b7cfc574ed368bb7bfc271a63c"
ORIGINAL_CONFIG_TREE = "00f3fa4911d2e27aa759361dc87c4533efd0963e"
PLATFORM = "hia/platform/release_unsigned_full_v1"
NEW_PLATFORM = "hia/platform/release_unsigned_full_v2"
SOURCE = "hia/src/release_bundle/release_unsigned_full_v1.hepta"
GRAPH = "hia/components.json"
GRAPH_ID = {"bytes": 1016868, "sha256": "ddac130097d10d3cde9a4e4ceb3b78d0d15a787595834978003aad3a5157d8cd"}
SOURCE_ID = {"bytes": 205890, "sha256": "69c05ac16f4cd3708f392d4815bb4ca1f71e00f8953a9e2bb745c69db0a566b2"}
BINDING_ID = {"bytes": 11993, "sha256": "fe56c3a8cbaf3fe451c2fea4b82a559ab78cb9d108fe880b8c4b612c7882d447"}
BOOTSTRAP_PINS = {
    "scripts/ci/hia_exact_ci_inputs.py":
        (21176, "6258dfafe4cb04eff073b6bf374a34d3c66aa69186f56af27c7eb72ce1cdf7bc"),
    "scripts/ci/hia_release_unsigned_full_v1.py":
        (20977, "9f20ed571ac3424bc4218da3dafe430464e572e32ad4f8961e2dc3e294db2c4f"),
}
# These original sources are checked against genuine donor Git blobs as well
# as their actual current bytes. The full active producer/donor maps bind the
# remaining transitive source and data files without claiming archived payloads.
LEGACY_FILES = (
    "scripts/ci/hia_exact_ci_inputs.py",
    "scripts/ci/hia_exact_ci_compiler.py",
    "scripts/ci/hia_release_unsigned_full_v1.py",
    "hia/tools/generate_release_unsigned_full_v1.py",
    "hia/tools/toolchain.py",
    "hia/toolchain.lock.json",
    "hia/tools/ml_dsa_original.py",
    "hia/tools/generate_worker_commitment_hash.py",
    "hia/tests/native_support.py",
    "hia/tests/original_locked_graph.py",
    "hia/tests/test_worker_audit_active_scope.py",
    "hia/tests/test_worker_commitment_hash.py",
    "hia/platform/auth_delta_candidate/run_signed_h1.py",
    "hia/platform/worker_private_consumer_source_v2/contract.py",
    "hia/platform/worker_private_consumer_source_v2/snapshot.py",
    "hia/platform/worker_private_consumer_v3/transform.py",
    "hia/platform/worker_private_consumer_v3_qualification/contract.py",
) + tuple(PLATFORM + "/" + name for name in (
    "build.py", "run_reference.py", "observe.py", "fixtures.py",
    "reference.rs", "source-binding.json",
))
OWN_FILES = (
    NEW_PLATFORM + "/contract.py",
    NEW_PLATFORM + "/README.md",
    "scripts/ci/hia_release_unsigned_full_v2.py",
)


def require(okay, message):
    if not okay:
        raise ValueError(message)


def identity(path):
    value, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            value.update(block)
            size += len(block)
    return {"bytes": size, "sha256": value.hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "Duplicate JSON field")
        return result
    def finite(token):
        value = float(token)
        require(math.isfinite(value), "Non-finite JSON number")
        return value
    def nonfinite(token):
        raise ValueError("Non-finite JSON constant: " + token)
    return json.loads(Path(path).read_text(), object_pairs_hook=unique,
                      parse_float=finite, parse_constant=nonfinite)


def canonical_json(value):
    """Retain JSON scalar types: true, 1 and 1.0 have distinct bytes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def canonical(name):
    require(isinstance(name, str), "Non-string source path")
    path = PurePosixPath(name)
    require(name and not path.is_absolute() and path.as_posix() == name
            and name != "." and ".." not in path.parts
            and not any(char in name for char in "\\\r\n\0"), "Noncanonical source path")
    return name


def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "Missing bound Python source")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve() == Path(path).resolve(),
            "Python module came from another source")
    return module


def legacy(root):
    for name, (size, digest) in BOOTSTRAP_PINS.items():
        require(identity(root / name) == {"bytes": size, "sha256": digest},
                "Frozen qualification helper changed: " + name)
    helper = module_at("unsigned_v2_exact_inputs", root / "scripts/ci/hia_exact_ci_inputs.py")
    previous = module_at("unsigned_v2_original_gate", root / "scripts/ci/hia_release_unsigned_full_v1.py")
    return helper, previous


def frozen_sources(root, donor, current, historical):
    require(identity(donor / GRAPH) == GRAPH_ID, "Historical component graph pin differs")
    require(identity(root / SOURCE) == identity(donor / SOURCE) == SOURCE_ID,
            "Actual unsigned HIA source differs")
    require(identity(root / PLATFORM / "source-binding.json")
            == identity(donor / PLATFORM / "source-binding.json") == BINDING_ID,
            "Original unsigned source binding differs")
    frozen = {}
    for name in LEGACY_FILES:
        require(name in current["sources"] and name in historical["sources"]
                and current["sources"][name] == historical["sources"][name]
                and current["git_bindings"][name] == historical["git_bindings"][name],
                "Legacy checker, builder, fixture or oracle changed: " + name)
        frozen[name] = {"identity": current["sources"][name],
                        "git_binding": historical["git_bindings"][name]}
    binding = read(root / PLATFORM / "source-binding.json")
    require(binding["schema"] == "trnm.release-unsigned-full-source.v1"
            and len(binding["inputs"]) == 14 and binding["inputs"][GRAPH] == GRAPH_ID
            and binding["source"] == SOURCE_ID
            and len(binding["unchanged_function_bodies"]) == 66
            and len(binding["adapted_functions"]) == 10
            and len(binding["added_functions"]) == 3, "Original unsigned closure changed")
    for name, expected in binding["inputs"].items():
        canonical(name)
        require(historical["sources"].get(name) == expected,
                "Historical HIA input differs: " + name)
        if name != GRAPH:
            require(current["sources"].get(name) == expected
                    and current["git_bindings"][name] == historical["git_bindings"][name],
                    "Current producer changed an unsigned HIA dependency: " + name)

    old, new = read(donor / GRAPH), read(root / GRAPH)
    require(set(old) == set(new)
            and all(canonical_json(old[key]) == canonical_json(new[key])
                    for key in old if key != "includes")
            and isinstance(old["includes"], dict) and isinstance(new["includes"], dict),
            "Current component graph changed a non-include field")
    before, after = old["includes"], new["includes"]
    require(set(before) <= set(after)
            and all(canonical_json(after[key]) == canonical_json(value)
                    for key, value in before.items()),
            "Current graph removed or changed an original include mapping")
    additions = {}
    for name in sorted(set(after) - set(before)):
        canonical(name)
        source_name = "hia/" + name
        require(source_name in current["sources"], "Added include entry is not an actual producer source")
        rows = after[name]
        require(isinstance(rows, list), "Added include mapping is not a list")
        dependencies = {}
        for row in rows:
            require(isinstance(row, dict) and set(row) == {"source", "functions"}
                    and isinstance(row["functions"], list) and row["functions"]
                    and all(isinstance(item, str) and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", item)
                            for item in row["functions"]), "Malformed added include mapping")
            dependency = "hia/" + canonical(row["source"])
            require(dependency in current["sources"], "Added include dependency has no bound source")
            dependencies[dependency] = current["sources"][dependency]
        additions[name] = {"mapping": rows, "entry": current["sources"][source_name],
                           "dependencies": dependencies}
    return {
        "frozen_files": frozen, "historical_inputs": binding["inputs"],
        "unchanged_current_hia_inputs": 13,
        "historical_graph": GRAPH_ID, "actual_current_graph": current["sources"][GRAPH],
        "all_original_include_mappings_unchanged": True,
        "non_include_fields_unchanged": True, "added_include_mappings": additions,
        "producer_graph_replaced": False, "legacy_pin_changed": False,
        "legacy_check_skipped": False, "old_source_binding_rewritten": False,
        "runtime_hia": SOURCE_ID, "function_count": 79,
    }


def capture_domains(root, donor, expected_head, helper):
    require(root != donor and not root.is_relative_to(donor) and not donor.is_relative_to(root),
            "Producer and donor must be independent real directories")
    current = helper.source_snapshot(root, expected_head)
    # capture(root, role) is the original explicitly parameterized data capture.
    # Its module remains at the real producer path; no ROOT or import is patched.
    module = importlib.import_module("hia.platform.worker_private_consumer_v3_qualification.contract")
    require(Path(module.__file__).resolve()
            == root / "hia/platform/worker_private_consumer_v3_qualification/contract.py",
            "Original source capture came from another checkout")
    historical = module.capture(donor, "reference")
    require(historical["context"]["head"] == DONOR, "Donor is not the pinned genuine Git commit")
    require(all(name in current["sources"] for name in OWN_FILES), "The v2 qualifier is not committed")
    relation = frozen_sources(root, donor, current, historical)
    trees = {
        "producer": {name: helper.git(root, "rev-parse", expected_head + ":" + name).decode().strip()
                     for name in ("trillionnium", "config/pon")},
        "donor": {name: helper.git(donor, "rev-parse", DONOR + ":" + name).decode().strip()
                  for name in ("trillionnium", "config/pon")},
        "original": {name: helper.git(root, "rev-parse", ORIGINAL + ":" + name).decode().strip()
                     for name in ("trillionnium", "config/pon")},
    }
    require(helper.git(root, "cat-file", "-t", ORIGINAL) == b"commit\n"
            and all(row["trillionnium"] == RUST_TREE for row in trees.values())
            and trees["original"]["config/pon"] == ORIGINAL_CONFIG_TREE,
            "The complete original Rust tree or original config provenance differs")
    require(helper.git(root, "rev-parse", DONOR + "^{tree}").decode().strip()
            == historical["context"]["tree"], "Donor tree is not the producer's genuine historical object")
    return {"schema": "trnm.release-unsigned-three-source-domains.v2",
            "producer": current, "hia_donor": historical, "relation": relation,
            "rust_domains": trees, "original_rust_commit": ORIGINAL,
            "original_rust_delivery": "genuine Git export required and checked by the original reference builder",
            "current_config_relabelled_as_original": False,
            "qualifier_sources": {name: current["sources"][name] for name in OWN_FILES}}


def save_domains(output, label, domains):
    paths = {}
    for key in ("producer", "hia_donor"):
        target = output / (key.replace("_", "-") + "-" + label + ".json")
        save(target, domains[key])
        paths[key] = {"path": target.name, **identity(target)}
    relation = {key: value for key, value in domains.items() if key not in paths}
    target = output / ("source-domains-" + label + ".json")
    save(target, {**relation, "snapshots": paths})
    return {"path": target.name, **identity(target)}


def tooling(root, hepta, compiler, rustc, cargo_home, temporary, helper):
    require(sys.platform == "linux" and os.uname().machine == "x86_64",
            "The original Linux x86_64 native ABI is required")
    rustc = Path(rustc)
    require(rustc.is_absolute() and rustc.is_file() and not rustc.is_symlink(),
            "Select the real pinned rustc file")
    hepta, compiler, rustc, cargo_home = (Path(path).resolve(strict=True)
                                        for path in (hepta, compiler, rustc, cargo_home))
    require(identity(compiler) == {"bytes": 673903, "sha256": helper.COMPILER},
            "Actual HIA compiler differs from the retained image")
    temporary.mkdir(parents=True, exist_ok=False, mode=0o700)
    for key in ("PYTHONPATH", "LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH"):
        os.environ.pop(key, None)
    os.environ.update(CARGO_HOME=str(cargo_home), TRNM_HIA_RUSTC=str(rustc),
                      TMPDIR=str(temporary), PATH=str(rustc.parent) + ":/usr/bin:/bin",
                      HIA_TOOLCHAIN_ROOT=str(hepta),
                      PYTHONDONTWRITEBYTECODE="1")
    tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
    require(Path(tools.__file__).resolve() == root / "hia/platform/auth_delta_candidate/run_signed_h1.py",
            "Original Rust tool gate came from another source")
    cargo, build_env, runtime = tools.toolchain()
    env = {**helper.environment(), **build_env, "CARGO_BUILD_JOBS": "1",
           "CARGO_NET_OFFLINE": "true", "HIA_TOOLCHAIN_ROOT": str(hepta),
           "HIA_NATIVE_COMPILER": str(compiler), "HIA_NATIVE_COMPILER_SHA256": helper.COMPILER}
    require(not any(value for key, value in env.items()
                    if key.startswith(("CARGO_SOURCE_", "CARGO_REGISTRIES_"))),
            "Use the original official registry without source overrides")
    tools.check_cargo_context(root / "trillionnium", env)
    return env, runtime, tools, cargo


def tools_snapshot(root, env, helper, rust_tools):
    rust_tools.check_cargo_context(root / "trillionnium", env)
    require(env["CARGO_NET_OFFLINE"] == "true" and env["CARGO_BUILD_JOBS"] == "1"
            and env["HIA_NATIVE_COMPILER_SHA256"] == helper.COMPILER,
            "Bound offline/compiler settings changed")
    rustc = Path(env["TRNM_HIA_RUSTC"]).resolve(strict=True)
    tools = {}
    for name in ("rustc", "cargo", "rustdoc", "rustfmt", "clippy-driver", "cargo-clippy"):
        path = rustc.parent / name
        require(path.is_file() and not path.is_symlink(), "Missing genuine Rust tool: " + name)
        tools[name] = {"path": str(path), **identity(path)}
    for name in ("cc", "ld", "ar", "objcopy", "readelf", "nm"):
        path = Path(shutil.which(name, path=env["PATH"]) or "").resolve(strict=True)
        tools[name] = {"path": str(path), **identity(path)}
    tools["python"] = {"path": str(Path(sys.executable).resolve(strict=True)),
                       **identity(Path(sys.executable).resolve(strict=True))}
    tools["hia_compiler"] = {"path": env["HIA_NATIVE_COMPILER"],
                             **identity(env["HIA_NATIVE_COMPILER"])}
    require({key: tools["hia_compiler"][key] for key in ("bytes", "sha256")}
            == {"bytes": 673903, "sha256": helper.COMPILER}, "HIA compiler changed")
    return {"schema": "trnm.release-unsigned-exact-tools.v2", "tools": tools,
            "hepta": helper.hepta_snapshot(Path(env["HIA_TOOLCHAIN_ROOT"])),
            "rust_commit": helper.RUST, "exact_compiler_rebuilt_this_driver": False,
            "full_upstream_cold_qualification_executed": False}


def registry_snapshot(root, metadata, directory, env):
    require(metadata["workspace_root"] == str(root / "trillionnium")
            and len(metadata["workspace_members"]) == 28, "Original 28-package Cargo graph differs")
    lock = (root / "trillionnium/Cargo.lock").read_bytes()
    require(hashlib.sha256(lock).hexdigest()
            == "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f",
            "Original Cargo.lock differs")
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    packages = {(row["name"], row["version"]): row for row in metadata["packages"]}
    require(set(packages) <= set(locked)
            and len(packages) == len(metadata["packages"])
            and all(row["source"] == locked[key].get("source") for key, row in packages.items()),
            "Resolved Cargo graph differs from the complete original lock")
    home = Path(env["CARGO_HOME"]).resolve(strict=True)
    for row in packages.values():
        if row["source"] is not None:
            require(row["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                    and Path(row["manifest_path"]).resolve(strict=True).is_relative_to(home / "registry/src"),
                    "Resolved dependency has a foreign source")
    gate = importlib.import_module("hia.tests.test_worker_commitment_hash")
    require(Path(gate.__file__).resolve() == root / "hia/tests/test_worker_commitment_hash.py",
            "Original dependency gate came from another source")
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
        retained = directory / label
        if not retained.exists():
            shutil.copyfile(paths[0], retained)
        require(identity(retained) == identity(paths[0]),
                "Retained official locked archive differs: " + label)
        archives[label] = identity(retained)
    return {"all_locked_archives": archives, "resolved_registry_sources": resolved}


def graph_admission(root, domains):
    """Use the unchanged real producer parser for every added include closure."""
    parser = importlib.import_module("hia.tools.toolchain")
    require(Path(parser.__file__).resolve() == root / "hia/tools/toolchain.py"
            and parser.HIA_ROOT == root / "hia", "Original include parser has another source root")
    require(identity(root / GRAPH) == domains["producer"]["sources"][GRAPH],
            "Current graph changed before original include admission")
    records = {}
    entries = ["src/release_bundle/unsigned_candidate_256.hepta",
               *sorted(domains["relation"]["added_include_mappings"])]
    for name in entries:
        # checked_source applies the original canonical path, symlink, explicit
        # include, cycle, owned-function and independent Core-admission checks.
        checked, raw, hepta, pin, inputs = parser.checked_source(root / "hia" / name)
        bound = {}
        for path, captured in inputs:
            relative = path.relative_to(root).as_posix()
            observed = {"bytes": len(captured), "sha256": hashlib.sha256(captured).hexdigest()}
            require(observed == domains["producer"]["sources"].get(relative)
                    and identity(path) == observed, "Original parser consumed an unbound source")
            bound[relative] = observed
        records[name] = {
            "core_sha256": checked.sha256, "function_count": len(checked.as_dict()["functions"]),
            "composed_source": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
            "inputs": bound, "toolchain": pin, "toolchain_root": str(hepta),
        }
    require(identity(root / GRAPH) == domains["producer"]["sources"][GRAPH],
            "Current graph changed during original include admission")
    return {"schema": "trnm.release-unsigned-added-include-admission.v2",
            "parser": identity(root / "hia/tools/toolchain.py"), "entries": records,
            "all_added_include_closures_checked_by_original_parser": True,
            "machine_code_emitted": False, "new_components_runtime_qualified": False}
