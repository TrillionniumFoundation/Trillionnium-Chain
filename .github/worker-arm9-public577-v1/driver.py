"""Run the unchanged current ARM publisher once, externally, on the disk profile."""
from __future__ import annotations
import json, os, platform, stat, subprocess, sys, time, traceback
from pathlib import Path
if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
    raise RuntimeError("Optimized Python is forbidden")
sys.dont_write_bytecode = True
from bundle import (MOUNT, HERE, PUBLISHER_PATH, PUBLISHER_PIN, encoded, ident, need, put, read,
                    unique, content, identity_fields, file_observation, load_helpers, git_metadata,
                    raw_git_context, disk_profile, environment, git, owner_document)

ROOT = Path(MOUNT) / "final-source-r1/source"
OUT = Path(MOUNT) / "arm9-output-r1"
LOG = Path(MOUNT) / "evidence/arm9-launch-r1"
COMPILER = Path("/opt/trnm/hepta-62649")
RUST = Path("/opt/trnm/rustup/toolchains/1.95.0-aarch64-unknown-linux-gnu/bin")
PLATFORM = Path("/opt/trnm/task-inputs/platform.o")
JOURNAL = Path("/opt/trnm/task-inputs/journal.bin")
INNER_SCHEMA = "trnm.worker-proc-public577-registry-arm-publication.v1"
INNER_STATUS = "NINE_ARM_CARRIERS_PRODUCED_WITH_EXACT_PROC_SOURCE_TRANSITION"
SCHEMA = "trnm.native.original-public577-arm-nine-after-subreaper-external.v1"
SUCCESS = "PASS_ORIGINAL_NINE_ARM_EXTERNAL_AFTER_SUBREAPER_ON_DISK_PROFILE"
LABELS = {"physical-preflight", "private-preflight", "clock-emit", "clock-finish", "process-emit", "process-finish",
          "shell-leaf", "task-owner", "journal-emission", "journal-matrix", "original-view", "original-references",
          "decisions-emit", "decisions-finish", "journal-semantics", "journal-distance", "retained-publication",
          "flush-emission", "flush-package", "snapshot-operations", "snapshot-constructors", "snapshot-package"}
REPORTS = {"process", "clock", "shell_leaf", "decisions", "task", "emission", "matrix", "semantic", "distance"}


def checked_reference(row, root):
    path = Path(row["path"])
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_relative_to(root), "owned original absolute reference")
    actual = file_observation(path)
    need(identity_fields(actual) == identity_fields(row), "whole original referenced evidence")
    if "mode" in row: need(actual["mode"] == row["mode"], "original reference mode")
    return actual


def verify_production(output, original_outputs):
    raw = read(output / "result.json")[0]; native = json.loads(raw, object_pairs_hook=unique)
    need(native["schema"] == INNER_SCHEMA and native["status"] == INNER_STATUS
         and native["installed"] is False and native["carrier_count"] == 9 and native["file_count"] == 30
         and set(native["files"]) == set(original_outputs) and len(native["files"]) == 30, "complete actual external nine-carrier result")
    need(native["nine_fresh_native_reports"] is True and native["source_interval_unchanged"] is True
         and native["original_producers_or_readers_changed"] is False and native["native_archive_bytes_unchanged"] is True
         and native["current_registry_native_qualification"] is False
         and native["ordinary_arm_worker_executed"] is False and native["whole_worker_qualified"] is False
         and native["production_activation"] is False, "original precise native scope")
    commands = native["commands"]
    need(len(commands) == 22 and {row["name"] for row in commands} == LABELS
         and [row["timeout_seconds"] for row in commands] == [120, 120] + [1800] * 20, "all original command identities and budgets")
    evidence = {}
    for row in commands:
        need(row["returncode"] == 0 and row["timed_out"] is False
             and row["launch_error"] is None and row["cleanup_error"] is None, "successful original owned command")
        folder = output / "commands" / row["name"]
        body = read(folder / "command.json")[0]
        need(json.loads(body, object_pairs_hook=unique) == row, "complete original command record")
        evidence[str(folder / "command.json")] = ident(body)
        for stream in ("stdout", "stderr"):
            need(row[stream]["path"] == str(folder / (stream + ".raw")), "original stream locator")
            evidence[row[stream]["path"]] = checked_reference(row[stream], output)
    need(set(native["native_reports"]) == REPORTS
         and set(native["additional_native_reports"]) == {"flush", "snapshot"}, "complete nine plus two original reports")
    for row in (native["retained_publication"], *native["native_reports"].values(), *native["additional_native_reports"].values()):
        evidence[row["path"]] = checked_reference(row, output)
    products = {}
    for name, expected in native["files"].items():
        path = output / "publication" / name; actual = file_observation(path)
        need(identity_fields(actual) == expected and actual["mode"] == 0o644, "complete original external product")
        products[name] = actual
    return native, {"path": str(output / "result.json"), **ident(raw)}, products, evidence


