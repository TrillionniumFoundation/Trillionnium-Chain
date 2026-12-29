"""Re-emit the five existing native profiles against the ordinary child-list source domain."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
import tempfile
import time

from . import publish as p

ROOT = p.ROOT
SELF = p.PREFIX + "coexist.py"
TEST = "hia/tests/test_worker_proc_children_coexist.py"
# These are retained producers, not rewritten historical readers.
GROUPS = (
    ("collector", "worker_collector_v1", "worker_collector", "trnm.worker-collector.static-build.v1",
     "8176f1f64d16cf04002325be37406abaee574abac889375d774e01b45dfbf113", 15,
     11216, "0afc6898a76e387f9f61daa1612ea02e17b06a14cd1f2940c08f7776c57902b6",
     ("worker-collector-step.o",), ("trnm_worker_collector_step_hia_v1",),
     "// Generated from the source-bound live Worker collector build."),
    ("pipe-drain", "worker_pipe_borrowed_v1", "worker_pipe_drain", "trnm.worker-pipe-borrowed.static-build.v1",
     "b32e42695d072a8e1de701bfd51379b6763dba9a2d02c6c7098854060737387a", 13,
     19392, "679521c6b48c28f5d5273f1344c8fb23409c90ac09432117964697005a9376b1",
     ("worker-pipe-step.o", "worker-pipe-transport.o"),
     ("trnm_worker_pipe_step_hia_v1", "trnm_worker_pipe_read_once_v1", "trnm_worker_pipe_fcntl_once_v1"),
     "// Generated from the source-bound borrowed Worker pipe build."),
    ("pidfd", "worker_pidfd_v1", "worker_pidfd", "trnm.worker-pidfd.static-build.v1",
     "6dfd983254ead3d265f1878816bfde1dcaab4e027977899b5ad3b11de8b05a59", 16,
     9090, "6a97c92ae154050f5fb71cf4519f7150830da09d2a93f4f805459b8d814558b3",
     ("worker-pidfd-step.o", "worker-pidfd-transport.o"),
     ("trnm_worker_pidfd_step_hia_v1", "trnm_worker_pidfd_open_once_v1"),
     "// Generated from the source-bound owned Worker pidfd build."),
    ("waitid", "worker_waitid_v1", "worker_waitid", "trnm.worker-waitid.static-build.v1",
     "437911a7d7d35164c45a121b2a76e8d9e8c45166bfba99b34b81ac77407e314e", 16,
     11368, "f5624e6f863a1a2c0abae340ff845ff7e36732b8ff58e8c7510d1a484e431bc9",
     ("worker-waitid-step.o", "worker-waitid-transport.o"),
     ("trnm_worker_waitid_step_hia_v1", "trnm_worker_waitid_once_v1"),
     "// Generated from the source-bound borrowed Worker waitid build."),
    ("group-signal", "worker_group_signal_v1", "worker_group_signal", "trnm.worker-group-signal.static-build.v1",
     "29d82e3675b10696cd8b694d8c56bcac2d4ffcc046f208b9d22da47823cc1e2c", 16,
     9614, "212824d7ccb44fff824d5a6c62d29e1a7bbf9fe1437baa658729157cc44e2337",
     ("worker-group-signal-step.o", "worker-group-signal-transport.o"),
     ("trnm_worker_group_signal_step_hia_v1", "trnm_worker_group_kill_once_v1"),
     "// Generated from the source-bound owned Worker group signal build."),
)
need = p.require


def producer(group, root=ROOT):
    name = "hia/platform/" + group[1] + "/static_build.py"
    raw = p.read_file(Path(root) / name)
    need(p.identity(raw)["sha256"] == group[4], "retained coexist producer changed: " + name)
    spec = importlib.util.spec_from_file_location("_children_coexist_" + group[1], Path(root) / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    need(tuple(module.REQUIRED) == tuple(sorted(set(module.REQUIRED))) and len(module.REQUIRED) == group[5],
         "retained coexist source roster changed")
    need(module.COMPILER_SHA256 == p.COMPILER["sha256"] and tuple(module.PUBLIC_SYMBOLS) == group[9],
         "retained coexist compiler or ABI changed")
    return module


def output_names(group):
    return tuple(p.NATIVE + group[2] + suffix for suffix in
                 ("_manifest.json", "_archive.hex", "_binding.rs"))


OUTPUTS = tuple(name for group in GROUPS for name in output_names(group))


def source_names(root=ROOT):
    names = set(p.source_names(root))
    need({SELF, TEST} <= names, "coexist producer and controls missing from child-list loader")
    for group in GROUPS:
        names.update(producer(group, root).REQUIRED)
    need(not names.intersection(OUTPUTS), "native output cannot enter its own production input")
    return tuple(sorted(names))


def capture(root, names):
    result = {}
    for name in names:
        path = Path(root) / p.relative(name)
        raw = p.read_file(path)
        mode = stat.S_IMODE(path.lstat().st_mode)
        need(mode in (0o644, 0o755), "coexist source is not in a Git regular-file mode")
        result[name] = {**p.identity(raw), "mode": mode}
    return result


def archive_members(raw):
    need(raw.startswith(b"!<arch>\n"), "coexist archive magic")
    offset, long_names, members = 8, None, {}
    while offset < len(raw):
        header = raw[offset:offset + 60]
        need(len(header) == 60 and header[58:] == b"\x60\n", "coexist archive header")
        token = header[:16].rstrip(b" ")
        extent = header[48:58].strip()
        need(extent and extent.isdigit(), "coexist archive member extent")
        size = int(extent); start = offset + 60; end = start + size
        need(end <= len(raw), "coexist archive truncated member")
        body = raw[start:end]
        offset = end + (size & 1)
        need(offset <= len(raw) and (not size & 1 or raw[end:offset] == b"\n"), "coexist archive alignment")
        if token == b"/":
            continue
        if token == b"//":
            need(long_names is None, "coexist duplicate long-name table")
            long_names = body
            continue
        if token.startswith(b"/"):
            need(long_names is not None and token[1:].isdigit(), "coexist long-name reference")
            at = int(token[1:]); stop = long_names.find(b"/\n", at)
            need(at < len(long_names) and stop >= at, "coexist long-name bounds")
            name = long_names[at:stop].decode("ascii")
        else:
            need(token.endswith(b"/"), "coexist member name terminator")
            name = token[:-1].decode("ascii")
        need(name and "/" not in name and name not in members, "coexist duplicate or nonlocal member")
        members[name] = body
    need(offset == len(raw), "coexist archive trailing data")
    return members


def factory_pin(value, raw):
    # Native tools honor the factory umask. This is their observed private/public
    # artifact mode, not a requirement imposed on checked-out source or outputs.
    need(type(value) is dict and set(value) == {"bytes", "sha256", "mode"}
         and {key: value[key] for key in ("bytes", "sha256")} == p.identity(raw)
         and type(value["mode"]) is int and value["mode"] in (0o600, 0o644),
         "coexist factory artifact identity or mode differs")
    return value


def binding_bytes(group, manifest_raw, encoded, sources, archive):
    lines = [
        group[10],
        "pub const ARCHIVE_BYTES: u64 = " + str(len(archive)) + ";",
        "pub const ARCHIVE_SHA256: &str = " + json.dumps(p.identity(archive)["sha256"]) + ";",
        "pub const MANIFEST_BYTES: u64 = " + str(len(manifest_raw)) + ";",
        "pub const MANIFEST_SHA256: &str =",
        "    " + json.dumps(p.identity(manifest_raw)["sha256"]) + ";",
        "pub const HEX_BYTES: u64 = " + str(len(encoded)) + ";",
        "pub const HEX_SHA256: &str = " + json.dumps(p.identity(encoded)["sha256"]) + ";",
        "pub const SOURCES: &[(&str, u64, u32, &str)] = &[",
    ]
    for name, pin in sorted(sources.items()):
        lines += ["    (", "        " + json.dumps(name) + ",", "        " + str(pin["bytes"]) + ",",
                  "        " + str(pin["mode"]) + ",", "        " + json.dumps(pin["sha256"]) + ",", "    ),"]
    return ("\n".join([*lines, "];", ""])).encode()


def verify_carrier(group, root=ROOT, directory=None):
    module = producer(group, root)
    sources = capture(root, module.REQUIRED)
    paths = output_names(group)
    def read_output(name):
        path = Path(directory) / Path(name).name if directory is not None else Path(root) / name
        raw = p.read_file(path)
        need(stat.S_IMODE(path.lstat().st_mode) == 0o644, "coexist output mode differs")
        return raw
    manifest_raw, encoded, binding = (read_output(name) for name in paths)
    need(len(encoded) == group[6] * 2 + 1 and encoded[-1:] == b"\n"
         and all(char in b"0123456789abcdef" for char in encoded[:-1]), "coexist archive canonical hex")
    archive = bytes.fromhex(encoded[:-1].decode("ascii"))
    need(p.identity(archive) == {"bytes": group[6], "sha256": group[7]},
         "coexist qualified machine archive changed")
    receipt = json.loads(manifest_raw)
    need(p.encoded(receipt) == manifest_raw, "coexist manifest canonical JSON")
    need(set(receipt) == {"schema", "status", "source_map", "compiler", "objects", "archive", "members",
                         "public_symbols", "whole_worker_qualified", "actual_parent", "emission", "commands"},
         "coexist manifest field roster")
    need(receipt["schema"] == group[3] and receipt["status"] == "PASS_STATIC_BUILD"
         and receipt["source_map"] == sources and receipt["whole_worker_qualified"] is False
         and receipt["actual_parent"] is None, "coexist actual source or publication scope differs")
    need(receipt["compiler"] == {**p.COMPILER, "mode": 0o755},
         "coexist sealed compiler differs")
    factory_pin(receipt["archive"], archive)
    need(receipt["members"] == list(group[8]) and receipt["public_symbols"] == list(group[9]),
         "coexist archive members or public ABI differs")
    members = archive_members(archive)
    need(tuple(members) == group[8] and set(receipt["objects"]) == set(members),
         "coexist full member roster differs")
    for name, raw in members.items():
        factory_pin(receipt["objects"][name], raw)
    claims = receipt["emission"]["claims"]
    need(claims["self_hosted"] is True and all(claims[key] is False for key in
         ("python_emitter_used", "fallback_used", "external_linker_used")), "coexist non-selfhost emission")
    commands = receipt["commands"]
    need(type(commands) is list and len(commands) >= 5 and all(
         type(row) is dict and type(row.get("returncode")) is int and row["returncode"] == 0 and type(row.get("argv")) is list
         and row["argv"] and all(type(item) is str for item in row["argv"])
         for row in commands), "coexist original command receipt differs")
    # Factory locators remain receipt data. Readback never opens those old absolute paths.
    need(binding == binding_bytes(group, manifest_raw, encoded, sources, archive),
         "coexist generated loader binding differs")
    need(capture(root, module.REQUIRED) == sources, "coexist source interval changed during readback")
    return {"sources": sources, "archive": p.identity(archive),
            "factory_artifacts": {"archive": receipt["archive"], "objects": receipt["objects"]},
            "members": {name: p.identity(raw) for name, raw in members.items()},
            "public_symbols": list(group[9]),
            "outputs": {name: {**p.identity(raw), "mode": 0o644} for name, raw in
                        zip(paths, (manifest_raw, encoded, binding))}}


def verify_carriers(root=ROOT, directories=None):
    names = source_names(root); before = capture(root, names)
    groups = {group[0]: verify_carrier(group, root, None if directories is None else directories[group[0]])
              for group in GROUPS}
    need(capture(root, names) == before, "coexist complete source interval changed")
    return {"sources": before, "groups": groups,
            "outputs": {name: pin for group in groups.values() for name, pin in group["outputs"].items()}}


def verify_existing(root=ROOT):
    child_before = p.verify_existing(root)
    result = verify_carriers(root)
    need(p.verify_existing(root) == child_before, "coexist child-list publication interval changed")
    result["child_list"] = child_before
    return result


def install_files(root, files, baseline, source_check, *, final_check=None):
    need(set(files) == set(baseline) == set(OUTPUTS), "coexist exact fifteen-output installation roster")
    root = Path(root); staged, installed, ownership = {}, [], {}
    def state(path):
        value = path.lstat()
        return tuple(getattr(value, key) for key in
                     ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid", "st_size"))
    def prior():
        return {name: (p.read_file(root / name), stat.S_IMODE((root / name).lstat().st_mode)) for name in files}
    def owned(name):
        path = root / name
        need(state(path) == ownership[name] and p.read_file(path) == files[name]
             and state(path) == ownership[name], "refusing coexist rollback over concurrent owner: " + name)
    def note(error, name, failure):
        error.add_note("coexist rollback/cleanup retained " + name + ": "
                       + type(failure).__name__ + ": " + str(failure))
    def cleanup(error=None):
        for name, path in staged.items():
            try:
                if os.path.lexists(path):
                    need(state(path) == ownership[name], "refusing cleanup over concurrent staging owner")
                    path.unlink()
            except BaseException as failure:
                if error is None:
                    raise
                note(error, str(path), failure)
    try:
        need(prior() == baseline, "coexist publication changed before installation")
        source_check()
        for name, raw in files.items():
            path = root / name
            need(path.parent.resolve(strict=True) == path.parent, "coexist output parent is linked")
            fd, temp = tempfile.mkstemp(prefix=".children-coexist-", dir=path.parent)
            staged[name] = Path(temp)
            ownership[name] = state(staged[name])
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                ownership[name] = state(staged[name])
        need(prior() == baseline, "coexist publication changed during staging")
        source_check()
        for name in files:
            need((p.read_file(root / name), stat.S_IMODE((root / name).lstat().st_mode)) == baseline[name],
                 "coexist publication changed during installation")
            os.replace(staged[name], root / name); installed.append(name)
        need(prior() == {name: (raw, 0o644) for name, raw in files.items()}, "coexist installation readback")
        source_check()
        result = final_check() if final_check is not None else None
        need(prior() == {name: (raw, 0o644) for name, raw in files.items()}, "coexist final installation readback")
        source_check()
        cleanup()
        return result
    except BaseException as error:
        for name in reversed(installed):
            path = root / name; rollback = None; rollback_state = None
            try:
                owned(name)
                fd, temp = tempfile.mkstemp(prefix=".children-coexist-rollback-", dir=path.parent)
                rollback = Path(temp); rollback_state = state(rollback)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(baseline[name][0]); stream.flush()
                    os.fchmod(stream.fileno(), baseline[name][1]); os.fsync(stream.fileno())
                    rollback_state = state(rollback)
                owned(name)
                os.replace(rollback, path); rollback = None
                need((p.read_file(path), stat.S_IMODE(path.lstat().st_mode)) == baseline[name],
                     "coexist rollback readback differs")
            except BaseException as failure:
                note(error, name, failure)
            finally:
                if rollback is not None:
                    try:
                        need(state(rollback) == rollback_state, "refusing cleanup over concurrent rollback owner")
                        rollback.unlink()
                    except BaseException as failure:
                        note(error, str(rollback), failure)
        cleanup(error)
        raise

def build(output, compiler=None, *, install=False):
    out = Path(output).absolute()
    need(out.resolve() == out and not out.exists() and not out.is_symlink() and not out.is_relative_to(ROOT),
         "fresh canonical external coexist output required")
    out.mkdir(parents=True)
    report = {"schema": "trnm.worker-proc-children-consumer.coexist-publication.v1", "status": "FAIL",
              "installed": False, "whole_worker_qualified": False, "production_activation": False,
              "historical_source_projection_used": False, "retained_guard_modified": False}
    try:
        need(platform.system() == "Linux" and platform.machine() == "x86_64", "native Linux x86_64 required")
        preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                                   capture_output=True, timeout=120)
        for stream in ("stdout", "stderr"):
            (out / ("preflight." + stream + ".raw")).write_bytes(getattr(preflight, stream))
        need(preflight.returncode == 0, "coexist preflight refused")
        names = source_names(); before = capture(ROOT, names)
        report["sources_before"] = before
        compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).absolute()
        compiler_raw = p.read_file(compiler)
        need(p.identity(compiler_raw) == p.COMPILER and stat.S_IMODE(compiler.stat().st_mode) == 0o755,
             "coexist compiler identity differs")
        toolchain = p.toolchain_identity()
        baseline = {name: (p.read_file(ROOT / name), stat.S_IMODE((ROOT / name).lstat().st_mode))
                    for name in OUTPUTS}
        report["previous_outputs"] = {name: {**p.identity(raw), "mode": mode} for name, (raw, mode) in baseline.items()}
        def invoke(group):
            producer(group)
            directory = out / group[0]
            argv = [sys.executable, "-B", str(ROOT / ("hia/platform/" + group[1] + "/static_build.py")),
                    "--source-root", str(ROOT), "--output", str(directory), "--compiler", str(compiler)]
            started = time.monotonic()
            result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=600)
            streams = {}
            for stream in ("stdout", "stderr"):
                raw = getattr(result, stream)
                path = out / (group[0] + "." + stream + ".raw"); path.write_bytes(raw)
                streams[stream] = {"path": str(path), **p.identity(raw)}
            return {"name": group[0], "argv": argv, "returncode": result.returncode,
                    "seconds": time.monotonic() - started, **streams}
        with ThreadPoolExecutor(max_workers=5) as pool:
            commands = list(pool.map(invoke, GROUPS))
        report["commands"] = commands
        need(all(row["returncode"] == 0 for row in commands), "an original coexist producer refused")
        directories = {group[0]: out / group[0] for group in GROUPS}
        verified = verify_carriers(ROOT, directories)
        for group in GROUPS:
            raw = p.read_file(directories[group[0]] / "result.json"); result = json.loads(raw)
            need(result["status"] == "PASS" and result["source_map"] == verified["groups"][group[0]]["sources"]
                 and set(result["metadata"]) == set(output_names(group)), "original coexist result differs")
            for name, pin in verified["groups"][group[0]]["outputs"].items():
                need(result["metadata"][name] == {"path": str(directories[group[0]] / Path(name).name), **pin},
                     "original coexist metadata identity differs")
            archive_names = {"collector": "libtrnm_worker_collector.a", "pipe-drain": "libtrnm_worker_pipe_borrowed.a",
                             "pidfd": "libtrnm_worker_pidfd.a", "waitid": "libtrnm_worker_waitid.a",
                             "group-signal": "libtrnm_worker_group_signal.a"}
            artifacts = verified["groups"][group[0]]["factory_artifacts"]
            archive_path = directories[group[0]] / archive_names[group[0]]
            actual_archive = {**p.identity(p.read_file(archive_path)),
                              "mode": stat.S_IMODE(archive_path.lstat().st_mode)}
            need(artifacts["archive"] == actual_archive
                 and result["archive"] == {"path": str(archive_path), **actual_archive},
                 "actual factory archive differs from original receipt")
            need(set(result["objects"]) == set(group[8]), "actual factory object roster differs")
            for name, expected in artifacts["objects"].items():
                path = directories[group[0]] / name
                actual = {**p.identity(p.read_file(path)), "mode": stat.S_IMODE(path.lstat().st_mode)}
                need(actual == expected and result["objects"][name] == {"path": str(path), **actual},
                     "actual factory object differs from original receipt")
            verified["groups"][group[0]]["original_result"] = p.identity(raw)
        def unchanged():
            need(capture(ROOT, names) == before and p.read_file(compiler) == compiler_raw
                 and p.toolchain_identity() == toolchain, "coexist source/compiler interval changed")
        unchanged()
        files = {name: p.read_file(directories[group[0]] / Path(name).name)
                 for group in GROUPS for name in output_names(group)}
        if install:
            def installed_check():
                installed = verify_carriers(ROOT)
                need(installed["outputs"] == verified["outputs"] and installed["sources"] == before,
                     "coexist installed carrier readback differs")
                return installed
            installed = install_files(ROOT, files, baseline, unchanged, final_check=installed_check)
            report["installed"] = True
            after = installed["sources"]
        else:
            unchanged()
            after = capture(ROOT, names)
        report.update(status="EMITTED_FIVE_ACTUAL_NATIVE_CARRIERS", sources_after=after,
                      outputs=verified["outputs"], groups=verified["groups"], compiler=p.COMPILER,
                      toolchain=toolchain, actual_native_producers=5, actual_products=15)
        return report
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
                           "notes": list(getattr(error, "__notes__", ()))}
        raise
    finally:
        (out / "result.json").write_bytes(p.encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    report = build(args.output, args.compiler, install=args.install)
    print(json.dumps({"status": report["status"], "installed": report["installed"], "actual_products": 15}))


if __name__ == "__main__":
    main()
