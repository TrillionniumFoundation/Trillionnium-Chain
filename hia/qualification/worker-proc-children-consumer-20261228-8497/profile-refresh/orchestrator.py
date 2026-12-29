"""Execute retained producers and install only byte-identical native profile carriers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    args = parser.parse_args()
    root, out, compiler = args.source_root.absolute(), args.output.absolute(), args.compiler.absolute()
    assert root.resolve(strict=True) == root and compiler.resolve(strict=True) == compiler
    assert out.resolve() == out and not out.exists() and not out.is_relative_to(root)
    out.mkdir(parents=True)
    own_raw = Path(__file__).read_bytes()
    (out / "orchestrator.py").write_bytes(own_raw)
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=root, check=True)
    sys.path.insert(0, str(root))
    from hia.platform.worker_proc_children_consumer_v1 import publish as children
    from hia.platform.worker_proc_identity_consumer_v1 import publish as proc
    from hia.platform.worker_collector_source_v1 import publish as installer

    assert children.ROOT == proc.ROOT == installer.ROOT == root
    before = children.verify_existing()
    profiles = (
        ("collector", "worker_collector_v1", "worker_collector", 15),
        ("group-signal", "worker_group_signal_v1", "worker_group_signal", 16),
        ("pidfd", "worker_pidfd_v1", "worker_pidfd", 16),
        ("waitid", "worker_waitid_v1", "worker_waitid", 16),
        ("pipe", "worker_pipe_borrowed_v1", "worker_pipe_drain", 13),
    )
    compiler_raw = compiler.read_bytes()
    assert identity(compiler_raw) == children.COMPILER
    toolchain = children.toolchain_identity()
    captured, baseline, modules, previous = {}, {}, {}, {}
    native = "trillionnium/crates/trnm-worker-agent/native/"
    head = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"], cwd=root).decode().strip()
    for label, module_name, stem, count in profiles:
        module = importlib.import_module("hia.platform." + module_name + ".static_build")
        modules[label] = module
        assert len(module.REQUIRED) == count
        for name in module.REQUIRED:
            value = installer.read(root / name)
            assert name not in captured or captured[name] == value
            captured[name] = value
        names = tuple(native + stem + suffix for suffix in ("_manifest.json", "_binding.rs", "_archive.hex"))
        for name in names:
            assert name not in baseline
            baseline[name] = installer.read(root / name)
            destination = out / "baseline" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(baseline[name][0])
        old = json.loads(baseline[names[0]][0])
        assert set(old["source_map"]) == set(module.REQUIRED)
        archive = baseline[names[2]][0]
        git_archive = subprocess.check_output(["git", "--no-replace-objects", "show", head + ":" + names[2]], cwd=root)
        assert archive == git_archive
        previous[label] = {"files": {n: identity(baseline[n][0]) for n in names},
                           "source_names": sorted(old["source_map"]), "archive": old["archive"]}
    report = {"schema": "trnm.worker-proc-children-six-profile-refresh.v1", "status": "FAIL",
              "source_head": head, "orchestrator": identity(own_raw), "toolchain": toolchain,
              "compiler": identity(compiler_raw), "children_before": before,
              "retained_sources_before": {name: value[1] for name, value in sorted(captured.items())},
              "previous": previous, "commands": {}, "original_producer_sources_changed": False,
              "physical_worker_execution_claimed": False, "installed": False}
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")

    def command(label, argv):
        started = time.monotonic()
        result = subprocess.run([str(v) for v in argv], cwd=root, env=env, capture_output=True, timeout=600)
        row = {"argv": list(map(str, argv)), "cwd": str(root), "returncode": result.returncode,
               "elapsed_seconds": time.monotonic() - started}
        for channel in ("stdout", "stderr"):
            raw = getattr(result, channel); path = out / (label + "." + channel + ".raw")
            path.write_bytes(raw); row[channel] = {"path": path.name, **identity(raw)}
        report["commands"][label] = row
        (out / (label + ".command.json")).write_bytes(encoded(row))
        assert result.returncode == 0, label + " refused; retained streams"

    def emit(profile):
        label, module_name, _, _ = profile
        command(label, [sys.executable, "-B", "-m", "hia.platform." + module_name + ".static_build",
                        "--source-root", root, "--output", out / label, "--compiler", compiler])

    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(emit, profiles))
        files, generated = {}, {}
        for label, _, stem, _ in profiles:
            module = modules[label]
            raw_receipt = (out / label / "result.json").read_bytes()
            receipt = json.loads(raw_receipt)
            assert receipt["status"] == "PASS" and receipt["whole_worker_qualified"] is False
            assert receipt["source_map"] == {name: captured[name][1] for name in module.REQUIRED}
            claims = receipt["emission"]["claims"]
            assert claims["self_hosted"] and not claims["fallback_used"] and not claims["python_emitter_used"]
            expected = {native + stem + suffix for suffix in ("_manifest.json", "_binding.rs", "_archive.hex")}
            assert set(receipt["metadata"]) == expected
            for name, value in receipt["metadata"].items():
                path = out / label / Path(name).name
                assert Path(value["path"]) == path
                raw, pin = installer.read(path)
                assert pin == {key: value[key] for key in ("bytes", "sha256", "mode")}
                assert name not in files; files[name] = raw
            archive_name = native + stem + "_archive.hex"
            assert files[archive_name] == baseline[archive_name][0]
            published = json.loads(files[native + stem + "_manifest.json"])
            assert published["source_map"] == receipt["source_map"]
            assert set(published["source_map"]) == set(previous[label]["source_names"])
            generated[label] = {"receipt": identity(raw_receipt), "archive": receipt["archive"],
                                "source_map": receipt["source_map"],
                                "metadata": {n: identity(files[n]) for n in sorted(expected)},
                                "archive_bytes_equal_git_parent": True}
        assert set(files) == set(baseline)
        installer.unchanged(captured)
        installer.install_files(files, baseline, captured)
        assert all(installer.read(root / n)[0] == raw for n, raw in files.items())
        report["generated"] = generated
        report["installed_file_count"] = len(files)
        command("proc-identity", [sys.executable, "-B", "-m", "hia.platform.worker_proc_identity_consumer_v1.publish",
                                  "--output", out / "proc-identity", "--compiler", compiler, "--install"])
        report["proc_identity"] = proc.verify_existing()
        report["children_after"] = children.verify_existing()
        report["retained_sources_after"] = {name: installer.read(root / name)[1] for name in sorted(captured)}
        assert report["children_after"] == before
        assert report["retained_sources_after"] == report["retained_sources_before"]
        assert compiler.read_bytes() == compiler_raw and children.toolchain_identity() == toolchain
        assert Path(__file__).read_bytes() == own_raw
        report.update(status="PASS_SIX_RETAINED_PROFILE_PUBLICATIONS", installed=True,
                      native_archive_bytes_unchanged=True, source_rosters_preserved=True,
                      installed_file_count=len(files) + 2)
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        (out / "report.json").write_bytes(encoded(report))
    print(json.dumps({"status": report["status"], "profiles": len(profiles) + 1,
                      "generated_files": len(files) + 2, "source_count": len(captured)}, sort_keys=True))


if __name__ == "__main__":
    main()
