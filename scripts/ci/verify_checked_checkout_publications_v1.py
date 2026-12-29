#!/usr/bin/env python3
"""Read-only original publication checks after explicit checkout materialization."""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import traceback

RELATIVE = "scripts/ci/verify_checked_checkout_publications_v1.py"
MODULES = {
    "worker18": "hia.platform.executor_schedule_source_v1.publish",
    "arm9": "hia.platform.executor_schedule_arm_source_v1.publish",
    "node6": "hia.platform.node_integrated_source_v4.publish",
    "executor": "hia.platform.executor_schedule_native_v1.publish",
    "m05": "hia.platform.mempool_durable_node_v1.publish",
    "proc": "hia.platform.worker_proc_identity_consumer_v1.publish",
}
CONSUMERS = (
    ("qos", "mempool_qos_consumer_v1", "trnm-mempool", "mempool_qos"),
    ("nonblocking", "socket_nonblocking_v1", "trnm-transport", "socket_nonblocking"),
    ("nodelay", "socket_nodelay_v1", "trnm-transport", "socket_nodelay"),
    ("peer-addr", "socket_peer_addr_v1", "trnm-transport", "socket_peer_addr"),
    ("timeout", "socket_timeout_v1", "trnm-transport", "socket_timeout"),
    ("transport-frame", "tcp_frame_io_v1", "trnm-transport", "tcp_frame"),
)
HEADERS = ("trnm-mempool-qos-selfhost-v1", "trnm-socket-nonblocking-selfhost-v1",
           "trnm-socket-nodelay-selfhost-v1", "trnm-socket-peer-addr-selfhost-v1",
           "trnm-socket-timeout-selfhost-v1", "trnm-tcp-frame-selfhost-v1")
GROUPS = tuple(MODULES) + ("transport",)
PHYSICAL = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid",
            "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")


def require(value, message):
    if not value:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    require(Path(path).read_bytes() == raw, "evidence readback differs")
    return {"path": str(path), **identity(raw)}


def relative(name):
    require(type(name) is str and name and "\x00" not in name, "invalid source name")
    parts = PurePosixPath(name).parts
    require(not name.startswith("/") and all(p not in ("", ".", "..") for p in parts)
            and str(PurePosixPath(name)) == name, "noncanonical relative source")
    return name


def canonical_root(value):
    path = Path(value)
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "root must be a canonical absolute directory")
    require(stat.S_ISDIR(path.lstat().st_mode), "root is not a directory")
    for parent in (path, *path.parents):
        require(not parent.is_symlink(), "symlink root ancestor")
    return path


def physical(st):
    return {key[3:]: getattr(st, key) for key in PHYSICAL}


def regular(path):
    require(path.resolve(strict=True) == path, "noncanonical source: " + str(path))
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "source must be a single regular file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        held = os.fstat(fd)
        require(physical(held) == physical(before), "source changed while opening")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read()
        require(physical(os.fstat(fd)) == physical(held)
                == physical(path.lstat()), "source changed while reading")
    finally:
        os.close(fd)
    return raw, physical(held)


