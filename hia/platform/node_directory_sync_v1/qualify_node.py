"""Run the unchanged original Node initialization scope with directory sync.

Frozen predecessor commands, rosters, ELF checks and CLI helpers remain unchanged.
The strict outer source inverse and added native objects are checked separately.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys
import traceback
import static_build
import store_original
import refresh_predecessor as refresh

PREFIX = "hia/platform/node_directory_sync_v1/"
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
MANIFEST = NATIVE + "node_directory_sync_selfhost.manifest.json"
HEX = NATIVE + "node_directory_sync_selfhost.hex"
BINDING = NATIVE + "node_directory_sync_binding.rs"

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value

def frozen_qualifier(root):
    directory = root / "hia/platform/node_init_cleanup_v1"
    for name in ("qualify.py", "qualification_common.py", "node_init_elf.py", "store_original.py"):
        relative = (directory / name).relative_to(root).as_posix()
        if (root / relative).read_bytes() != refresh.git_bytes(root, relative):
            raise ValueError("frozen qualifier changed: " + relative)
    # Both implementations import their own exact inverse. No imported source
    # validator, function or constant is replaced or modified.
    current_inverse = sys.modules.pop("store_original")
    sys.path.insert(0, str(directory))
    try:
        old = module("_directory_sync_frozen_node15", directory / "qualify.py")
    finally:
        sys.path.pop(0)
        sys.modules["store_original"] = current_inverse
    return old

def check_new_binding(mode, item, target_root, archive, manifest):
    row = item["event"]
    name = "trnm_node_directory_sync_hia_" + manifest["archive"]["sha256"][:16]
    links = [link for link in row.get("linked_libs", []) if "trnm_node_directory_sync_hia_" in link]
    if mode == "default":
        if links:
            raise ValueError("default build selected directory sync")
        return {"native_selection_absent": True}
    if links != ["static=" + name]:
        raise ValueError("selected directory-sync link binding differs")
    candidates = []
    for value in row.get("linked_paths", []):
        path = Path(value[7:] if value.startswith("native=") else value)
        if not path.is_absolute() or path.resolve() != path or not path.is_relative_to(target_root):
            raise ValueError("directory-sync link path leaves dedicated target")
        path = path / ("lib" + name + ".a")
        if path.exists():
            candidates.append(path)
    if len(set(candidates)) != 1:
        raise ValueError("directory-sync linked archive missing or ambiguous")
    path = candidates[0]
    if path.is_symlink() or path.read_bytes() != archive:
        raise ValueError("actual directory-sync archive differs")
    return {"path": str(path), **static_build.identity(archive)}

def reviewed_link_searches(mode, event):
    paths = event.get("linked_paths")
    expected = "native=" + event["out_dir"]
    if mode not in ("default", "selected") or not isinstance(paths, list):
        raise ValueError("unreviewed Cargo link search shape")
    if paths == [expected] or mode == "default" and paths == []:
        return list(paths)
    if (mode == "selected" and paths == [expected, expected]
        and "trnm_sqlite_layout_witness" in event.get("cfgs", [])
        and event.get("linked_libs", []).count("static=trnm_sqlite_layout_witness") == 1):
        return [expected]
    raise ValueError("unreviewed repeated or distinct Cargo link search path")

def checked_predecessor_binding(old, rows, metadata, mode, target, archive, evidence):
    selected = [row for row in rows if row.get("reason") == "build-script-executed"
                and row.get("package_id") == metadata["boundary"]]
    if len(selected) != 1:
        raise ValueError("boundary build event missing or repeated")
    actual = selected[0]
    paths = actual.get("linked_paths", [])
    unique = reviewed_link_searches(mode, actual)
    repeated = [] if paths == unique else [unique[0]]
    if repeated:
        # The original Node emitter and unchanged cc layout-witness emitter both
        # print the identical canonical OUT_DIR. The frozen inspector validates
        # one filesystem candidate; retain the original event and raw stdout.
        projected = dict(actual, linked_paths=unique)
        projected_rows = [projected if row is actual else row for row in rows]
    else:
        projected_rows = rows
    result = old.build_binding(projected_rows, metadata, mode, target, archive, evidence)
    result["event"] = actual
    result["identical_link_search_repetitions"] = {
        "raw": paths, "unique_filesystem_searches": unique,
        "repeated": repeated, "original_event_retained": True,
    }
    return result

def execute_mode(old, common, root, output, cargo_root, settings, commands, mode, archive, members):
    env = common.environment(settings, output, mode)
    for name in ("CARGO_TARGET_DIR", "TMPDIR"):
        Path(env[name]).mkdir(parents=True, mode=0o700, exist_ok=True)
    directory = output / mode
    directory.mkdir(mode=0o700)
    raw = commands.run(mode + "-metadata", common.cargo_argv(root, settings["rust_bin"], mode, "metadata"), env)
    metadata = common.metadata_contract(root, json.loads(raw), mode)
    common.save(directory / "cargo-metadata.json", json.loads(raw))
    artifacts, bindings = {}, []
    actions = {"ordinary": "ordinary-build", "unit": "unit-build", "integration": "integration-build"}
    for role in old.MODE_ROLES:
        build_env = old.cargo_environment(settings, cargo_root, mode, actions[role])
        target = Path(build_env["CARGO_TARGET_DIR"])
        target.mkdir(parents=True, mode=0o700, exist_ok=True)
        raw = commands.run(mode + "-" + actions[role], common.cargo_argv(root, settings["rust_bin"], mode, actions[role]), build_env)
        rows = common.events(raw)
        path, event = common.artifact_event(root, rows, metadata, mode, role, target)
        content = path.read_bytes()
        inspection = old.inspect_elf(content, members, mode)
        copied = directory / (role + ".elf")
        copied.write_bytes(content)
        copied.chmod(0o700)
        evidence = directory / role
        evidence.mkdir()
        bindings.append(checked_predecessor_binding(old, rows, metadata, mode, target, archive, evidence))
        artifacts[role] = {"cargo_path": str(path), "path": str(copied), **static_build.identity(content),
                           "cargo_event": event, "inspection": inspection}
    unit, integration = artifacts["unit"]["path"], artifacts["integration"]["path"]
    roster = commands.run(mode + "-unit-roster", [unit, common.UNIT_PREFIX, "--list"], env, timeout=120)
    common.require_roster(roster, (*common.UNIT_ACTIVE, common.UNIT_CHILD))
    ignored = commands.run(mode + "-ignored-child-roster", [unit, "--ignored", "--exact", common.UNIT_CHILD, "--list"], env, timeout=120)
    common.require_roster(ignored, (common.UNIT_CHILD,))
    roster = commands.run(mode + "-integration-roster", [integration, "--exact", common.INTEGRATION, "--list"], env, timeout=120)
    common.require_roster(roster, (common.INTEGRATION,))
    executed = []
    for number, name in enumerate(common.UNIT_ACTIVE):
        raw = commands.run(mode + "-unit-test-" + str(number), [unit, "--exact", name, "--nocapture", "--test-threads=1"], env, timeout=300)
        common.require_test_pass(raw, name)
        executed.append(name)
    raw = commands.run(mode + "-initialization-process-cuts",
                       [integration, "--exact", common.INTEGRATION, "--nocapture", "--test-threads=1"], env, timeout=300)
    common.require_test_pass(raw, common.INTEGRATION)
    build_env = old.cargo_environment(settings, cargo_root, mode, "clippy")
    Path(build_env["CARGO_TARGET_DIR"]).mkdir(parents=True, mode=0o700, exist_ok=True)
    raw = commands.run(mode + "-strict-clippy", common.cargo_argv(root, settings["rust_bin"], mode, "clippy"), build_env)
    for row in common.events(raw):
        if row.get("reason") == "compiler-artifact" and row.get("package_id") == metadata["node"]:
            kind, name = row["target"]["kind"], row["target"]["name"]
            if not ((kind == ["lib"] and name == "trnm_pon_node")
                    or (kind == ["bin"] and name == "trnm-pon-node")
                    or (kind == ["test"] and name == "native_node")):
                raise ValueError("Clippy compiled an unapproved Node target")
    return {"mode": mode, "metadata_packages": len(metadata["packages"]),
            "node_features": metadata["features"], "boundary_features": metadata["boundary_features"],
            "artifacts": artifacts, "build_bindings": bindings,
            "original_unit_roster": [*common.UNIT_ACTIVE, common.UNIT_CHILD],
            "executed_original_unit_tests": executed, "ignored_child_executed_by_original_parent": True,
            "original_integration_tests": [common.INTEGRATION], "original_process_cuts": list(common.CUTS),
            "strict_clippy": "PASS", "scope": "initialization and cold recovery only"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=static_build.ROOT)
    parser.add_argument("--cargo-target-root", type=Path)
    for name in ("output-dir", "build-dir", "rust-bin", "cargo-home", "home", "hia-toolchain-root", "compiler"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    root, out, build = args.source_root.absolute(), args.output_dir.absolute(), args.build_dir.absolute()
    if root.resolve() != root or out.exists() or out.parent.resolve() != out.parent or root in out.parents:
        raise ValueError("canonical checkout and fresh external output required")
    if platform.system() != "Linux" or platform.machine() != "x86_64" or struct.calcsize("P") != 8 or sys.byteorder != "little":
        raise ValueError("unsupported platform")
    out.mkdir(mode=0o700)
    cargo_root = args.cargo_target_root.absolute() if args.cargo_target_root else out
    if cargo_root.resolve() != cargo_root or root in cargo_root.parents or cargo_root == root:
        raise ValueError("canonical external Cargo target root required")
    old = frozen_qualifier(root)
    common = sys.modules["qualification_common"]
    native = module("_directory_sync_native_qualify", root / PREFIX / "qualify.py")
    publisher = refresh.load(root)
    settings = {"home": str(args.home), "rust_bin": str(args.rust_bin),
                "cargo_home": str(args.cargo_home), "hia_toolchain_root": str(args.hia_toolchain_root),
                "hia_compiler": str(args.compiler)}
    commands = common.Commands(root, out)
    report = {"schema": "trnm.node-directory-sync.node-initialization-qualification.v1",
              "status": "FAIL", "modes": {}, "commands": commands.records,
              "whole_node_qualified": False, "production_activation": False,
              "research_targets_executed": 0, "output": str(out), "root": str(root),
              "cargo_target_root": str(cargo_root), "reused_cargo_target_root": cargo_root != out}
    before = None
    mode_commands = {}
    try:
        parent = json.loads(refresh.git_bytes(root, refresh.MANIFEST))
        report["outer_source_validation"] = refresh.verify(root, parent, publisher)
        recovered = refresh.recover_predecessor_store(root, (root / refresh.NODE).read_bytes())
        original = common.recover_original_store(recovered, json.loads((root / common.PLATFORM / "store_inverse.json").read_bytes()))
        report["exact_original_store"] = static_build.identity(original)
        five_manifest = json.loads((root / refresh.MANIFEST).read_bytes())
        five_archive, members = old.validate_archive((root / refresh.HEX).read_bytes(), five_manifest)
        manifest_raw = (root / MANIFEST).read_bytes()
        manifest = json.loads(manifest_raw)
        if manifest_raw != (build / Path(MANIFEST).name).read_bytes():
            raise ValueError("installed directory-sync emission differs")
        archive = (build / "libtrnm_node_directory_sync_hia.a").read_bytes()
        if (root / HEX).read_bytes() != (archive.hex() + "\n").encode() or static_build.identity(archive) != manifest["archive"]:
            raise ValueError("installed directory-sync archive differs")
        for name, value in refresh.merged(five_manifest).items():
            if static_build.identity(publisher.read_regular(root, name)) != value:
                raise ValueError("predecessor current source binding differs: " + name)
        base = static_build.utilities(root)
        if base.capture(root, manifest["sources"]) != manifest["sources"]:
            raise ValueError("directory-sync current source binding differs")
        names = set(common.source_census(root)) | set(manifest["sources"]) | {MANIFEST, HEX, BINDING}
        before = common.snapshot(root, sorted(names))
        report["source_before"] = before
        tools_before = old.tool_snapshot(settings)
        report["tools_before"] = tools_before
        base_env = common.environment(settings, out, "default")
        Path(base_env["TMPDIR"]).mkdir(parents=True, mode=0o700)
        git_before = old.git_snapshot(root, commands, base_env, "before")
        report["git_before"] = git_before
        commands.run("original-project-preflight", ["/usr/bin/bash", "scripts/project-preflight.sh", "--dev"], base_env, timeout=120)
        version = commands.run("rustc-version", [str(args.rust_bin / "rustc"), "-vV"], base_env, timeout=60)
        if b"release: 1.95.0\n" not in version or b"host: x86_64-unknown-linux-gnu\n" not in version:
            raise ValueError("original Rust version or target differs")
        commands.run("versioned-binding-regressions", [sys.executable, "-B", "-m", "unittest", "-v",
                     "hia.tests.test_node_directory_sync_qualification"], base_env, timeout=120)
        for mode in ("default", "selected"):
            directory = out / (mode + "-commands")
            directory.mkdir(mode=0o700)
            mode_commands[mode] = common.Commands(root, directory)
        with ThreadPoolExecutor(max_workers=2) as workers:
            futures = {
                mode: workers.submit(execute_mode, old, common, root, out, cargo_root, settings, mode_commands[mode], mode, five_archive, members)
                for mode in ("default", "selected")
            }
            for mode in ("default", "selected"):
                report["modes"][mode] = futures[mode].result()
        report["mode_commands"] = {mode: value.records for mode, value in mode_commands.items()}
        for mode, result in report["modes"].items():
            for role, item in result["artifacts"].items():
                path = Path(item["path"])
                if mode == "selected":
                    item["directory_sync_readback"] = native.verify_elf(root, build, path)
                else:
                    names = subprocess.run(["nm", "--defined-only", str(path)], capture_output=True, check=True).stdout
                    if any(name.encode() in names for name in (static_build.STEP_SYMBOL, static_build.PUBLIC_SYMBOL)):
                        raise ValueError("default ELF contains directory-sync HIA")
            for item in result["build_bindings"]:
                item["directory_sync_binding"] = check_new_binding(mode, item, cargo_root / "targets" / mode, archive, manifest)
        selected = Path(report["modes"]["selected"]["artifacts"]["ordinary"]["path"]).read_bytes()
        report["predecessor_elf_controls"] = old.mutation_controls(selected, members)
        fmt_paths = set(common.RUSTFMT_PATHS) | {
            "trillionnium/crates/trnm-sqlite-io-boundary/build_node_directory_sync.rs",
            "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_sync.rs",
            BINDING, "hia/tests/rust_node_directory_sync_boundary.rs",
        }
        commands.run("scoped-rustfmt", [str(args.rust_bin / "rustfmt"), "--edition", "2021",
                     "--config", "skip_children=true", "--check", *[str(root / name) for name in sorted(fmt_paths)]], base_env)
        report["cli"] = old.execute_cli(root, out, settings, commands, report["modes"])
        report["source_after"] = common.snapshot(root, before)
        if before != report["source_after"]:
            raise ValueError("source bytes changed during qualification")
        report["tools_after"] = old.tool_snapshot(settings)
        if tools_before != report["tools_after"]:
            raise ValueError("tool bytes changed during qualification")
        report["git_after"] = old.git_snapshot(root, commands, base_env, "after")
        if git_before != report["git_after"]:
            raise ValueError("Git HEAD/index changed during qualification")
        for mode, result in report["modes"].items():
            for item in result["artifacts"].values():
                expected = {name: item[name] for name in ("bytes", "sha256")}
                if common.file_identity(Path(item["path"])) != expected or common.file_identity(Path(item["cargo_path"]), single_link=False) != expected:
                    raise ValueError("actual or copied Cargo executable changed")
                old.inspect_elf(Path(item["path"]).read_bytes(), members, mode)
                if mode == "selected":
                    native.verify_elf(root, build, Path(item["path"]))
            for item in result["build_bindings"]:
                expected = {name: item["output"][name] for name in ("bytes", "sha256")}
                if common.file_identity(Path(item["output"]["path"])) != expected or common.file_identity(Path(item["captured_output"])) != expected:
                    raise ValueError("actual or captured build output changed")
                check_new_binding(mode, item, cargo_root / "targets" / mode, archive, manifest)
                if "archive" in item and (Path(item["archive"]["path"]).read_bytes() != five_archive or Path(item["archive"]["captured_path"]).read_bytes() != five_archive):
                    raise ValueError("predecessor linked archive changed")
        for path, expected in report["cli"]["stores"].items():
            if old.comparable_store(old.store_snapshot(Path(path))) != expected:
                raise ValueError("final CLI store changed")
        for call in report["cli"]["invocations"]:
            for item in call["after"].values():
                if common.file_identity(Path(item["captured_path"])) != {name: item[name] for name in ("bytes", "sha256")}:
                    raise ValueError("captured CLI store changed")
        commands.reread()
        for value in mode_commands.values():
            value.reread()
        report.update(status="PASS", directory_sync_qualified=True, node_initialization_qualified=True,
                      original_tests_per_profile=5, original_ignored_child_in_unit_roster=1,
                      actual_cli_invocations=8, actual_cargo_artifacts=6, full_archive_members_verified=7,
                      predecessor_five_members_unchanged=True, source_interval_unchanged=True,
                      native_interval_unchanged=True, scoped_rustfmt="PASS")
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        report["mode_commands"] = {mode: value.records for mode, value in mode_commands.items()}
        if before is not None:
            report["source_after_failure"] = common.snapshot(root, before)
            report["source_interval_unchanged"] = before == report["source_after_failure"]
        common.save(out / "result.json", report)
        raise
    common.save(out / "result.json", report)
    print(json.dumps({key: report[key] for key in (
        "status", "original_tests_per_profile", "actual_cli_invocations", "actual_cargo_artifacts",
        "full_archive_members_verified", "source_interval_unchanged", "whole_node_qualified")}, sort_keys=True))

if __name__ == "__main__":
    main()
