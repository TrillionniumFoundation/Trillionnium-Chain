#!/usr/bin/env python3
"""Build and independently read back a native, two-domain source carrier.

The old FILES emitter and its frozen native manifests are unchanged. The actual
current Git source and the actual frozen donor are delivered under separate
directories. Delivery does not qualify either source as a native application.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
DONOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
LEGACY = "scripts/refresh_distributed_source_inventory.py"
LEGACY_SHA256 = "2d7cebbd939abecb39e4ba5754aec5612f7c760a4308388324f111875330de1d"
LEGACY_INVENTORY = "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
RUNTIME = "scripts/source_carrier_v3/runtime.rs"
SCHEMA = "trnm.distributed-source-carrier.v3"
DOMAINS = ("current", "frozen_hia_donor")
# The current decisions profile consumes both local archives in addition to
# its source declarations. Keep these out of the immutable donor inventory.
CURRENT_WORKER_ARCHIVES = (
    "trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_selfhost.hex",
)
MAX_FILE = 64 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024
MAX_FILES = 50_000
SOURCE_SUFFIXES = frozenset((".rs", ".py", ".sh", ".json", ".toml", ".hepta",
                            ".c", ".h", ".S", ".s", ".ld", ".map", ".md", ".txt", ".der",
                            ".yml", ".yaml"))
MANIFESTS = tuple("trillionnium/crates/trnm-worker-task-state-boundary/native/" + name + "_source.json"
                  for name in ("task_lock", "ack_append", "log_append", "ingress_flush_update",
                               "private_owner_bridge", "private_submission_v6"))
GETTERS = ("task_lock_inputs", "ack_append_inputs", "log_append_inputs",
           "ingress_flush_update_inputs", "private_owner_bridge_inputs", "private_submission_v6_inputs")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON field")
            result[key] = value
        return result

    def nonfinite(_value):
        raise ValueError("non-finite JSON value")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)


def canonical_path(name):
    require(type(name) is str and re.fullmatch(r"[A-Za-z0-9_./+-]+", name) is not None
            and all(part not in ("", ".", "..") for part in name.split("/")),
            "noncanonical source path")
    return name


def ordinary_bytes(root, name):
    """Read the actual inode without symlink traversal and bind its stable mode."""
    canonical_path(name)
    root = Path(root)
    require(root.is_absolute(), "source root must be absolute")
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    directory = os.open("/", flags | os.O_DIRECTORY)
    try:
        for part in (*root.parts[1:], *Path(name).parts[:-1]):
            following = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = following
        descriptor = os.open(Path(name).name, flags, dir_fd=directory)
    finally:
        os.close(directory)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and not before.st_mode & 0o7000 and before.st_size <= MAX_FILE,
                "source is not a bounded single-link regular file: " + name)
        raw = stream.read(MAX_FILE + 1)
        after = os.fstat(stream.fileno())
    stable = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                            value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    require(stable(before) == stable(after) and len(raw) == before.st_size,
            "source changed during read: " + name)
    mode = "100755" if before.st_mode & 0o111 else "100644"
    return raw, mode


def git(root, *arguments):
    environment = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), *arguments],
                                   env=environment)


def git_tree(root, commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit) is not None, "use an exact Git commit")
    result = {}
    for record in git(root, "ls-tree", "-r", "-z", commit).split(b"\0"):
        if not record:
            continue
        header, path = record.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        name = path.decode("utf-8")
        require(name not in result, "duplicate Git tree path")
        result[name] = {"mode": mode, "kind": kind, "blob": blob}
    return result


def legacy_paths(raw):
    text = raw.decode("utf-8")
    lines = text.splitlines()
    require(len(lines) >= 3 and (len(lines) - 3) % 7 == 0, "legacy inventory shape differs")
    paths = []
    rebuilt = ["// Embedded exact bytes. Regenerate inventory when adding native source files.",
               "pub const FILES: &[(&str, &[u8])] = &["]
    for index in range(2, len(lines) - 1, 7):
        match = re.fullmatch(r'        "([A-Za-z0-9_./+-]+)",', lines[index + 1])
        require(match is not None, "legacy inventory entry differs")
        name = canonical_path(match[1])
        paths.append(name)
        rebuilt.extend(("    (", f'        "{name}",', "        include_bytes!(concat!(",
                        '            env!("CARGO_MANIFEST_DIR"),', f'            "/../../../{name}"',
                        "        )),", "    ),"))
    require(paths == sorted(set(paths)) and "\n".join(rebuilt + ["];", ""]) == text,
            "legacy inventory is not the exact canonical emitter format")
    return paths


def selected_paths(root, commit, domain):
    """Derive the actual source roster; no current Cargo or HIA hash is frozen."""
    require(domain in DOMAINS, "unknown source domain")
    tree = git_tree(root, commit)

    def blob(name):
        require(name in tree and tree[name]["kind"] == "blob"
                and tree[name]["mode"] in ("100644", "100755"), "missing regular Git input: " + name)
        return git(root, "cat-file", "blob", tree[name]["blob"])

    paths = set(legacy_paths(blob(LEGACY_INVENTORY)))
    paths.update(("AGENTS.md", "PROJECT_BOUNDARY.json", "PROJECT_ID", "rust-toolchain.toml",
                  "trillionnium/Cargo.toml", "trillionnium/Cargo.lock", LEGACY, LEGACY_INVENTORY))
    for name in MANIFESTS:
        manifest = decode(blob(name))
        paths.add(name)
        paths.update(manifest["sources"])
    # The exact old discovery stays included for both domains. Its current
    # source values are transported independently from the frozen source values.
    for name in tree:
        path = Path(name)
        if name.startswith(("trillionnium/crates/", "config/")) and (
                path.suffix in (".rs", ".json", ".der") or path.name == "Cargo.toml"):
            paths.add(name)
        if domain == "current" and name.startswith(("hia/", "scripts/", ".github/workflows/")) and (
                not name.startswith("hia/qualification/") and path.suffix in SOURCE_SUFFIXES):
            paths.add(name)
    if domain == "current":
        paths.update(("scripts/distributed_source_carrier_v3.py", RUNTIME))
        paths.update(CURRENT_WORKER_ARCHIVES)
    require(len(paths) <= MAX_FILES, "source roster exceeds bound")
    for name in paths:
        canonical_path(name)
        require(name in tree and tree[name]["kind"] == "blob"
                and tree[name]["mode"] in ("100644", "100755"),
                "source roster includes an absent or nonregular Git input: " + name)
    return sorted(paths)


def repository_context(root, expected):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root, "repository root must be canonical")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
            "use the actual repository root")
    require(git(root, "rev-parse", "HEAD").decode().strip() == expected, "source commit differs")
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=all"), "source checkout is not clean")
    require(not git(root, "for-each-ref", "--format=%(refname)", "refs/replace/"), "replacement refs are not allowed")
    grafts = Path(git(root, "rev-parse", "--git-path", "info/grafts").decode().strip())
    require(not (grafts if grafts.is_absolute() else root / grafts).exists(), "grafted history is not allowed")
    origin = git(root, "remote", "get-url", "origin").decode().strip()
    require(origin in ("https://github.com/TrillionniumFoundation/Trillionnium-Chain.git",
                       "https://github.com/TrillionniumFoundation/Trillionnium-Chain",
                       "git@github.com:TrillionniumFoundation/Trillionnium-Chain.git"), "foreign source repository")
    return {"commit": expected, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "repository": "TrillionniumFoundation/Trillionnium-Chain"}


def capture(root, commit, domain, paths):
    context = repository_context(root, commit)
    tree = git_tree(root, commit)
    records = []
    for name in paths:
        raw, mode = ordinary_bytes(root, name)
        expected = tree[name]
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(expected == {"mode": mode, "kind": "blob", "blob": blob},
                "actual source differs from its genuine Git tree: " + name)
        records.append({"domain": domain, "path": name, "mode": mode, "git_blob": blob, **identity(raw)})
    require(context == repository_context(root, commit), "source changed during capture")
    return {"context": context, "records": records}


DONOR_PROGRAM = r'''from pathlib import Path
import hashlib, importlib.util, json
root = Path.cwd().resolve(strict=True)
path = root / 'scripts/refresh_distributed_source_inventory.py'
raw = path.read_bytes()
if hashlib.sha256(raw).hexdigest() != '2d7cebbd939abecb39e4ba5754aec5612f7c760a4308388324f111875330de1d':
    raise ValueError('Original donor inventory script differs')
spec = importlib.util.spec_from_file_location('source_carrier_actual_legacy_donor', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
if module.ROOT != root or Path(module.__file__).resolve() != path:
    raise ValueError('Original donor getter has another actual source root')
getters = ('task_lock_inputs','ack_append_inputs','log_append_inputs','ingress_flush_update_inputs',
           'private_owner_bridge_inputs','private_submission_v6_inputs')
rendered = module.render()
if rendered != module.OUTPUT.read_text():
    raise ValueError('Original donor distributed source inventory differs')
print(json.dumps({'schema':'trnm.source-carrier-original-donor.v3',
    'getters':{name:sorted(getattr(module,name)()) for name in getters},
    'legacy_check':True,'render_sha256':hashlib.sha256(rendered.encode()).hexdigest()},sort_keys=True))
'''


def run_command(command, cwd, output, name, environment=None, timeout=120):
    record = {"argv": [str(word) for word in command], "cwd": str(cwd), "timeout_seconds": timeout}
    try:
        process = subprocess.run(record["argv"], cwd=cwd, env=environment, capture_output=True, timeout=timeout)
        stdout, stderr, returncode = process.stdout, process.stderr, process.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, returncode = error.stdout or b"", error.stderr or b"", None
        record["timed_out"] = True
    (output / (name + ".stdout")).write_bytes(stdout)
    (output / (name + ".stderr")).write_bytes(stderr)
    record.update(returncode=returncode, stdout=identity(stdout), stderr=identity(stderr))
    (output / (name + ".json")).write_bytes(encode(record))
    require(returncode == 0, name + " failed; original output is retained")
    return stdout


def make_manifest(snapshots, donor_observation):
    require(set(snapshots) == set(DOMAINS), "both genuine source domains are required")
    records = [row for domain in DOMAINS for row in snapshots[domain]["records"]]
    records.sort(key=lambda row: row["domain"] + "/" + row["path"])
    require(0 < len(records) <= MAX_FILES and sum(row["bytes"] for row in records) <= MAX_TOTAL,
            "combined source carrier exceeds bounds")
    return {"schema": SCHEMA, "source_domains": {name: snapshots[name]["context"] for name in DOMAINS},
            "records": records, "payload_bytes": sum(row["bytes"] for row in records),
            "original_donor_observation": donor_observation,
            "scope": "current Rust/config, HIA authoring and CI sources plus both complete legacy inventory rosters",
            "claims": {"separate_original_and_current_payloads": True,
                       "frozen_manifest_rebound": False, "old_fingerprint_format_changed": False,
                       "current_worker_or_node_qualified": False, "native_runtime_selected": False,
                       "whole_chain_native": False, "production_activation": False}}


def inventory_source(manifest, roots, manifest_path):
    raw = encode(manifest)
    require(not any(ord(ch) < 32 for ch in str(manifest_path)), "control character in manifest path")
    rows = ["// Source carrier v3: generated from actual, separately captured Git domains.",
            "pub const MANIFEST_JSON: &[u8] = include_bytes!(" + json.dumps(str(manifest_path), ensure_ascii=False) + ");",
            'pub const MANIFEST_SHA256: &str = "' + hashlib.sha256(raw).hexdigest() + '";',
            "pub const PAYLOAD_BYTES: u64 = " + str(manifest["payload_bytes"]) + ";",
            "pub const FILES: &[SourceFile] = &["]
    for row in manifest["records"]:
        name = row["domain"] + "/" + canonical_path(row["path"])
        path = str(roots[row["domain"]] / row["path"])
        require(not any(ord(ch) < 32 for ch in path), "control character in actual source root")
        mode = "0o755" if row["mode"] == "100755" else "0o644"
        rows.append("    SourceFile { path: " + json.dumps(name) + ", mode: " + mode
                    + ", bytes: include_bytes!(" + json.dumps(path, ensure_ascii=False) + ") },")
    return ("\n".join(rows + ["];", ""])).encode()


def verify_export(destination, expected_manifest):
    """Independent byte/mode reader; does not execute delivered source or tools."""
    raw, mode = ordinary_bytes(destination, "manifest.json")
    require(mode == "100644" and raw == encode(expected_manifest)
            and stat.S_IMODE((destination / "manifest.json").stat(follow_symlinks=False).st_mode) == 0o644,
            "delivered manifest differs")
    expected_files = {"manifest.json"}
    expected_directories = set()
    total = 0
    for row in expected_manifest["records"]:
        name = row["domain"] + "/" + canonical_path(row["path"])
        require(row["domain"] in DOMAINS and name not in expected_files, "duplicate or foreign source domain")
        expected_files.add(name)
        expected_directories.update(parent.as_posix() for parent in Path(name).parents if parent != Path("."))
        content, actual_mode = ordinary_bytes(destination, name)
        blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        require(identity(content) == {"bytes": row["bytes"], "sha256": row["sha256"]}
                and blob == row["git_blob"] and actual_mode == row["mode"]
                and stat.S_IMODE((destination / name).stat(follow_symlinks=False).st_mode)
                == (0o755 if row["mode"] == "100755" else 0o644),
                "delivered source differs: " + name)
        total += len(content)
    files, directories = set(), set()
    for directory, subdirectories, leaves in os.walk(destination, followlinks=False):
        for name in subdirectories:
            path = Path(directory) / name
            require(not path.is_symlink(), "unexpected output directory symlink")
            directories.add(path.relative_to(destination).as_posix())
        files.update((Path(directory) / name).relative_to(destination).as_posix() for name in leaves)
    require(files == expected_files and directories == expected_directories, "delivered path roster differs")
    require(total == expected_manifest["payload_bytes"], "delivered byte count differs")
    return {"files": len(expected_manifest["records"]), "bytes": total,
            "manifest_sha256": hashlib.sha256(raw).hexdigest(), "all_bytes_and_modes_checked": True}


def qualify(current, current_commit, donor, rustc, output):
    roots = {"current": current, "frozen_hia_donor": donor}
    require(all(path.is_absolute() and path.resolve(strict=True) == path for path in roots.values()),
            "use canonical source directories")
    require(current != donor and not current.is_relative_to(donor) and not donor.is_relative_to(current),
            "source domains need distinct real directories")
    require(output.is_absolute() and not output.exists() and not output.is_symlink()
            and output.parent.resolve(strict=True) == output.parent
            and all(not output.is_relative_to(root) and not root.is_relative_to(output) for root in roots.values()),
            "evidence output must be absent and outside both source domains")
    output.mkdir(mode=0o700, parents=True)
    result = {"schema": "trnm.distributed-source-carrier-qualification.v3", "status": "FAIL",
              "current_worker_or_node_qualified": False, "production_activation": False}
    try:
        require(current == ROOT, "execute the actual current producer's carrier program")
        paths = {domain: selected_paths(root, current_commit if domain == "current" else DONOR, domain)
                 for domain, root in roots.items()}
        snapshots = {domain: capture(root, current_commit if domain == "current" else DONOR, domain, paths[domain])
                     for domain, root in roots.items()}
        (output / "sources-before.json").write_bytes(encode(snapshots))
        for root in roots.values():
            require(identity(ordinary_bytes(root, LEGACY)[0])["sha256"] == LEGACY_SHA256,
                    "original legacy generator must remain unchanged")
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                           GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
        run_command([Path(sys.executable).resolve(), "-I", "-S", "-B", donor / LEGACY, "--check"],
                    donor, output, "original-donor-cli-check", environment)
        donor_raw = run_command([Path(sys.executable).resolve(), "-I", "-S", "-B", "-c", DONOR_PROGRAM],
                                donor, output, "original-donor-check", environment)
        donor_observation = decode(donor_raw)
        require(donor_observation.get("legacy_check") is True
                and set(donor_observation.get("getters", {})) == set(GETTERS), "original donor checks incomplete")
        manifest = make_manifest(snapshots, donor_observation)
        manifest_path = output / "manifest.json"
        manifest_path.write_bytes(encode(manifest))
        inventory = output / "inventory.rs"
        inventory.write_bytes(inventory_source(manifest, roots, manifest_path))
        compiler_raw, _mode = ordinary_bytes(rustc.parent, rustc.name)
        compiler = identity(compiler_raw)
        version = run_command([rustc, "-Vv"], current, output, "rustc-version")
        require(b"release: 1.95.0\n" in version
                and b"commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860\n" in version
                and b"host: x86_64-unknown-linux-gnu\n" in version,
                "carrier requires the pinned Rust 1.95.0 x86_64 Linux compiler")
        binary = output / "source_carrier_v3"
        build_environment = dict(environment, TRNM_SOURCE_CARRIER_V3_INVENTORY=str(inventory))
        run_command([rustc, "--edition=2024", "--crate-name", "trnm_source_carrier_v3",
                     "-D", "warnings", "-C", "opt-level=1", current / RUNTIME, "-o", binary],
                    current, output, "native-build", build_environment, timeout=600)
        metadata = run_command([binary, "manifest"], output, output, "native-manifest")
        require(metadata == encode(manifest), "actual native embedded manifest differs")
        destination = output / "delivered"
        receipt = decode(run_command([binary, "unpack", destination, identity(metadata)["sha256"]],
                                      output, output, "native-unpack", timeout=600))
        readback = verify_export(destination, manifest)
        require(receipt == {"schema": "trnm.source-carrier-unpack.v3", "files": readback["files"],
                            "bytes": readback["bytes"], "manifest_sha256": readback["manifest_sha256"],
                            "application_qualified": False}, "native completion receipt differs")
        after = {domain: capture(root, current_commit if domain == "current" else DONOR, domain, paths[domain])
                 for domain, root in roots.items()}
        (output / "sources-after.json").write_bytes(encode(after))
        require(after == snapshots and identity(ordinary_bytes(rustc.parent, rustc.name)[0]) == compiler,
                "source or compiler changed during qualification")
        result.update(status="NATIVE_SOURCE_CARRIER_V3_ROUNDTRIP_PASS", compiler=compiler,
                      source_domains=manifest["source_domains"], source_unchanged=True,
                      original_donor_checks_preserved=True, binary=identity(binary.read_bytes()), readback=readback)
    except BaseException as error:
        result["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        (output / "result.json").write_bytes(encode(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    paths = subparsers.add_parser("paths", help="print the complete sparse-checkout path roster")
    paths.add_argument("--repository", required=True, type=Path)
    paths.add_argument("--commit", required=True)
    paths.add_argument("--domain", required=True, choices=DOMAINS)
    run = subparsers.add_parser("qualify", help="execute original donor checks and the real native carrier")
    run.add_argument("--expected-head", required=True)
    run.add_argument("--donor", required=True, type=Path)
    run.add_argument("--rustc", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "paths":
        if args.domain == "frozen_hia_donor":
            require(args.commit == DONOR, "use the fixed genuine donor")
        print("\n".join("/" + path for path in selected_paths(args.repository, args.commit, args.domain)))
    else:
        print(json.dumps(qualify(ROOT, args.expected_head, args.donor, args.rustc, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