def clean_env():
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "HIA_", "CARGO_", "RUSTUP_", "PYTHON"))}
    env.update(PYTHONDONTWRITEBYTECODE="1", LC_ALL="C", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
    return env


def git(root, args):
    proc = subprocess.run(["git", *args], cwd=root, env=clean_env(),
                          capture_output=True, timeout=120)
    require(proc.returncode == 0, "Git failed: " + repr(args) + ": "
            + proc.stderr.decode(errors="replace"))
    return proc.stdout


def observation(root, head, output, label):
    require(git(root, ["rev-parse", "--verify", "HEAD"]).decode().strip() == head,
            "actual HEAD differs from expected commit")
    tree_id = git(root, ["rev-parse", "--verify", "HEAD^{tree}"]).decode().strip()
    status_raw = git(root, ["status", "--porcelain=v1", "--untracked-files=all"])
    status_pin = put(output / (label + ".git-status.raw"), status_raw)
    require(status_raw == b"", "checkout must be clean, including untracked files")
    tree_raw = git(root, ["ls-tree", "-rz", "--full-tree", "HEAD"])
    tree_pin = put(output / (label + ".git-tree.raw"), tree_raw)
    rows = {}
    for record in tree_raw.split(b"\x00"):
        if not record:
            continue
        header, path_raw = record.split(b"\t", 1)
        git_mode, kind, blob = header.decode("ascii").split(" ")
        name = relative(path_raw.decode("utf-8"))
        require(name not in rows and kind == "blob" and git_mode in ("100644", "100755"),
                "unsupported or duplicate Git tree entry")
        path = root / name
        row = {"git_mode": git_mode, "git_blob": blob, "materialized": False}
        if os.path.lexists(path):
            raw, observed = regular(path)
            require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == blob,
                    "working bytes differ from genuine HEAD blob: " + name)
            mode = stat.S_IMODE(observed["mode"])
            require(mode & 0o7000 == 0 and bool(mode & 0o111) == (git_mode == "100755"),
                    "Git executable class or special mode differs: " + name)
            row.update(materialized=True, **identity(raw), physical=observed)
        rows[name] = row
    require(git(root, ["rev-parse", "--verify", "HEAD"]).decode().strip() == head,
            "HEAD changed during source observation")
    count = sum(row["materialized"] for row in rows.values())
    result = {"head": head, "tree": tree_id, "tracked_count": len(rows),
              "materialized_count": count, "index_only_count": len(rows) - count, "files": rows}
    pin = put(output / (label + ".source-graph.json"), encoded(result))
    return result, {"graph": pin, "git_tree": tree_pin, "git_status": status_pin}


def original_module(root, name):
    module = importlib.import_module(name)
    require(Path(module.__file__).resolve(strict=True)
            == root / (name.replace(".", "/") + ".py"), "module imported outside actual checkout")
    if hasattr(module, "ROOT"):
        require(Path(module.ROOT).resolve(strict=True) == root, "original module ROOT differs")
    return module


def exact(actual, expected, message):
    require(encoded(actual) == encoded(expected), message)


def transport(root):
    """Use original declarations/readers; do not invoke any native producer."""
    refresh = original_module(root, "hia.platform.node_integrated_source_v2.refresh")
    require(tuple(refresh.CONSUMERS) == CONSUMERS, "original consumer roster differs")
    result = {"consumers": {}, "native_execution_repeated": False}
    for (name, module_name, crate, stem), header in zip(CONSUMERS, HEADERS):
        module = original_module(root, "hia.platform." + module_name + ".consumer_publish")
        names = tuple(module.SOURCES)
        require(names and len(names) == len(set(names)), "empty or duplicate declarations")
        sources = {}
        for source in names:
            relative(source)
            original = module.ident(root / source)
            require(type(original) in (tuple, list) and len(original) == 2
                    and type(original[0]) is int and type(original[1]) is str,
                    "original source identity has unexpected type")
            sources[source] = {"bytes": original[0], "sha256": original[1]}
        prefix = "trillionnium/crates/" + crate + "/native/" + stem + "_selfhost"
        hex_raw, _ = regular(root / (prefix + ".hex"))
        archive = bytes.fromhex(hex_raw.decode("ascii"))
        require(hex_raw == archive.hex().encode(), "noncanonical original consumer archive")
        pin = identity(archive)
        expected = header + "\ncompiler " + module.COMPILER_SHA + "\narchive "
        expected += str(pin["bytes"]) + " " + pin["sha256"] + "\n"
        expected += "".join("source " + str(sources[source]["bytes"]) + " "
                            + sources[source]["sha256"] + " " + source + "\n" for source in names)
        manifest, _ = regular(root / (prefix + ".manifest"))
        require(manifest == expected.encode(), "original consumer declaration differs: " + name)
        result["consumers"][name] = {"sources": sources, "archive": pin,
                                    "hex": identity(hex_raw), "manifest": identity(manifest)}
    original = original_module(root, "hia.platform.tcp_frame_composition_v1.static_build")
    require(len(original.REQUIRED) == 18 and len(set(original.REQUIRED)) == 18,
            "original TCP REQUIRED roster differs")
    sources = {relative(name): original.read(root / name)[1] for name in original.REQUIRED}
    raw, pin = original.read(root / (original.NATIVE + "tcp_frame_io_manifest.json"))
    manifest = json.loads(raw)
    require(original.jb(manifest) == raw, "TCP manifest is not original canonical JSON")
    exact(manifest["source_map"], sources, "original TCP exact mode/source map differs")
    hex_raw, hex_pin = original.read(root / (original.NATIVE + "tcp_frame_io_archive.hex"))
    archive = bytes.fromhex(hex_raw.decode("ascii"))
    require(hex_raw == (archive.hex() + "\n").encode(), "noncanonical TCP archive hex")
    exact(identity(archive), {key: manifest["archive"][key] for key in ("bytes", "sha256")},
          "TCP published archive identity differs")
    result["tcp_composition"] = {"sources": sources, "manifest": pin,
                                 "archive": identity(archive), "hex": hex_pin}
    return result


