"""Rebuild the six Node archives against the integrated source checkout.

The immutable predecessor installers retain their original admission rules.
This publisher uses their unchanged production builders and archive validators,
preserves both parent source rosters, and records only fresh emission evidence.
Native execution and Cargo qualification are separate steps.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_integrated_source_v1/"
SELF = PREFIX + "publish.py"
ROSTER = PREFIX + "source_roster.json"
ROSTER_ID = {
    "bytes": 342349,
    "sha256": "d938cc4a520abea54875fa332c62f54de92df8b5ebda2b52f5727a76653f940d",
}
COMPILER_ID = {
    "bytes": 673903,
    "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54",
}
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
WORKER_NATIVE = "trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/"
WORKER_MANIFESTS = (
    "ack_append_source.json", "ingress_flush_update_source.json",
    "journal_append_line_break_manifest.json", "journal_blank_record_manifest.json",
    "journal_byte_extent_manifest.json", "journal_record_capacity_manifest.json",
    "log_append_source.json", "shell_program_manifest.json", "task_lock_source.json",
    "worker_clock_source.json", "worker_decisions_source.json",
)
GROUPS = (
    ("initialization", "node_directory_names29_v1", "node_init_io", "node_init_elf"),
    ("directory", "node_directory_sync_v1", "node_directory_sync", "directory_archive"),
    ("database", "node_db_metadata_statx_v1", "node_db_metadata_statx", "db_metadata_archive"),
    ("owner", "node_owner_metadata_statx_v1", "node_owner_metadata_statx", "owner_metadata_archive"),
    ("path", "node_path_primitives_v1", "node_path_primitives", "path_primitives_archive"),
    ("existing", "node_existing_owner_lock_v1", "node_existing_owner_lock", "existing_owner_archive"),
)
OUTPUT_NAMES = tuple(
    stem + suffix for _, _, stem, _ in GROUPS
    for suffix in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs")
)
ADDITIONAL = (
    SELF, ROSTER, PREFIX + "README.md",
    "hia/tests/test_node_integrated_publication.py",
    "hia/platform/worker_shell_leaf_v1/static_build.py",
    "hia/platform/worker_shell_leaf_v1/CONTRACT.md",
    "hia/tests/rust_worker_shell_profiles_coexist.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/shell_leaf_build.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program_leaf.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_archive.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_manifest.json",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_binding.rs",
    "trillionnium/crates/trnm-worker-agent/native/worker_collector_manifest.json",
    "trillionnium/crates/trnm-worker-agent/native/worker_collector_archive.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_collector_binding.rs",
    "scripts/ci/hia_exact_ci_graph_v58.py",
    "scripts/ci/test_hia_exact_ci_graph_v58.py",
    ".github/workflows/hia-current-cargo-graph-v58.yml",
    "config/pon/hia-current-cargo-graph-v58.json",
    "hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz",
    "hia/qualification/current-cargo-graph-v56/historical-workflow.yml",
    "tests/fuzz/README.md",
    "trillionnium/crates/trnm-audit-events/README.md",
    "trillionnium/crates/trnm-bench/README.md",
    "trillionnium/crates/trnm-checkpoint-store/README.md",
    "trillionnium/crates/trnm-checkpoint-types/README.md",
    "trillionnium/crates/trnm-control-plane/README.md",
    "trillionnium/crates/trnm-crypto-primitives/README.md",
    "trillionnium/crates/trnm-data-availability/README.md",
    "trillionnium/crates/trnm-escrow-vault/README.md",
    "trillionnium/crates/trnm-executor/README.md",
    "trillionnium/crates/trnm-governance-guard/README.md",
    "trillionnium/crates/trnm-mempool/README.md",
    "trillionnium/crates/trnm-mvcc-fee/README.md",
    "trillionnium/crates/trnm-oracle/README.md",
    "trillionnium/crates/trnm-peer-lease/README.md",
    "trillionnium/crates/trnm-pon-node/README.md",
    "trillionnium/crates/trnm-protocol/README.md",
    "trillionnium/crates/trnm-release-bundle/README.md",
    "trillionnium/crates/trnm-research-protocol/README.md",
    "trillionnium/crates/trnm-service-settlement/README.md",
    "trillionnium/crates/trnm-state-import/README.md",
    "trillionnium/crates/trnm-task-kernel/README.md",
    "trillionnium/crates/trnm-transport/README.md",
    "trillionnium/crates/trnm-verification-profiles/README.md",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def exact_json(raw):
    def unique(rows):
        value = {}
        for key, item in rows:
            require(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique)


def safe_name(name):
    require(isinstance(name, str) and name and "\\" not in name
            and not PurePosixPath(name).is_absolute()
            and PurePosixPath(name).as_posix() == name
            and ".." not in PurePosixPath(name).parts,
            "non-canonical relative input path")
    return name


def frame(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def read_regular(root, name):
    root = Path(root).absolute()
    path = root / safe_name(name)
    require(root.resolve() == root and path.resolve() == path,
            "linked source or artifact path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "input must be one regular file: " + name)
    raw = path.read_bytes()
    require(frame(before) == frame(path.lstat()), "input changed while reading: " + name)
    return raw


def capture(root, names):
    return {name: identity(read_regular(root, name)) for name in sorted(names)}


def validator_module(name):
    """Load retained standalone validators without changing their source bytes."""
    package = "hia.platform.node_initialization_current_v1."
    core = importlib.import_module(package + "node_init_elf")
    if name == "node_init_elf":
        return core
    previous = sys.modules.get("node_init_elf")
    require(previous is None or previous is core, "conflicting archive validator module")
    sys.modules["node_init_elf"] = core
    try:
        validator = importlib.import_module(package + name)
        require(Path(validator.__file__).absolute()
                == ROOT / "hia/platform/node_initialization_current_v1" / (name + ".py"),
                "archive validator loaded outside the captured source")
        return validator
    finally:
        if previous is None:
            del sys.modules["node_init_elf"]


def source_names(root):
    raw = read_regular(root, ROSTER)
    require(identity(raw) == ROSTER_ID, "immutable parent source roster differs")
    roster = exact_json(raw)
    require(roster["schema"] == "trnm.node-integrated-source.roster.v1"
            and len(roster["sources"]) == len(set(roster["sources"])) == 4615,
            "parent source roster was reduced or duplicated")
    names = set(roster["sources"]) | set(ADDITIONAL)
    for manifest_name in WORKER_MANIFESTS:
        name = WORKER_NATIVE + manifest_name
        sources = exact_json(read_regular(root, name))["sources"]
        require(isinstance(sources, dict) and sources, "active Worker source map is absent")
        for dependency, expected in sources.items():
            require(identity(read_regular(root, dependency)) == expected,
                    "active Worker publication is stale: " + dependency)
        names.add(name)
        names.update(sources)
    for _, module_name, _, _ in GROUPS:
        producer = importlib.import_module("hia.platform." + module_name + ".static_build")
        names.update(getattr(producer, "SOURCES", ()))
        names.update(producer.REQUIRED_CALLERS)
    require(not names.intersection(NATIVE + name for name in OUTPUT_NAMES),
            "generated Node publication cannot be its own source")
    return tuple(sorted(safe_name(name) for name in names))


def absolute_value(value):
    return isinstance(value, str) and (
        value.startswith(("/", "file://", "\\"))
        or (len(value) > 2 and value[0].isalpha() and value[1] == ":"
            and value[2] in ("/", "\\")))


def public_manifest(manifest, folder, allow_system_tools=False):
    """Project only verified compiler output locators to producer-relative paths."""
    folder = Path(folder).absolute()
    require(folder.resolve() == folder, "non-canonical producer directory")
    projected = copy.deepcopy(manifest)
    observations = []

    def walk(original, public, path=()):
        if isinstance(original, dict):
            for key, value in original.items():
                require(not absolute_value(key), "absolute manifest key")
                if absolute_value(value):
                    if (allow_system_tools and key == "path" and len(path) == 2
                            and path[0] == "tools" and path[1] in ("ar", "as", "nm", "objcopy")):
                        require(value == "/usr/bin/x86_64-linux-gnu-" + path[1]
                                and set(original) == {"path", "bytes", "sha256"},
                                "unexpected native tool locator")
                        tool = Path(value)
                        require(identity(read_regular(tool.parent, tool.name))
                                == {k: original[k] for k in ("bytes", "sha256")},
                                "native tool identity differs from actual executable")
                        continue
                    require(key == "output"
                            and original.get("schema") == "trnm.hia.selfhost-build.v1"
                            and original.get("status") == "native_emitted_not_executed"
                            and original.get("ok") is True
                            and original.get("kind") == "object"
                            and original.get("compiler_sha256") == COMPILER_ID["sha256"],
                            "unexpected absolute manifest locator")
                    artifact = Path(value)
                    require(artifact.is_absolute() and artifact.resolve() == artifact,
                            "compiler output is not a canonical actual artifact")
                    relative = artifact.relative_to(folder).as_posix()
                    actual = identity(read_regular(folder, relative))
                    require(original.get("artifact_bytes") == actual["bytes"]
                            and original.get("artifact_sha256")
                            == original.get("object_sha256") == actual["sha256"],
                            "compiler output receipt differs from actual artifact")
                    public[key] = relative
                    observations.append({"field": list(path + (key,)),
                                         "output": relative, "artifact": actual})
                else:
                    walk(value, public[key], path + (key,))
        elif isinstance(original, list):
            for index, value in enumerate(original):
                require(not absolute_value(value), "unexpected absolute manifest list value")
                walk(value, public[index], path + (index,))
        else:
            require(not absolute_value(original), "unexpected absolute manifest value")

    walk(manifest, projected)
    require(observations, "fresh compiler output receipts are absent")
    restored = copy.deepcopy(projected)
    for row in observations:
        left, right = restored, manifest
        for key in row["field"][:-1]:
            left, right = left[key], right[key]
        key = row["field"][-1]
        left[key] = right[key]
    require(restored == manifest, "non-locator receipt fields changed during projection")
    return projected, observations


def validate(group, validator, manifest, archive_hex, sources):
    if group == "initialization":
        require(manifest["caller_sources"] == sources,
                "initialization lost the complete integrated caller roster")
        for key in ("source_files", "support_files", "tooling_files"):
            require(all(sources.get(name) == value for name, value in manifest[key].items()),
                    "initialization producer source differs: " + key)
        return validator.validate_archive(archive_hex, manifest)
    require(manifest["sources"] == sources, "Node archive source roster differs")
    if group == "directory":
        return validator.validate_directory_archive(archive_hex, manifest)
    method = {"database": "validate_db_archive", "owner": "validate_owner_archive",
              "path": "validate_path_archive", "existing": "validate_existing_owner_archive"}[group]
    return getattr(validator, method)(archive_hex, manifest, sources)


def render(group, validator, public_raw, sources):
    from hia.platform.node_initialization_current_v1 import install_publication as prior
    if group == "initialization":
        raw = prior.render_initialization_binding(public_raw, sources, validator)
    elif group == "directory":
        raw = prior.render_directory_binding(public_raw, sources, validator)
    else:
        raw = validator.render_binding(public_raw)
    lines = raw.splitlines(keepends=True)
    lines[0] = ("// Generated by " + SELF + ".\n").encode()
    return b"".join(lines)


def install_files(root, files, baseline):
    """Replace only the reviewed generated files, refusing concurrent edits."""
    require(set(files) == set(baseline) == set(OUTPUT_NAMES), "publication output roster differs")
    staged = {}
    installed = []
    try:
        for name, raw in files.items():
            destination = root / NATIVE / name
            require(read_regular(root, NATIVE + name) == baseline[name],
                    "publication destination changed before installation")
            fd, path = tempfile.mkstemp(prefix=".node-publication-", dir=destination.parent)
            staged[name] = Path(path)
            with os.fdopen(fd, "wb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(path, stat.S_IMODE(destination.stat().st_mode))
        for name in sorted(files):
            require(read_regular(root, NATIVE + name) == baseline[name],
                    "publication destination changed during installation")
            os.replace(staged[name], root / NATIVE / name)
            installed.append(name)
        require(all(read_regular(root, NATIVE + name) == raw for name, raw in files.items()),
                "installed publication readback differs")
    except BaseException:
        # Roll back only files still containing this invocation's own bytes.
        for name in installed:
            destination = root / NATIVE / name
            if read_regular(root, NATIVE + name) == files[name]:
                destination.write_bytes(baseline[name])
        raise
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)


def build(compiler, output, install=False):
    root = ROOT
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=root, check=True)
    compiler, output = Path(compiler).absolute(), Path(output).absolute()
    require(compiler.resolve() == compiler and identity(read_regular(compiler.parent, compiler.name))
            == COMPILER_ID, "native compiler identity differs")
    require(output.resolve() == output and not output.exists() and not output.is_symlink()
            and root not in output.parents, "output must be new and outside the source checkout")
    names = source_names(root)
    sources = capture(root, names)
    validators = {group: validator_module(name) for group, _, _, name in GROUPS}
    baseline = {name: read_regular(root, NATIVE + name) for name in OUTPUT_NAMES}
    output.mkdir(mode=0o700)
    publication = output / "publication"
    publication.mkdir()
    files, reports = {}, {}
    for group, module_name, stem, validator_name in GROUPS:
        folder = output / group
        producer = importlib.import_module("hia.platform." + module_name + ".static_build")
        validator = validators[group]
        if group == "initialization":
            manifest = producer.build(root, root, folder, compiler,
                                      COMPILER_ID["sha256"], root, names)
        else:
            manifest = producer.build(root, folder, compiler, caller_sources=names)
        manifest_name = stem + "_selfhost.manifest.json"
        raw_manifest = read_regular(folder, manifest_name)
        require(exact_json(raw_manifest) == manifest, "actual producer manifest readback differs")
        archive_hex = read_regular(folder, stem + "_selfhost.hex")
        archive, members = validate(group, validator, manifest, archive_hex, sources)
        require(archive == read_regular(folder, "libtrnm_" + stem + "_hia.a"),
                "validated archive differs from actual producer artifact")
        projected, receipts = public_manifest(manifest, folder, allow_system_tools=group == "path")
        require(validate(group, validator, projected, archive_hex, sources) == (archive, members),
                "public receipt projection changed archive validation")
        public_raw = encoded(projected)
        files[stem + "_selfhost.hex"] = archive_hex
        files[manifest_name] = public_raw
        files[stem + "_binding.rs"] = render(group, validator, public_raw, sources)
        reports[group] = {
            "archive": identity(archive), "member_count": len(members),
            "private_raw_manifest": identity(raw_manifest),
            "public_manifest": identity(public_raw),
            "verified_relative_receipts": receipts,
        }
        print(json.dumps({"group": group, "status": "EMITTED_AND_VALIDATED",
                          "members": len(members), "bound_sources": len(sources)}), flush=True)
    require(source_names(root) == names and capture(root, names) == sources,
            "source or transitive roster changed during six-archive publication")
    require(identity(read_regular(compiler.parent, compiler.name)) == COMPILER_ID,
            "compiler changed during publication")
    for name, raw in files.items():
        (publication / name).write_bytes(raw)
    if install:
        install_files(root, files, baseline)
    report = {
        "schema": "trnm.node-integrated-source.publication.v1",
        "status": "EMITTED_AND_VALIDATED", "installed": install,
        "compiler": COMPILER_ID, "source_count": len(sources),
        "source_map_identity": identity(encoded(sources)),
        "parent_source_roster": ROSTER_ID,
        "archives": reports,
        "generated": {NATIVE + name: identity(raw) for name, raw in sorted(files.items())},
        "whole_node_qualified": False, "whole_chain_native": False,
        "production_activation": False,
    }
    (output / "result.json").write_bytes(encoded(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.compiler, args.output, args.install)
    print(json.dumps({"status": result["status"], "installed": result["installed"],
                      "sources": result["source_count"], "archives": len(result["archives"])}))


if __name__ == "__main__":
    main()