def main():
    need(not os.path.lexists(OUT) and not os.path.lexists(LOG), "fresh owned native output and logs")
    LOG.mkdir(parents=True, mode=0o700)
    helper, helper_watch = load_helpers()
    report = {"schema": SCHEMA, "status": "FAIL_PRESERVED", "installed": False,
              "source_root": str(ROOT), "output_root": str(OUT), "new_disk_execution_environment": True,
              "original_native_inner_timeouts_changed": False, "outer_timeout_seconds": None,
              "preserved_original_command_or_subprocess_ast_call_sites": 29,
              "original_commands_or_module_ast_call_sites": 27, "original_subprocess_ast_call_sites": 2,
              "ast_call_site_count_is_runtime_execution_count": False, "original_outer_command_count": 22,
              "whole_worker_qualified": False, "current_registry_native_qualification": False,
              "production_activation": False, "committed_final_source_qualified": False,
              "original_current_reader_after_install_pending": True, "native_started": False}
    before = git_before = context = tool_before = tool_git = rust_before = fixture_before = None
    start = time.monotonic()
    env = environment()
    env.update(PATH=str(RUST) + ":/usr/local/bin:/usr/bin:/bin", PYTHONPATH=str(COMPILER),
               CARGO_HOME=str(Path(MOUNT) / "cargo-home-r2"), CARGO_NET_OFFLINE="true",
               CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
    os.environ.clear(); os.environ.update(env)
    try:
        extraction_raw = read(Path(MOUNT) / "evidence/source-extraction-r1/result.json")[0]
        extraction = json.loads(extraction_raw, object_pairs_hook=unique)
        need(extraction["status"] == "PASS_COMPLETE_CURRENT_SOURCE_AND_INDEPENDENT_GIT_ON_NATIVE_ARM", "actual complete source extraction")
        manifest_raw = read(ROOT.parent / "source-manifest.json")[0]
        manifest = json.loads(manifest_raw, object_pairs_hook=unique)
        need(ident(manifest_raw) == extraction["source_manifest"], "actual extracted source manifest")
        original_physical_raw = read(ROOT.parent / "physical-source-manifest.json")[0]
        need(ident(original_physical_raw) == extraction["physical_source_manifest"], "complete local physical source map")
        before = helper.capture(ROOT)
        need(before == json.loads(original_physical_raw, object_pairs_hook=unique)
             and {name: content(row) for name, row in before.items()} == manifest["physical_sources"], "complete native admission source continuity")
        git_before = git_metadata(ROOT, helper); context = raw_git_context(ROOT)
        need({name: ident(raw) for name, raw in context.items()} == manifest["git_context"], "source/raw index continuity")
        owner_raw = read(ROOT.parent / "origin/subreaper-result.json")[0]
        owner, origin_map = owner_document(owner_raw, read(ROOT.parent / "origin/source-after.json")[0])
        need(ident(owner_raw) == manifest["predecessor"] == extraction["predecessor"], "actual complete Subreaper predecessor")
        report.update(predecessor={"path": str(ROOT.parent / "origin/subreaper-result.json"), **ident(owner_raw)},
                      source_manifest=ident(manifest_raw), physical_source_manifest=ident(original_physical_raw),
                      head=manifest["source"]["head"], tree=manifest["source"]["tree"], source_file_count=len(before),
                      origin_source_root=owner["source"], origin_physical_identity_transferred=False,
                      source_extraction={"path": str(Path(MOUNT) / "evidence/source-extraction-r1/result.json"), **ident(extraction_raw)})
        need(ident(read(ROOT / PUBLISHER_PATH)[0]) == PUBLISHER_PIN, "complete unchanged ARM publisher")
        need(git(COMPILER, "rev-parse", "HEAD").decode().strip() == "62649f3b05e84ef1309837de52958ca6df8fb923"
             and git(COMPILER, "rev-parse", "HEAD^{tree}").decode().strip() == "189b18b3532ac745743e4deed2d560ec10250f27"
             and not git(COMPILER, "status", "--porcelain", "--untracked-files=no"), "actual original native ARM compiler checkout")
        tool_before = helper.capture(COMPILER); tool_git = git_metadata(COMPILER, helper)
        rust_before = {name: file_observation(RUST / name) for name in ("rustc", "cargo")}
        rustc = subprocess.run([str(RUST / "rustc"), "-vV"], env=env, capture_output=True, check=True, timeout=30).stdout.decode()
        need("release: 1.95.0\n" in rustc and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860\n" in rustc
             and "host: aarch64-unknown-linux-gnu\n" in rustc and "LLVM version: 22.1.2\n" in rustc, "actual pinned ARM Rust")
        fixtures = {PLATFORM: {"bytes": 23496, "sha256": "297812e7c7e3f46f8757164a66d67bd3934753cfbb1c0e0ef6d6510e7d021c77"},
                    JOURNAL: {"bytes": 20480, "sha256": "a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28"}}
        fixture_before = {str(path): file_observation(path) for path in fixtures}
        need(all(identity_fields(fixture_before[str(path)]) == pin and fixture_before[str(path)]["mode"] == 0o600
                 for path, pin in fixtures.items()), "exact original two fixtures")
        profile = manifest["resource_profile"]
        remaining = profile["original_complete_output_budget"] + profile["new_retained_view_growth"] + profile["additional_metadata_reserve"]
        resources = disk_profile(Path(MOUNT), required=remaining)
        sys.path[:0] = [str(ROOT), str(COMPILER)]
        from hia.platform.worker_proc_arm_public577_source_v1 import publish as original
        need(Path(original.__file__).resolve(strict=True) == ROOT / PUBLISHER_PATH, "actual source publisher import")
        need(original.materialized_sources(ROOT) == manifest["physical_sources"], "original complete materialized source gate")
        argv = [sys.executable, "-B", "-m", "hia.platform.worker_proc_arm_public577_source_v1.publish",
                "--output", str(OUT), "--compiler", str(COMPILER), "--rust-bin", str(RUST),
                "--platform-object", str(PLATFORM), "--journal-image", str(JOURNAL), "--workers", "2"]
        put(LOG / "source-before.json", encoded(before)); put(LOG / "git-before.json", encoded(git_before))
        put(LOG / "compiler-source-before.json", encoded(tool_before)); put(LOG / "compiler-git-before.json", encoded(tool_git))
        put(LOG / "rust-and-fixtures-before.json", encoded({"rust": rust_before, "fixtures": fixture_before}))
        request = {"argv": argv, "cwd": str(ROOT), "outer_timeout_seconds": None, "install_requested": False,
                   "environment": {k: env[k] for k in ("PATH", "PYTHONPATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS",
                                                          "PYTHONDONTWRITEBYTECODE", "GIT_NO_LAZY_FETCH", "GIT_OPTIONAL_LOCKS")},
                   "source_manifest": ident(manifest_raw), "predecessor": ident(owner_raw), "resources": resources}
        put(LOG / "command.json", encoded(request)); report["native_started"] = True
        with (LOG / "stdout.raw").open("xb") as stdout, (LOG / "stderr.raw").open("xb") as stderr:
            process = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stdout, stderr=stderr)
            put(LOG / "pid.json", encoded({"pid": process.pid})); code = process.wait()
        report.update(returncode=code, stdout=identity_fields(file_observation(LOG / "stdout.raw")),
                      stderr=identity_fields(file_observation(LOG / "stderr.raw")))
        need(code == 0, "original current ARM native publisher failed")
        native, inner, products, streams = verify_production(OUT, original.OUTPUTS)
        report.update(actual_native_result=inner, native_status=native["status"], files=products,
                      complete_original_command_evidence=streams, carrier_count=9, file_count=30,
                      native_report_count=9, additional_native_report_count=2, resources_before=resources, rustc=rustc)
        final_resources = disk_profile(Path(MOUNT), required=0)
        events = lambda cg: dict(line.split() for line in cg["memory.events"].splitlines())
        initial_events = events(resources["cgroup"]); final_events = events(final_resources["cgroup"])
        need(all(initial_events[k] == final_events[k] for k in ("oom", "oom_kill", "oom_group_kill")), "no native scope OOM")
        need(all(file_observation(Path(path)) == row for path, row in fixture_before.items()), "fixture interval")
        report.update(status=SUCCESS, resources_after=final_resources)
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        try:
            if before is not None:
                after = helper.capture(ROOT); put(LOG / "source-after.json", encoded(after))
                need(after == before, "complete current source physical interval")
                report["complete_source_interval_unchanged"] = True
            if git_before is not None:
                after_git = git_metadata(ROOT, helper); put(LOG / "git-after.json", encoded(after_git))
                need(after_git == git_before and raw_git_context(ROOT) == context, "complete Git metadata/raw index interval")
                report["complete_git_interval_unchanged"] = True
            if tool_before is not None:
                after_tools = helper.capture(COMPILER); put(LOG / "compiler-source-after.json", encoded(after_tools))
                after_tool_git = git_metadata(COMPILER, helper)
                put(LOG / "compiler-git-after.json", encoded(after_tool_git))
                need(after_tools == tool_before and after_tool_git == tool_git, "complete compiler source/Git interval")
                report["complete_compiler_interval_unchanged"] = True
            if rust_before is not None:
                rust_after = {name: file_observation(RUST / name) for name in rust_before}
                need(rust_after == rust_before, "actual Rust tools interval")
                if fixture_before is not None:
                    fixture_after = {path: file_observation(Path(path)) for path in fixture_before}
                    put(LOG / "rust-and-fixtures-after.json", encoded({"rust": rust_after, "fixtures": fixture_after}))
                    need(fixture_after == fixture_before, "complete original fixture interval")
            need(all(file_observation(HERE / name) == row for name, row in helper_watch.items()), "original helper interval")
        except BaseException:
            report.update(status="FAIL_PRESERVED", interval_error=traceback.format_exc())
        report["wall_seconds"] = time.monotonic() - start
        put(LOG / "result.json", encoded(report)); print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report["status"] == SUCCESS else 1


if __name__ == "__main__":
    raise SystemExit(main())