def reader(root, group):
    require(group in GROUPS and Path.cwd().resolve(strict=True) == root, "reader group/cwd differs")
    sys.path.insert(0, str(root))
    if group == "transport":
        return transport(root)
    module = original_module(root, MODULES[group])
    result = module.verify_existing()
    require(type(result) is dict and type(result.get("sources")) is dict and result["sources"],
            "original verification must return its complete admitted source map")
    for name in result["sources"]:
        relative(name)
    return result


def run(args):
    root = canonical_root(args.root)
    require(re.fullmatch(r"[0-9a-f]{40}", args.head or "") is not None,
            "expected full genuine SHA-1 commit required")
    out = Path(args.output)
    require(out.is_absolute() and out.resolve(strict=False) == out
            and not out.is_relative_to(root) and not os.path.lexists(out),
            "fresh canonical evidence directory outside source required")
    require(out.parent.is_dir() and out.parent.resolve(strict=True) == out.parent,
            "evidence parent must already exist and be canonical")
    controller = Path(__file__).resolve(strict=True)
    controller_raw, controller_state = regular(controller)
    require(args.candidate or controller == root / RELATIVE,
            "production controller must be the tracked checkout entrypoint")
    out.mkdir(mode=0o700)
    report = {"schema": "trnm.checked-checkout-original-publications.v1", "status": "FAIL",
              "root": str(root), "expected_head": args.head,
              "controller": {"path": str(controller), **identity(controller_raw)},
              "candidate_controller": bool(args.candidate), "groups": {},
              "native_execution_repeated": False, "ordinary_execution_qualified": False,
              "production_activation": False, "raw_git_permissions_claimed_compatible": False,
              "permission_materialization_performed_by_this_runner": False}
    before = None
    try:
        before, report["before"] = observation(root, args.head, out, "before")
        if not args.candidate:
            require(RELATIVE in before["files"] and before["files"][RELATIVE]["materialized"],
                    "production controller missing from genuine Git tree")
        for group in GROUPS:
            result_path = out / (group + ".result.json")
            argv = [sys.executable, "-I", "-B", "-S", str(controller), "--reader-group", group,
                    "--root", str(root), "--result", str(result_path)]
            row = {"argv": argv, "cwd": str(root), "status": "FAIL"}
            try:
                proc = subprocess.run(argv, cwd=root, env=clean_env(), capture_output=True, timeout=1800)
                row["returncode"] = proc.returncode
                row["stdout"] = put(out / (group + ".stdout.raw"), proc.stdout)
                row["stderr"] = put(out / (group + ".stderr.raw"), proc.stderr)
                require(proc.returncode == 0, "original group returned nonzero: " + group)
                result_raw, _ = regular(result_path)
                result = json.loads(result_raw)
                require(type(result) is dict and result["group"] == group
                        and result["root"] == str(root), "reader result binding differs")
                require(proc.stdout == encoded(result), "reader raw stdout/result differ")
                row["result"] = {"path": str(result_path), **identity(result_raw)}
                if group == "transport":
                    source_groups = {name: value["sources"] for name, value
                                     in result["result"]["consumers"].items()}
                    source_groups["tcp-composition"] = result["result"]["tcp_composition"]["sources"]
                    row["source_group_counts"] = {name: len(sources) for name, sources in source_groups.items()}
                    row["source_count"] = len(set().union(*(set(sources) for sources in source_groups.values())))
                else:
                    row["source_count"] = len(result["result"]["sources"])
                row["status"] = "PASS"
            except BaseException as exc:
                if isinstance(exc, subprocess.TimeoutExpired):
                    row["stdout"] = put(out / (group + ".stdout.raw"), exc.stdout or b"")
                    row["stderr"] = put(out / (group + ".stderr.raw"), exc.stderr or b"")
                    row["returncode"] = None
                row["error"] = {"type": type(exc).__name__, "message": str(exc)}
            report["groups"][group] = row
            put(out / (group + ".command.json"), encoded(row))
        after, report["after"] = observation(root, args.head, out, "after")
        exact(after, before, "tracked bytes/physical identities/Git interval changed")
        final_raw, final_state = regular(controller)
        require(final_raw == controller_raw and final_state == controller_state,
                "controller changed during original checks")
        require(set(report["groups"]) == set(GROUPS)
                and all(row["status"] == "PASS" for row in report["groups"].values()),
                "one or more original publication groups failed; original streams retained")
        report.update(status="PASS_ORIGINAL_SOURCE_COMPATIBILITY", exact_source_interval=True,
                      head=before["head"], tree=before["tree"],
                      materialized_count=before["materialized_count"],
                      index_only_count=before["index_only_count"], tracked_count=before["tracked_count"])
    except BaseException as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
        report["failure"] = put(out / "failure.txt", traceback.format_exc().encode())
        if before is not None and "after" not in report:
            try:
                after, report["after"] = observation(root, args.head, out, "failure-after")
                report["exact_source_interval"] = encoded(before) == encoded(after)
            except BaseException as secondary:
                report["after_error"] = {"type": type(secondary).__name__, "message": str(secondary)}
    finally:
        pin = put(out / "report.json", encoded(report))
    print(json.dumps({"status": report["status"], "report": pin,
                      "groups": {name: row["status"] for name, row in report["groups"].items()}},
                     sort_keys=True))
    return 0 if report["status"] == "PASS_ORIGINAL_SOURCE_COMPATIBILITY" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--head")
    parser.add_argument("--output")
    parser.add_argument("--candidate", action="store_true",
                        help="observe an external draft controller, not a committed entrypoint")
    parser.add_argument("--reader-group", choices=GROUPS, help=argparse.SUPPRESS)
    parser.add_argument("--result", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.reader_group:
        require(args.head is None and args.output is None and not args.candidate and args.result,
                "invalid child-reader invocation")
        root = canonical_root(args.root)
        result_path = Path(args.result)
        require(result_path.is_absolute() and result_path.resolve(strict=False) == result_path
                and not result_path.is_relative_to(root), "child result must be canonical external path")
        value = {"group": args.reader_group, "root": str(root), "result": reader(root, args.reader_group)}
        raw = encoded(value)
        put(result_path, raw)
        sys.stdout.buffer.write(raw)
        return 0
    require(args.result is None and args.head and args.output, "--head and --output are required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
