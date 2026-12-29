#!/usr/bin/env python3
"""Join current V64 groups with the original V48 native and artifact algorithms.

Archives remain immutable. A streaming pass checks every member against its
inventory. A second reads each retained ELF and replays every selected native
object against its machine text. No archived path is extracted or executed.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shlex
import sys
import tarfile
import traceback

import os
ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"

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

if __name__ == "__main__":
    _committed_module("hia_exact_ci_python").reexec_canonical_python()
_bootstrap_compat = _committed_module("hia_current_graph_compat_v64")
_CURRENT_HEAD = _bootstrap_compat.git(ROOT, "rev-parse", "HEAD").decode().strip()
_bootstrap_reader = _bootstrap_compat.load_reader(ROOT, _CURRENT_HEAD)
with _bootstrap_reader.verified_imports(ROOT, _CURRENT_HEAD):
    import run_generation_current_consumers_v64 as runner

inputs, exact, ROOT = runner.inputs, runner.exact, runner.ROOT
GROUP_KEYS = runner.GROUP_KEYS
FALSE_FLAGS = ("current_complete_active_libraries_qualified",
    "current_verify_dispatch_payment_settlement_composition_qualified", "current_v48_common_readback_checkpoint_and_recovery_digests_qualified",
    "historical_v39_qualification_reused",
    "historical_original_full_libraries_compared", "historical_original_verify59_compared",
    "historical_original_payment40_compared", "historical_original_settlement80_compared",
    "historical_original_reobserve64_compared", "historical_original_readback60_compared",
    "historical_original_checkpoint96_compared",
    "historical_pq_profile_qualified",
    "all_retained_native_objects_requalified", "ignored_tests_qualified", "whole_chain_native",
    "production_activation")


def unique_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            inputs.require(key not in result, "Duplicate JSON evidence key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("Non-finite JSON evidence number: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def relative_name(name):
    inputs.require(type(name) is str, "Evidence member path is not a string")
    path = PurePosixPath(name)
    inputs.require(path.parts and not path.is_absolute() and path.as_posix() == name
                   and not {".", ".."} & set(path.parts) and "\\" not in name and "\0" not in name,
                   "Noncanonical evidence member path")
    return path


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class ArchiveEvidence:
    """Read canonical ordinary members without materializing archive paths."""
    def __init__(self, path, stem):
        self.path, self.stem = Path(path).absolute(), stem
        self.identity = runner.ordinary(self.path)
        sidecar = Path(str(self.path) + ".sha256")
        runner.ordinary(sidecar)
        exact(sidecar.read_text(), self.identity["sha256"] + "  " + self.path.name + "\n",
              "Archive sidecar does not bind the downloaded bytes")
        self.files, self.cached, seen, cached_bytes = {}, {}, set(), 0
        with tarfile.open(self.path, "r|gz") as archive:
            for member in archive:
                name = member.name.rstrip("/") if member.isdir() else member.name
                path = relative_name(name)
                inputs.require(path.parts[0] == stem and name not in seen, "Foreign or duplicate archive member")
                seen.add(name)
                inputs.require((member.isfile() or member.isdir()) and not member.linkname
                               and not member.issparse(), "Linked or special evidence member")
                if member.isdir():
                    continue
                short = PurePosixPath(*path.parts[1:]).as_posix()
                inputs.require(short != ".", "Archive root is not a directory")
                stream = archive.extractfile(member)
                inputs.require(stream is not None, "Evidence payload is absent")
                keep = (short.endswith((".json", ".jsonl", ".o", ".a", ".d")) or short == "trigger.txt"
                        or short.startswith("current/") and "/commands/" in short and short.endswith(".raw"))
                inputs.require(not keep or member.size <= 64 << 20, "Oversized metadata evidence member")
                digest, size, chunks = hashlib.sha256(), 0, []
                with stream:
                    for block in iter(lambda: stream.read(1 << 20), b""):
                        digest.update(block)
                        size += len(block)
                        if keep:
                            chunks.append(block)
                inputs.require(size == member.size, "Truncated evidence member")
                self.files[short] = {"bytes": size, "sha256": digest.hexdigest()}
                if keep:
                    cached_bytes += size
                    inputs.require(cached_bytes <= 512 << 20, "Oversized metadata evidence domain")
                    self.cached[short] = b"".join(chunks)
        expected = {name: {"kind": "file", **value} for name, value in self.files.items()
                    if name != "artifact-members.json"}
        exact(self.json("artifact-members.json"), expected, "Archive inventory is missing, changed or incomplete")
        self.unchanged()

    def unchanged(self):
        exact(runner.ordinary(self.path), self.identity, "Evidence archive changed during readback")

    def read(self, name):
        relative_name(name)
        inputs.require(name in self.cached, "Required raw evidence was not retained: " + name)
        return self.cached[name]

    def json(self, name):
        return unique_json(self.read(name))

    def absolute(self, name):
        inputs.require(type(name) is str, "Evidence record path is not a string")
        path, root = PurePosixPath(name), PurePosixPath("/tmp") / self.stem
        inputs.require(path.is_absolute() and path.as_posix() == name and path.is_relative_to(root)
                       and not {".", ".."} & set(path.parts), "Evidence record escaped this workflow output")
        return path.relative_to(root).as_posix()

    def replay_images(self, images):
        linker = runner.module_at("hia.platform.generation_witness_constructor_v17.link_readback")
        digest_reader = runner.module_at("hia.platform.generation_recovery_digests_v47.readback")
        result = {}
        with tarfile.open(self.path, "r|gz") as archive:
            for member in archive:
                short = PurePosixPath(*PurePosixPath(member.name).parts[1:]).as_posix()
                if short not in images:
                    continue
                inputs.require(member.isfile() and short not in result, "Repeated retained executable")
                with archive.extractfile(member) as stream:
                    raw = stream.read()
                exact(identity(raw), self.files[short], "Retained ELF changed between archive passes")
                digest_reader.require_executable(raw)
                parsed = linker.Image(raw, 3)
                symbols = {name: "T" if info >> 4 == 1 and info & 15 == 2 else "other"
                           for table in parsed.tables.values() for name, info, section, _, _ in table
                           if section and info >> 4 in (1, 2)
                           and runner.native_entry(name)}
                item = images[short]
                runner.verify_entries(symbols, item["mode"], item["kind"])
                checked = []
                for obj, anchor, claimed in item["objects"]:
                    observed = linker.check_object(raw, obj, anchor, set(runner.entries(item["mode"])))
                    exact(observed, claimed, "Actual retained ELF readback differs from its executed context")
                    checked.append(observed)
                result[short] = {"identity": self.files[short], "selected_objects": checked,
                                 "actual_native_entry_roster_replayed": True}
        exact(sorted(result), sorted(images), "An actual executed library ELF is missing")
        self.unchanged()
        return result


def admit_group(report, group, expected_head, stem):
    inputs.require(type(report) is dict and group in GROUP_KEYS
                   and report.get("schema") == runner.REPORT_SCHEMA
                   and report.get("status") == runner.GROUP_SUCCESS
                   and report.get("expected_head") == expected_head and report.get("group") == group
                   and "context_selection" in report and report["context_selection"] is None
                   and report.get("output_root") == "/tmp/" + stem + "/current"
                   and report.get("requested_contexts_qualified") is True
                   and report.get("source_and_registry_intervals_unchanged") is True
                   and all(report.get(name) is False for name in FALSE_FLAGS),
                   "Partial, failed, relabelled or overclaimed current group")
    runner.execution_scope.admit(report.get("execution_scope"))
    exact(report["requested_contexts"], [name for name, _, _ in runner.contexts_for_group(group)],
          "Requested group roster is incomplete")
    runner.complete_context_group(report["contexts"], group)


def source_domain(value, head, root):
    inputs.require(type(value) is dict and value["context"]["root"] == root
                   and value["context"]["head"] == head and value["context"]["clean_worktree"] is True
                   and value["all_active_sources_match_genuine_git_blobs"] is True,
                   "Source capture belongs to another checkout or head")
    result = copy.deepcopy(value)
    del result["context"]["root"]
    return result


def registry_domain(value):
    """Remove only independently checked host locations, never source content."""
    inputs.require(value["schema"] == "trnm.hia.original-registry-source-snapshot.v1"
                   and type(value["locked_registry_packages"]) is int and value["locked_registry_packages"] == 162
                   and type(value["active_registry_packages"]) is int and value["active_registry_packages"] == 157
                   and value["read_only"] is True and value["compiled_registry_sources_qualified"] is False
                   and len(value["packages"]) == 162
                   and value["original_registry_sha256"] == runner.registry.ORIGINAL_REGISTRY_SHA256,
                   "Registry capture is not the complete current default/native domain")
    result = copy.deepcopy(value)
    cargo = PurePosixPath(result.pop("cargo_home"))
    source_root = cargo / "registry/src" / runner.registry.REGISTRY_DIRECTORY
    exact(result.pop("registry_source_root"), str(source_root), "Registry source location was redirected")
    result["lock"].pop("path")
    for name, package in result["packages"].items():
        exact(package.pop("source"), str(source_root / name), "A registry source location was redirected")
        exact(package["archive"].pop("path"),
              str(cargo / "registry/cache" / runner.registry.REGISTRY_DIRECTORY / (name + ".crate")),
              "A registry archive location was redirected")
    return result


def command(evidence, directory, label, argv, cwd, tool=None):
    prefix = directory + "/commands/" + label + "/"
    row = evidence.json(prefix + "command.json")
    inputs.require(type(row["exit_code"]) is int and row["exit_code"] == 0
                   and row["timed_out"] is False, "Retained command failed or timed out: " + label)
    exact(row["argv"], list(map(str, argv)), "Retained command changed its exact unfiltered arguments: " + label)
    exact(row["cwd"], cwd, "Retained command used another source scope")
    exact(row["tool_before"], row["tool_after"], "Actual command tool interval changed")
    if tool is not None:
        exact(row["tool_before"], tool, "Actual command tool differs from its admitted executable")
    for stream in ("stdout", "stderr"):
        exact(row[stream], evidence.files[prefix + stream + ".raw"], "Raw command stream digest differs")
    return evidence.read(prefix + "stdout.raw")


def recovery_component_command(evidence, report, prepared, root):
    """Require the actual native driver command as well as its case records."""
    python, env = report["native_build_python"], prepared["env"]
    exact(env["HIA_NATIVE_COMPILER_SHA256"], inputs.COMPILER, "Recovery execution used another compiler pin")
    output = "/tmp/" + evidence.stem + "/current/recovery-digests-component"
    raw = command(evidence, "current", "fresh-recovery-digests-both-backends", [python["path"], "-B",
        root + "/hia/platform/generation_recovery_digests_v47/qualify.py", "--output", output,
        "--compiler", env["HIA_NATIVE_COMPILER"], "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]],
        root, {key: python[key] for key in ("bytes", "sha256")})
    exact(unique_json(raw), {"status": "ACTUAL_NATIVE_DIGESTS_REFERENCE_AND_MACHINE_READBACK_PASS",
          "native_calls_per_backend": 1961, "original_rust_executed": False},
          "Actual recovery driver did not report its complete native execution scope")


def compiled_dependencies(evidence, directory, paths, compiled, source, extra, root):
    """Reconstruct the exact checkout input union from retained rustc dep-info."""
    inputs.require(type(compiled) is dict
                   and compiled.get("schema") == "trnm.v32.actual-compiled-source-inputs.v1"
                   and compiled.get("all_actual_checkout_inputs_admitted") is True
                   and type(compiled.get("dep_infos")) is list and compiled["dep_infos"]
                   and type(compiled.get("source_inputs")) is dict and compiled["source_inputs"],
                   "Actual compiler input evidence is empty or malformed")
    checkout = PurePosixPath(root)
    inputs.require(checkout.is_absolute() and checkout.as_posix() == root
                   and posixpath.normpath(root) == root, "Compiler checkout root is not canonical")
    admitted, observed, dep_infos = {**source["sources"], **extra}, {}, {}
    for item in compiled["dep_infos"]:
        inputs.require(type(item) is dict and type(item.get("path")) is str,
                       "Malformed compiler dep-info record")
        old = evidence.absolute(item["path"])
        inputs.require(old in paths and old.endswith(".d") and old not in dep_infos,
                       "Compiler dep-info is absent, repeated or not retained")
        kept = paths[old]
        raw = evidence.read(kept)
        exact(identity(raw), {key: item[key] for key in ("bytes", "sha256")}, "Compiler dep-info differs")
        names = set()
        for line in raw.decode().replace("\\\n", " ").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            for token in shlex.split(line, comments=False, posix=True):
                token = token.rstrip(":")
                if not token:
                    continue
                dependency = PurePosixPath(posixpath.normpath(
                    token if token.startswith("/") else str(checkout / "trillionnium" / token)))
                if not dependency.is_relative_to(checkout):
                    continue
                name = dependency.relative_to(checkout).as_posix()
                inputs.require(name in admitted, "Retained dep-info contains an unadmitted checkout input: " + name)
                observed[name] = {key: admitted[name][key] for key in ("bytes", "sha256")}
                names.add(name)
        exact(item.get("source_inputs"), sorted(names), "Per-file compiler source roster differs from actual dep-info")
        dep_infos[old] = kept
    exact(sorted(dep_infos), sorted(name for name in paths if name.endswith(".d")),
          "A retained compiler dep-info file was omitted from the receipt")
    exact(sorted(dep_infos.values()), sorted(name for name in evidence.files
        if name.startswith(directory + "/retained-target/") and name.endswith(".d")),
        "The retained target manifest omitted an actual compiler dep-info file")
    inputs.require(observed, "Retained compiler dep-info has no actual checkout source inputs")
    exact(compiled["source_inputs"], observed, "Complete compiler source union differs from retained dep-info")
    exact(compiled.get("extra_inputs"), sorted(set(observed).intersection(extra)),
          "Compiled fixture inputs differ from the actual dependency union")
    return {"dep_info_files": len(dep_infos), "source_inputs": sorted(observed)}


def admit_prepared(prepared, head, root, graph):
    inputs.require(type(prepared) is dict and prepared.get("status") == "PASS"
                   and prepared.get("schema") == "trnm.hia-public-exact-ci-inputs.v10"
                   and prepared.get("source_unchanged") is True and prepared.get("expected_head") == head
                   and prepared.get("root") == root and prepared.get("rust_commit") == inputs.RUST,
                   "Exact current inputs.v10 preparation did not finish")
    runner.compat.input_profile(prepared, graph)
    return prepared


def metadata_controls(evidence, root, cargo, source, graph):
    """Recheck all sixteen actual Cargo commands, not only their summary flag."""
    controls = evidence.json("current/graph-controls.json")
    inputs.require(controls.get("schema") == "trnm.v64.generation-cargo-feature-controls.v1"
                   and controls.get("status") == "PASS"
                   and controls.get("input_provenance") == "actual-merged-git-and-four-independent-history-roots"
                   and controls.get("actual_cargo_metadata_executed") is True
                   and controls.get("native_consumer_executed") is False
                   and controls.get("public_qualified") is False
                   and type(controls.get("tests_run")) is int and controls["tests_run"] == 12
                   and all(type(controls.get(key)) is int and controls[key] == 0
                           for key in ("failures", "errors", "skips")),
                   "Actual current Cargo metadata controls did not finish")
    exact(controls["producer_graph"], graph, "Metadata controls used another actual complete graph")
    exact(controls["workspace_members"], graph["workspace_members"], "Actual workspace denominator differs")
    exact(controls["registry_packages"], graph["locked_registry_packages"], "Actual locked registry denominator differs")
    exact(controls["input_domain_controls"], source["sources"]["scripts/ci/test_hia_generation_feature_metadata_v64.py"],
          "Actual metadata control bytes differ from captured source")
    modes = [mode for mode in runner.MODES if mode != "default"]
    exact(sorted(controls["actual_native_feature_resolves"]), sorted(modes),
          "Actual native metadata feature combinations are incomplete")
    exact(sorted(controls["actual_metadata_commands"]), sorted(["default", *("native-" + mode for mode in modes)]),
          "Actual Cargo metadata command roster is incomplete")
    directory, default = "current/actual-cargo-metadata", None
    cargo_identity = {key: cargo[key] for key in ("bytes", "sha256")}
    for mode in runner.MODES:
        label = "default" if mode == "default" else "native-" + mode
        prefix = directory + "/commands/" + label + "/"
        exact(controls["actual_metadata_commands"][label],
              {leaf: evidence.files[prefix + leaf] for leaf in ("command.json", "stdout.raw", "stderr.raw")},
              "Captured metadata command bytes differ")
        argv = [cargo["path"], "metadata", "--locked", "--offline", "--format-version=1"]
        if mode != "default":
            argv += ["--no-default-features"]
        argv += ["--manifest-path", root + "/trillionnium/Cargo.toml"]
        if mode != "default":
            argv += ["--features", ",".join("trnm-pon-node/" + runner.FEATURES[role]
                                            for role in runner.selected(mode))]
        raw = command(evidence, directory, label, argv, root + "/trillionnium", cargo_identity)
        metadata = unique_json(raw)
        packages, nodes = metadata["packages"], metadata["resolve"]["nodes"]
        for rows in (packages, nodes):
            inputs.require(type(rows) is list and rows
                           and all(type(row) is dict and type(row.get("id")) is str for row in rows)
                           and len({row["id"] for row in rows}) == len(rows),
                           "Actual metadata identities are absent or duplicated")
        if default is None:
            default = metadata
        else:
            exact(packages, default["packages"], "Native metadata changed a package declaration or source")
            exact(sorted(node["id"] for node in nodes), sorted(node["id"] for node in default["resolve"]["nodes"]),
                  "Native metadata changed the actual resolve identity roster")
            for key in ("workspace_members", "workspace_default_members", "workspace_root", "target_directory", "version"):
                exact(metadata[key], default[key], "Native metadata changed a workspace identity")
        by_id, observed = {node["id"]: node for node in nodes}, {}
        for kind, package in runner.PACKAGES.items():
            owners = [row for row in packages if row["name"] == package and row["source"] is None]
            inputs.require(len(owners) == 1, "Actual metadata consumer identity is ambiguous")
            features = by_id[owners[0]["id"]]["features"]
            runner.verify_features(features, mode, kind)
            observed[package] = sorted(feature for feature in features if feature != "default")
        if mode != "default":
            exact(controls["actual_native_feature_resolves"][mode],
                  {"metadata": identity(raw), "features": observed, "actual_command": label},
                  "Native metadata summary differs from retained actual Cargo output")
    return {"actual_commands": 16, "native_feature_combinations": 15}


def coordinator_receipt_roster(evidence, directory, paths, readbacks, mode):
    """Reconstruct every selected Cargo invocation from retained archive paths.

    A nonempty report list is insufficient: both common components and every
    selected coordinator must cover the exact same actual retained output set.
    """
    roles = runner.selected_components(mode)
    inputs.require(type(paths) is dict and type(readbacks) is dict,
                   "Actual retained coordinator paths or records are absent")
    exact(sorted(readbacks), sorted(roles), "Coordinator record roles differ from the selected profile")
    retained_prefix = directory + "/retained-target/"
    roster, cohorts = {}, {}
    for role, spec in runner.COORDINATORS.items():
        pattern = (re.escape(retained_prefix + "debug/build/")
                   + r"trnm-generation-prepare-boundary-[^/]+/out/"
                   + re.escape(spec["directory"] + "/" + spec["receipt"]))
        retained = sorted(name for name in evidence.files if re.fullmatch(pattern, name))
        inputs.require(bool(retained) == (role in roles),
                       "Actual retained Cargo omitted or added a coordinator receipt cohort")
        if role not in roles:
            continue
        expected = [directory + "/target/" + name.removeprefix(retained_prefix) for name in retained]
        for old, kept in zip(expected, retained):
            exact(paths.get(old), kept, "A retained coordinator receipt was omitted or redirected in the target manifest")
        records = readbacks[role]
        inputs.require(type(records) is list and records
                       and all(type(record) is dict and type(record.get("receipt")) is dict
                               and type(record["receipt"].get("path")) is str
                               and type(record["receipt"].get("retained")) is str for record in records),
                       "Actual coordinator readback records are incomplete")
        observed = [evidence.absolute(record["receipt"]["path"]) for record in records]
        exact(observed, expected, "Coordinator readbacks do not cover the exact retained Cargo receipt roster")
        for index, record in enumerate(records):
            copy_path = evidence.absolute(record["receipt"]["retained"])
            exact(copy_path, directory + "/" + role + "-receipt-" + str(index) + ".json",
                  "A coordinator receipt copy changed its actual invocation index")
            inputs.require(copy_path in evidence.files, "An actual coordinator receipt copy is missing")
        roster[role] = expected
        cohorts[role] = [str(PurePosixPath(name).parent.parent) for name in retained]
    for role in roles[1:]:
        exact(cohorts[roles[0]], cohorts[role],
              "Common and selected coordinator receipts have different retained Cargo invocation cohorts")
    return roster


def validate_group(evidence, group, head, run_id, attempt, current_source, graph):
    report = evidence.json("current/result.json")
    admit_group(report, group, head, evidence.stem)
    exact(evidence.read("trigger.txt").decode(),
          f"exact_head={head}\nrun_id={run_id}\nrun_attempt={attempt}\ngroup={group}\n",
          "Evidence belongs to another workflow attempt")
    root = report["root"]
    inputs.require(type(root) is str and PurePosixPath(root).is_absolute(), "Original checkout root is absent")
    source = evidence.json("current/source-before.json")
    exact(source_domain(source, head, root), current_source,
          "Group source bytes or Git bindings differ from this triggering checkout")
    actual_scope = runner.execution_scope.capture(source)
    exact(report["execution_scope"], actual_scope, "Group common execution scope differs from triggering source")
    for phase in ("before", "after"):
        exact(evidence.json("current/execution-scope-" + phase + ".json"), actual_scope,
              "V48 execution scope changed across the actual group")
    prepared = evidence.json("inputs/inputs.json")
    admit_prepared(prepared, head, root, graph)
    exact(evidence.files["inputs/inputs.json"], report["producer_inputs"]["receipt"], "Prepared receipt differs")
    exact(prepared["producer_graph"], graph, "Prepared group graph differs from actual V64 authority")
    exact(report["producer_inputs"]["graph"], graph, "Consumer group graph differs from actual V64 authority")
    runner.compat.input_profile(prepared)
    runner.compat.metadata_profile(graph, prepared["producer_metadata"])
    exact(report["actual_current_default_metadata"], prepared["producer_metadata"], "Default metadata changed")
    exact(report["producer_inputs"]["default_metadata"], prepared["producer_metadata"], "Receipt metadata differs")
    for path in ("inputs/source-before.json", "inputs/source-after.json", "current/source-after.json"):
        exact(evidence.json(path), source, "A producer source interval changed")
    registry_before = evidence.json("current/registry-before.json")
    exact(registry_before["lock"]["path"], root + "/trillionnium/Cargo.lock", "Registry used another lockfile")
    exact({key: registry_before["lock"][key] for key in ("bytes", "sha256")},
          source["sources"]["trillionnium/Cargo.lock"], "Registry lock bytes differ from triggering source")
    for name, package in registry_before["packages"].items():
        exact(evidence.files["inputs/locked-crates/" + name + ".crate"],
              {key: package["archive"][key] for key in ("bytes", "sha256")},
              "Original locked crate bytes differ from the actual registry interval")
    extra = evidence.json("current/compiled-inputs-before.json")
    exact(evidence.json("current/registry-after.json"), registry_before, "Final registry interval changed")
    exact(evidence.json("current/compiled-inputs-after.json"), extra, "Final compiled-input interval changed")
    exact(evidence.json("current/python-after.json"), report["native_build_python"], "Build Python interval changed")
    required = runner.required_tests()
    exact(report["declared_coordinator_tests"], required, "Declared native tests differ from current source")
    components = {}
    for role in runner.FRESH_COMPONENTS:
        path = "current/" + role + "-component/result.json"
        exact(evidence.files[path], report["fresh_" + role + "_component"], "Fresh component receipt differs")
        components[role] = evidence.json(path)
        runner.check_component(role, components[role], source)
    digest_path = "current/recovery-digests-component/result.json"
    exact(evidence.files[digest_path], report["fresh_recovery_digests_component"], "Fresh recovery digest receipt changed")
    components["recovery_digests"] = evidence.json(digest_path)
    recovery_component_command(evidence, report, prepared, root)
    runner.check_digest_component(components["recovery_digests"], source)
    runner.check_digest_case_streams(components["recovery_digests"],
        lambda name: evidence.read("current/recovery-digests-component/" + name))
    images, baseline = {}, {}
    cargo = prepared["tools"]["cargo"]
    cargo_identity = {key: cargo[key] for key in ("bytes", "sha256")}
    metadata_controls(evidence, root, cargo, source, graph)
    archive_reader = runner.module_at("hia.platform.generation_bulk_consumer_v37.build_static")
    reader_inputs = runner.native_reader_inputs(source)
    for name, backend, mode in runner.contexts_for_group(group):
        directory, row = "current/" + runner.context_directory(name), report["contexts"][name]
        exact(evidence.json(directory + "/result.json"), row, "Context result differs from final group")
        for phase in ("before", "after"):
            for label, value in (("source", source), ("registry", registry_before), ("compiled-inputs", extra)):
                exact(evidence.json(directory + "/" + label + "-" + phase + ".json"), value,
                      "An actual context input interval changed")
        exact(evidence.json(directory + "/temporary-path-preflight.json"), row["temporary_preflight"],
              "Actual socket preflight record differs")
        temporary = row["temporary_preflight"]
        expected_tmp = "/tmp/" + evidence.stem + "/" + directory + "/tmp"
        exact(temporary["tmpdir"], expected_tmp, "Context temporary path differs")
        probe = expected_tmp + "/.tmp000000/native.sqlite-journal"
        inputs.require(temporary["actual_probe"] == probe and temporary["socket_path_bytes"] == len(probe.encode())
                       and len(probe.encode()) <= 107, "Actual socket preflight path exceeds its original budget")
        roles = runner.selected(mode)
        if roles:
            for phase in ("before", "after"):
                exact(evidence.json(directory + "/native-reader-inputs-" + phase + ".json"), reader_inputs,
                      "Actual native import roster differs from the exact source-captured readers")
        common = [cargo["path"], "--locked", "--offline", "--manifest-path", root + "/trillionnium/Cargo.toml",
                  "--no-default-features"]
        feature_args = (["--features", ",".join(runner.FEATURES[role] for role in roles)] if roles else [])
        command(evidence, directory, "complete-consumer-strict-clippy", [common[0], "clippy", *common[1:],
            "-p", runner.PACKAGES["m12"], "-p", runner.PACKAGES["node"], "-p", runner.PACKAGES["boundary"], *feature_args,
            "--all-targets", "--", "-D", "warnings"], root + "/trillionnium", cargo_identity)
        retained = row["retained_target"]
        exact(evidence.json(directory + "/retained-target.json"), retained, "Retained compiler manifest differs")
        paths = {}
        for item in retained["files"]:
            old, kept = evidence.absolute(item["path"]), evidence.absolute(item["retained"])
            inputs.require(old.startswith(directory + "/target/") and old not in paths
                           and kept == directory + "/retained-target/" + old.removeprefix(directory + "/target/"),
                           "Retained output was duplicated, redirected or attributed to another context")
            exact(evidence.files[kept], {key: item[key] for key in ("bytes", "sha256")},
                  "Actual compiler output changed after execution")
            paths[old] = kept
        inputs.require(paths and any(name.endswith(".d") for name in paths)
                       and not any(path.startswith(directory + "/target/") for path in evidence.files),
                       "Completed target was not retained and released as claimed")
        for kind, package in runner.PACKAGES.items():
            suite = row["suites"][kind]
            executable = suite["executable"]
            kept = evidence.absolute(retained["executables"][kind])
            exact(paths[evidence.absolute(executable)], kept, "Actual executed ELF retention differs")
            exact(evidence.files[kept], suite["identity"], "Actual executed ELF bytes changed")
            cwd = root + "/trillionnium/crates/" + package
            suite_features = (["--features", ",".join((*runner.COMMON_BOUNDARY, *roles))]
                              if kind == "boundary" and roles else feature_args)
            built = command(evidence, directory, kind + "-build", [common[0], "test", *common[1:], "-p", package,
                *suite_features, "--lib", "--no-run", "--message-format=json"], root + "/trillionnium", cargo_identity)
            events = [unique_json(line) for line in built.splitlines() if line]
            exact(events[-1], {"reason": "build-finished", "success": True}, "Actual Cargo build was incomplete")
            artifacts = [event for event in events if event.get("reason") == "compiler-artifact"
                and event["target"]["kind"] == ["lib"] and event["target"]["name"] == package.replace("-", "_")
                and event["profile"]["test"] is True and event.get("executable")]
            inputs.require(len(artifacts) == 1, "Actual library compiler artifact is absent or ambiguous")
            artifact = artifacts[0]
            exact(evidence.json(directory + "/" + kind + "-artifact.json"),
                  {"artifact": artifact, "identity": suite["identity"]}, "Compiler artifact capture differs")
            inputs.require(artifact["fresh"] is False and artifact["executable"] == executable
                           and artifact["target"]["src_path"] == cwd + "/src/lib.rs",
                           "Library source or freshness changed")
            runner.verify_test_profile(artifact["profile"], kind)
            exact(suite["features"], artifact["features"], "Recorded library features differ")
            exact(suite["original_test_profile"], artifact["profile"], "Recorded library profile differs")
            runner.verify_features(suite["features"], mode, kind)
            if roles:
                boundaries = [event for event in events if event.get("reason") == "compiler-artifact"
                    and event["target"]["kind"] == ["lib"]
                    and event["target"]["name"] == "trnm_generation_prepare_boundary"]
                inputs.require(boundaries, "Actual Cargo boundary feature observation is missing")
                for boundary in boundaries:
                    runner.verify_features(boundary["features"], mode, "boundary")
            listing = command(evidence, directory, kind + "-registry",
                [executable, "--list", "--format", "terse"], cwd, suite["identity"])
            ignored_listing = command(evidence, directory, kind + "-ignored-registry",
                [executable, "--ignored", "--list", "--format", "terse"], cwd, suite["identity"])
            names = runner.shared.registered_tests(listing)
            ignored = runner.shared.registered_tests(ignored_listing, allow_empty=True)
            exact(suite["registry"], names, "Complete named test registry differs")
            exact(suite["ignored_registry"], ignored, "Original ignored registry differs")
            needed = runner.verify_registry(names, ignored, baseline.get(kind), required[kind], mode)
            exact(suite["required_coordinator_tests"], needed, "Declared coordinator test evidence is incomplete")
            raw = command(evidence, directory, kind + "-execute",
                [executable, "--test-threads=1", "--format", "pretty"], cwd, suite["identity"])
            observed = runner.complete_execution(raw, names, ignored,
                baseline[kind]["executed"]["preexisting_current_ignored"] if kind in baseline else None)
            exact(observed, suite["executed"], "Raw named test results differ from the group summary")
            if mode == "default":
                baseline[kind] = suite
            images[kept] = {"mode": mode, "kind": kind, "objects": []}
        compiled_path = directory + "/actual-compiler-dependencies.json"
        exact(evidence.files[compiled_path], row["actual_compiler_dependencies"], "Compiler dependency receipt differs")
        compiled = evidence.json(compiled_path)
        compiled_dependencies(evidence, directory, paths, compiled, source, extra, root)
        coordinator_receipt_roster(evidence, directory, paths, row["coordinator_readback"], mode)
        for role in runner.selected_components(mode):
            spec = runner.COORDINATORS[role]
            for index, record in enumerate(row["coordinator_readback"][role]):
                exact(evidence.json(directory + "/" + role + "-consumer-readback-" + str(index) + ".json"),
                      record, "Coordinator readback record differs")
                old = evidence.absolute(record["receipt"]["path"])
                prefix = str(PurePosixPath(paths[old]).parent) + "/"
                receipt_raw = evidence.read(paths[old])
                exact(identity(receipt_raw), {key: record["receipt"][key] for key in ("bytes", "sha256")},
                      "Actual coordinator receipt differs")
                inputs.require(evidence.read(evidence.absolute(record["receipt"]["retained"])) == receipt_raw,
                               "Retained coordinator receipt copy differs")
                actual = unique_json(receipt_raw)
                for key, value in (("schema", spec["schema"]), ("backend", backend), ("public", spec["entry"]),
                                   ("status", "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED"),
                                   ("production_activation", False)):
                    exact(actual[key], value, "Coordinator scope differs")
                stem = runner.object_stem(role)
                if role in runner.DIGEST_COMPONENTS:
                    actual_directory = str(PurePosixPath(record["receipt"]["path"]).parent)
                    fresh = runner.check_digest_archive(actual, components["recovery_digests"], source,
                                                        actual_directory, backend, role)
                    runner.check_digest_archive_readback(record["archive_readback"], source, backend, role, reader_inputs)
                else:
                    runner.check_archive_sources(actual, spec["profile"], source)
                raw = evidence.read(prefix + stem + "-raw.o")
                obj = evidence.read(prefix + stem + ".o")
                archive = evidence.read(prefix + spec["archive"])
                exact(identity(obj), record["object"], "Executed coordinator object differs")
                exact(identity(raw), {"bytes": actual["compiler_receipt"]["artifact_bytes"],
                                      "sha256": actual["compiler_receipt"]["artifact_sha256"]},
                      "Raw coordinator object differs from its actual compiler receipt")
                members = archive_reader.archive_members(archive, [(stem + ".o", spec["entry"])])
                inputs.require(members[0][1] == obj, "Archive member differs from actual linked coordinator")
                if role in runner.DIGEST_COMPONENTS:
                    for payload, key in ((raw, "raw_identity"), (obj, "object_identity"), (archive, "archive_identity")):
                        exact(identity(payload), fresh[key], "Retained recovery digest differs from fresh executed bytes")
                    checked = record["archive_readback"]
                    digest_reader = runner.module_at("hia.platform.generation_recovery_digests_v47.readback")
                    digest_reader.receipt_matches(actual, checked["independent_receipt"], Path(actual_directory), stem)
                    runner.check_digest_readback_artifacts(checked, role, {
                        spec["receipt"]: receipt_raw, stem + "-raw.o": raw, stem + ".o": obj, spec["archive"]: archive})
                elif role != "verify":
                    fresh = components[role]["backends"][backend]["build"]
                    for payload, key in ((raw, "raw_sha256"), (obj, "object_sha256"), (archive, "archive_sha256")):
                        exact(identity(payload)["sha256"], fresh[key], "Retained object differs from fresh component")
                    inputs.require(evidence.read(prefix + role + "-normalization-readback.o") == obj,
                                   "Independent object normalization differs")
                else:
                    checked = record["archive_readback"]
                    inputs.require(checked["status"] == "PASS" and checked["backend"] == backend
                                   and checked["source_core_and_fresh_raw_objects_replayed"] is True
                                   and checked["normalization_independently_replayed"] is True
                                   and checked["source_tool_and_artifact_intervals_unchanged"] is True,
                                   "Original V39 independent authority did not qualify the actual archive")
                for kind in runner.readback_kinds(role):
                    kept = evidence.absolute(retained["executables"][kind])
                    images[kept]["objects"].append((obj, spec["entry"], record["actual_executed_library_readback"][kind]))
    return {"report": report, "registry": registry_domain(registry_before), "extra": extra,
            "metadata": prepared["producer_metadata"],
            "tools": {name: {key: value[key] for key in ("bytes", "sha256")}
                      for name, value in prepared["tools"].items()}, "images": images}


def merge_groups(groups):
    exact(sorted(groups), sorted(GROUP_KEYS), "All five independently completed group results are required")
    first = groups[next(iter(GROUP_KEYS))]
    contexts = {}
    for group in GROUP_KEYS:
        current = groups[group]
        for key in ("registry", "extra", "metadata", "tools"):
            exact(first[key], current[key], "Different source, registry or compiler domains between groups")
        for kind in runner.PACKAGES:
            for key in ("registry", "ignored_registry", "executed", "features", "original_test_profile"):
                exact(first["report"]["contexts"]["current-default"]["suites"][kind][key],
                      current["report"]["contexts"]["current-default"]["suites"][kind][key],
                      "Repeated actual current default observations differ")
        rows = current["report"]["contexts"]
        if contexts:
            exact(sorted(set(contexts) & set(rows)), ["current-default"], "Unexpected duplicate native contexts")
        contexts.update(rows)
    runner.complete_contexts(contexts)
    return contexts


def finish_intervals(result, expected_head, output, before, evidence, python_before):
    """A final source, reader or artifact change invalidates any earlier claims."""
    try:
        for artifact in evidence.values():
            artifact.unchanged()
        if before is not None:
            after = inputs.source_snapshot(ROOT, expected_head)
            inputs.save(output / "source-after.json", after)
            exact(after, before, "Join reader or triggering source changed during replay")
        if python_before is not None:
            exact(runner.ordinary(Path(python_before["path"])),
                  {key: python_before[key] for key in ("bytes", "sha256")},
                  "Actual join Python changed during replay")
        if result["status"] == runner.SUCCESS:
            inputs.require(before is not None and python_before is not None,
                           "Join success has no complete reader/source interval")
            result["source_and_registry_intervals_unchanged"] = True
    except BaseException as error:
        result.update(status="FAIL", interval_failure=repr(error),
                      source_and_registry_intervals_unchanged=False,
                      current_complete_active_libraries_qualified=False,
                      current_verify_dispatch_payment_settlement_composition_qualified=False,
                      current_v48_common_readback_checkpoint_and_recovery_digests_qualified=False)


def _qualify_current(group_archives, expected_head, run_id, attempt, output):
    output = Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT), "Use fresh external join evidence")
    output.mkdir(parents=True)
    result = {"schema": runner.execution_scope.JOIN_SCHEMA, "status": "FAIL",
              "expected_head": expected_head, "run_id": run_id, "run_attempt": attempt,
              **{name: False for name in FALSE_FLAGS}, "raw_named_results_replayed": False,
              "all_selected_archive_and_elf_readbacks_replayed": False,
              "source_and_registry_intervals_unchanged": False}
    before, evidence, python_before = None, {}, None
    try:
        inputs.require(re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None
                       and re.fullmatch(r"[1-9][0-9]*", run_id) is not None
                       and re.fullmatch(r"[1-9][0-9]*", attempt) is not None, "Invalid workflow attempt identity")
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "source-before.json", before)
        result["execution_scope"] = runner.execution_scope.capture(before)
        python = Path(sys.executable).resolve(strict=True)
        python_before = {"path": str(python), **runner.ordinary(python)}
        result["join_python"] = python_before
        source = source_domain(before, expected_head, str(ROOT))
        reader = runner.compat.load_reader(ROOT, expected_head)
        graph, authority = reader.producer_graph(ROOT, expected_head)
        reader.revalidate_producer_graph(ROOT, expected_head, graph)
        inputs.require(graph["schema"] == "trnm.current-native-input-source-graph.v64", "Expected complete current V64 graph")
        exact(sorted(group_archives), sorted(GROUP_KEYS), "The exact five group archives are required")
        groups = {}
        for group, path in group_archives.items():
            stem = "gc64-" + run_id + "-" + attempt + "-" + GROUP_KEYS[group]
            evidence[group] = ArchiveEvidence(path, stem)
            checked = validate_group(evidence[group], group, expected_head, run_id, attempt, source, graph)
            replay = evidence[group].replay_images(checked.pop("images"))
            inputs.save(output / (group + "-actual-elf-readbacks.json"), replay)
            groups[group] = checked
            evidence[group].cached.clear()
        contexts = merge_groups(groups)
        result.update(status=runner.SUCCESS, unique_contexts=len(contexts),
                      actual_context_executions=sum(len(runner.contexts_for_group(group)) for group in GROUP_KEYS),
                      current_complete_active_libraries_qualified=True,
                      current_verify_dispatch_payment_settlement_composition_qualified=True,
                      current_v48_common_readback_checkpoint_and_recovery_digests_qualified=True,
                      raw_named_results_replayed=True, all_selected_archive_and_elf_readbacks_replayed=True,
                      contexts=contexts, archives={key: {"path": str(value.path), **value.identity}
                                                   for key, value in evidence.items()})
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        finish_intervals(result, expected_head, output, before, evidence, python_before)
        inputs.save(output / "result.json", result)
    return result


def qualify(group_archives, expected_head, run_id, attempt, output):
    with inputs.verified_imports(ROOT, expected_head):
        return _qualify_current(group_archives, expected_head, run_id, attempt, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*GROUP_KEYS, "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("expected-head", "run-id", "run-attempt"):
        parser.add_argument("--" + name, required=True)
    for name in ("baseline-root", "source-parent-root", "incoming-root", "phase2-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name, environment in (("baseline_root", inputs.BASELINE_ENV), ("source_parent_root", inputs.SOURCE_PARENT_ENV),
                              ("incoming_root", inputs.INCOMING_ENV), ("phase2_root", inputs.PHASE2_ENV)):
        os.environ[environment] = str(getattr(args, name).resolve(strict=True))
    report = qualify({group: getattr(args, group.replace("-", "_")) for group in GROUP_KEYS},
                     args.expected_head, args.run_id, args.run_attempt, args.output)
    print(json.dumps({key: report[key] for key in ("schema", "status", "expected_head")}))
    return 0 if report["status"] == runner.SUCCESS else 1


if __name__ == "__main__":
    sys.exit(main())
