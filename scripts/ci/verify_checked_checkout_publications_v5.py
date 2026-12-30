#!/usr/bin/env python3
"""Read-only main-source successor checks across eleven genuine checkouts."""
from __future__ import annotations
import argparse
import hashlib
import importlib
import importlib.abc
import importlib.machinery
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import sysconfig
import traceback

RELATIVE = "scripts/ci/verify_checked_checkout_publications_v5.py"
C1 = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
C1_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
SOURCE_PARENT = "b2db49104fc746e3af1fffae045edd2bee45eb9d"
SOURCE_PARENT_TREE = "64163625ddc886cb2c3fd95b36838887ec7174d2"
INCOMING = "ef8b3d4c758e222b0cc156601f94078e5a90ef65"
INCOMING_TREE = "bf32eda9cc5a185c8bc6ba7a595b228594a102cf"
CURRENT_GROUPS = ("worker18", "arm9", "node6")
RETAINED_CHECKOUT_V4_SOURCES = (
    "scripts/ci/checkout_source_permissions_v4.py",
    "config/hia/checkout-source-modes-v4.json",
    "scripts/ci/verify_checked_checkout_publications_v4.py",
    "scripts/ci/tests/test_checkout_source_permissions_v4.py",
    "scripts/ci/tests/test_verify_checked_checkout_publications_v4.py",
    ".github/workflows/hia-checked-checkout-modes-v4.yml",
)
DOWNSTREAM_SOURCES = RETAINED_CHECKOUT_V4_SOURCES + (
    RELATIVE,
    "scripts/ci/tests/test_verify_checked_checkout_publications_v5.py",
)
GRAPH_CAPTURE_DEPENDENCIES = ('scripts/ci/hia_exact_ci_graph_v63.py', 'scripts/ci/hia_exact_current_graph_v63.py', 'scripts/ci/hia_exact_ci_inputs_v63.py', 'scripts/ci/test_hia_exact_ci_graph_v63.py', '.github/workflows/hia-current-cargo-graph-v63.yml', 'config/pon/hia-current-cargo-graph-v63.json', 'hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz', '.github/workflows/hia-current-cargo-graph-v63-worker-source.yml', '.github/workflows/hia-current-cargo-graph-v63-worker-profile.yml', '.github/workflows/hia-current-cargo-graph-v63-worker-profile-reusable.yml', '.github/workflows/hia-worker-proc-children-profile-pr-v1.yml') + (
    "scripts/ci/hia_exact_ci_graph_v64.py",
    "scripts/ci/hia_exact_current_graph_v64.py",
    "scripts/ci/hia_exact_ci_inputs_v64.py",
    "scripts/ci/hia_genuine_graph_domains_v64.py",
    "scripts/ci/hia_verified_imports_v64.py",
    "scripts/ci/test_hia_exact_ci_graph_v64.py",
    "scripts/ci/test_hia_exact_ci_inputs_v64.py",
    "scripts/ci/test_hia_genuine_graph_domains_v64.py",
    ".github/workflows/hia-current-cargo-graph-v64.yml",
    "hia/qualification/current-cargo-graph-v64/README.md",
    "config/pon/hia-current-cargo-graph-v64.json",
    "hia/qualification/current-cargo-graph-v64/normalized-graphs.json.gz",
)
DOWNSTREAM_RUNTIME_SOURCES = (
    "hia/platform/worker_proc_children_merged_profile_v1/__init__.py",
    "hia/platform/worker_proc_children_merged_profile_v1/coexist.py",
    "hia/platform/worker_proc_children_merged_profile_v1/qualify.py",
    "hia/platform/worker_proc_children_merged_profile_v1/CONTRACT.md",
    "hia/tests/test_worker_proc_children_merged_profile.py",
    ".github/workflows/hia-worker-proc-children-merged-profile-v1.yml",
    "hia/platform/mempool_durable_node_v1/qualify_merged_children_profile_v3.py",
    "hia/tests/test_mempool_durable_merged_children_profile_qualification_v3.py",
    "hia/platform/node_merged_snapshot_v1/__init__.py",
    "hia/platform/node_merged_snapshot_v1/qualification_controller.py",
    "hia/platform/node_merged_snapshot_v1/native_receipts.py",
    "hia/platform/node_merged_snapshot_v1/README.md",
    "hia/tests/test_node_merged_snapshot_qualification.py",
    "scripts/ci/hia_current_execution_scope_v64.py",
    "scripts/ci/hia_current_graph_compat_v64.py",
    "scripts/ci/run_generation_current_consumers_v64.py",
    "scripts/ci/join_generation_current_consumers_v64.py",
    "scripts/ci/test_hia_generation_feature_metadata_v64.py",
    "scripts/ci/test_hia_generation_current_admission_v64.py",
    ".github/workflows/generation-current-consumers-v64.yml",
    "scripts/ci/README-hia-current-execution-v64.md",
    "scripts/ci/run_generation_witness_owned_transport_current_v5.py",
    "scripts/ci/test_generation_witness_owned_transport_current_v5.py",
    ".github/workflows/generation-witness-owned-transport-current-v5.yml",
    "hia/platform/release_unsigned_current_graph_v8/__init__.py",
    "hia/platform/release_unsigned_current_graph_v8/contract.py",
    "hia/platform/release_unsigned_current_graph_v8/current.py",
    "hia/platform/release_unsigned_current_graph_v8/source-transition.json",
    "hia/platform/release_unsigned_current_graph_v8/README.md",
    "scripts/ci/run_current_profile_v64_release_unsigned_current_v8.py",
    "scripts/ci/test_hia_release_unsigned_current_v8.py",
    ".github/workflows/hia-release-unsigned-current-graph-v8.yml",
)
MODULES = {
    "worker18": "hia.platform.worker_followup_main_profile_source_v1.publish",
    "arm9": "hia.platform.worker_followup_main_profile_source_v1.arm",
    "node6": "hia.platform.worker_followup_main_profile_source_v1.node",
    "executor": "hia.platform.executor_schedule_native_v1.publish",
    "m05": "hia.platform.mempool_durable_node_v1.publish",
    "proc": "hia.platform.worker_proc_identity_consumer_v1.publish",
    "profile": "hia.platform.executor_profile_native_v1.publish",
    "bounded": "hia.platform.worker_bounded_read_consumer_v1.publish",
    "arm_child": "hia.platform.worker_proc_children_aarch64_main_v1.publish",
    "children": "hia.platform.worker_task_directory_main_v1.coexist",
    "subreaper": "hia.platform.worker_followup_main_profile_source_v1.subreaper",
    "task_directory_arm": "hia.platform.worker_task_directory_aarch64_main_v1.publish",
    "task_directory": "hia.platform.worker_task_directory_main_v1.publish",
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
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_OPTIONAL_LOCKS="0")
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



class VerifiedProjectImports(importlib.abc.MetaPathFinder):
    """Compile actual Git-bound project source; never load a project pyc."""
    def __init__(self, roots):
        require(type(roots) is dict and roots, "explicit import roots required")
        self.roots = {canonical_root(str(root)): head for root, head in roots.items()}
        self.trees = {}
        self.executed = {}
        self.stdlib = {Path(sysconfig.get_path(key)).resolve(strict=True) for key in ("stdlib", "platstdlib")}
        for root, head in self.roots.items():
            require(re.fullmatch(r"[0-9a-f]{40}", head or "") is not None, "full import commit required")
            require(git(root, ["rev-parse", "--verify", "HEAD"]).decode().strip() == head, "import HEAD differs")
            rows = {}
            for record in git(root, ["ls-tree", "-rz", "--full-tree", head]).split(b"\0"):
                if not record:
                    continue
                header, path = record.split(b"\t", 1)
                mode, kind, oid = header.decode("ascii").split()
                name = relative(path.decode("utf-8"))
                require(kind == "blob" and mode in ("100644", "100755"), "unsupported import tree entry")
                require(name not in rows, "duplicate import tree entry")
                rows[name] = (mode, oid)
            self.trees[root] = rows
            self.executed[root] = {}

    def owner(self, path):
        path = Path(path).absolute()
        matches = [root for root in self.roots if path.is_relative_to(root)]
        require(len(matches) <= 1, "overlapping import roots")
        return matches[0] if matches else None

    def source(self, path):
        path = Path(path).absolute()
        root = self.owner(path)
        require(root is not None, "project source outside verified roots")
        name = relative(path.relative_to(root).as_posix())
        require(name in self.trees[root], "unregistered executed project source: " + name)
        mode, oid = self.trees[root][name]
        raw, observed = regular(path)
        require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == oid,
                "executed source differs from true Git blob: " + name)
        actual_mode = stat.S_IMODE(observed["mode"])
        require(actual_mode in (0o600, 0o644) if mode == "100644" else actual_mode in (0o700, 0o755),
                "executed source Git execution class differs: " + name)
        self.executed[root][name] = {**identity(raw), "git_blob": oid, "git_mode": mode}
        return raw

    def find_spec(self, fullname, path=None, target=None):
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec is None or spec.origin in (None, "built-in", "frozen"):
            return None
        origin = Path(spec.origin).absolute()
        root = self.owner(origin)
        if root is None:
            require(any(origin.is_relative_to(base) for base in self.stdlib),
                    "import outside verified project or standard library: " + str(origin))
            return None
        require(origin.suffix == ".py", "project import must execute verified Python source")
        name = relative(origin.relative_to(root).as_posix())
        require(name not in DOWNSTREAM_SOURCES,
                "upstream publication imports downstream checkout consumer: " + name)
        require(name not in GRAPH_CAPTURE_DEPENDENCIES,
                "upstream publication imports later V63/V64 consumer: " + name)
        require(name not in DOWNSTREAM_RUNTIME_SOURCES,
                "upstream publication imports downstream ordinary consumer: " + name)
        guard = self

        class SourceLoader(importlib.abc.Loader):
            def create_module(self, spec):
                return None

            def exec_module(self, module):
                raw = guard.source(origin)
                exec(compile(raw, str(origin), "exec", dont_inherit=True), module.__dict__)

        spec.loader = SourceLoader()
        return spec

    def __enter__(self):
        for name, module in tuple(sys.modules.items()):
            filename = getattr(module, "__file__", None)
            if not filename or name == "__main__":
                continue
            path = Path(filename).absolute()
            require(self.owner(path) is None, "preloaded project module refused: " + name)
            require(path == Path(__file__).absolute() or any(path.is_relative_to(base) for base in self.stdlib),
                    "preloaded source outside verified roots: " + name)
        sys.meta_path.insert(0, self)
        return self

    def __exit__(self, kind, error, tb):
        require(self in sys.meta_path, "verified import context was replaced")
        sys.meta_path.remove(self)

    def snapshot(self):
        for name, module in tuple(sys.modules.items()):
            filename = getattr(module, "__file__", None)
            if not filename:
                continue
            path = Path(filename).absolute()
            if self.owner(path) is not None:
                self.source(path)
        return {str(root): {"head": self.roots[root], "sources": dict(sorted(self.executed[root].items()))}
                for root in self.roots}


def publication_sources(group, result):
    if group == "transport":
        rows = [item["sources"] for item in result["consumers"].values()]
        rows.append(result["tcp_composition"]["sources"])
        return set().union(*(set(row) for row in rows))
    require(type(result) is dict and type(result.get("sources")) is dict and result["sources"],
            "verification must return its complete admitted current source map")
    return set(result["sources"])


def producer_dag(group, result):
    names = publication_sources(group, result)
    for name in names:
        relative(name)
    overlap = names & set(DOWNSTREAM_SOURCES)
    require(not overlap, "upstream publication binds downstream checkout consumer: " + repr(sorted(overlap)))
    overlap = names & set(GRAPH_CAPTURE_DEPENDENCIES)
    require(not overlap, "upstream publication binds later V63/V64 capture: " + repr(sorted(overlap)))
    overlap = names & set(DOWNSTREAM_RUNTIME_SOURCES)
    require(not overlap, "upstream publication binds downstream ordinary consumer: " + repr(sorted(overlap)))
    return names


def baseline_argument(value):
    configured = os.environ.get("TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT")
    require(value or configured, "explicit genuine C1 baseline root required")
    if value and configured:
        require(value == configured, "baseline argument and environment differ")
    return canonical_root(value or configured)


def historical_argument(value, role):
    names = {"source_parent": "TRNM_HIA_CURRENT_GRAPH_SOURCE_PARENT_ROOT",
             "incoming": "TRNM_HIA_CURRENT_GRAPH_INCOMING_ROOT"}
    require(role in names, "unknown genuine historical root role")
    configured = os.environ.get(names[role])
    require(value or configured, "explicit genuine historical root required: " + role)
    if value and configured:
        require(value == configured, "historical argument and environment differ: " + role)
    return canonical_root(value or configured)


def independent_roots(root, baseline_root, source_parent_root, incoming_root):
    roots = {"current": root, "baseline": baseline_root,
             "source_parent": source_parent_root, "incoming": incoming_root}
    for name, path in roots.items():
        canonical_root(str(path))
        for other, second in roots.items():
            if name != other:
                require(path != second and not path.is_relative_to(second) and not second.is_relative_to(path),
                        "current and genuine historical roots must be independent")
    return roots


def admit_historical_roots(root, head, baseline_root, source_parent_root, incoming_root):
    roots = independent_roots(root, baseline_root, source_parent_root, incoming_root)
    identities = {"baseline": (C1, C1_TREE), "source_parent": (SOURCE_PARENT, SOURCE_PARENT_TREE),
                  "incoming": (INCOMING, INCOMING_TREE)}
    require(git(root, ["rev-parse", "--show-toplevel"]).decode().strip() == str(root)
            and git(root, ["rev-parse", "HEAD"]).decode().strip() == head, "actual current root/head differs")
    for role, (commit, tree) in identities.items():
        actual = roots[role]
        require(git(actual, ["rev-parse", "--show-toplevel"]).decode().strip() == str(actual)
                and git(actual, ["rev-parse", "HEAD"]).decode().strip() == commit
                and git(actual, ["rev-parse", "HEAD^{tree}"]).decode().strip() == tree,
                "genuine historical root/commit/tree differs: " + role)
        git(root, ["merge-base", "--is-ancestor", commit, head])
    return roots


def checked_import_results(value, current, baseline, *historical):
    observed_roots = (current, baseline, *historical)
    require(len({row["root"] for row in observed_roots}) == len(observed_roots), "duplicate observed source root")
    require(type(value) is dict and set(value) == {row["root"] for row in observed_roots},
            "executed source roots differ")
    for observed in observed_roots:
        root = observed["root"]
        item = value[root]
        require(type(item) is dict and set(item) == {"head", "sources"}
                and item["head"] == observed["graph"]["head"] and type(item["sources"]) is dict,
                "executed source binding fields differ")
        for name, pin in item["sources"].items():
            relative(name)
            row = observed["graph"]["files"].get(name)
            require(type(row) is dict and row.get("materialized") is True,
                    "executed source absent from observed Git tree")
            expected = {key: row[key] for key in ("bytes", "sha256", "git_blob", "git_mode")}
            exact(pin, expected, "executed project source differs from before observation")
    return {root: len(row["sources"]) for root, row in value.items()}



MAIN_SOURCE_ANCHOR = {
    "commit": "d0b69512db07f36d9c8b1d91f52ac9fff5ddd94d",
    "tree": "5abaf576dd4251f561c05f242cd4320f226bda7e",
    "parents": ("059d803645cc4d5c5c185d654ce031dcdb662e48",
                "660e56ddb933c9a30740599d86ea932d07dc6f5e"),
}

MAIN_ROOT_IDENTITIES = {'arm_child': {'commit': '346c5b06f8ed9e6ca99beb10f70a17a974268c18',
               'tree': 'e8d6626edb10940d4a28f12824003cfbc33da4f8'},
 'baseline': {'commit': 'bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48',
              'tree': '7dcbaee45bb3e432ceb4c96816874d952a24fba4'},
 'bounded': {'commit': '2f608a091f3bdb7b4354d57871c59dd819b4c89c',
             'tree': '4328e20c9108d8fac38ab3d3b4ba92fcd3f745d8'},
 'incoming': {'commit': 'ef8b3d4c758e222b0cc156601f94078e5a90ef65',
              'tree': 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf'},
 'node_parent': {'commit': '825a83e79108ec509cdd21e20d318c9f91711945',
                 'tree': 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03'},
 'publication_parent': {'commit': 'c25420bb252970e1b00b7637c73fe3459746e36a',
                        'tree': '612397b7d267e180d8980b560047fbdf7ee34fe2'},
 'source_parent': {'commit': 'b2db49104fc746e3af1fffae045edd2bee45eb9d',
                   'tree': '64163625ddc886cb2c3fd95b36838887ec7174d2'},
 'subreaper': {'commit': '44e57314582ce9f48838fcda498a0435b8bb89e2',
               'tree': '35055da034968d267bc13e8ae982acd47c8640e5'},
 'subreaper_parent': {'commit': '73dd84052af66917fa35d9e193fc95a748272200',
                      'tree': '38c23052dad9aa621c67b777946bfa5b6c8c141f'},
 'predecessor': {'commit': '059d803645cc4d5c5c185d654ce031dcdb662e48',
                 'tree': '487a13061c8cecfd96cdad5b86c4937c5debf906'}}
MAIN_ROOT_ARGUMENTS = ("baseline", "source_parent", "incoming", "publication_parent", "subreaper",
                           "bounded", "arm_child", "subreaper_parent", "node_parent", "predecessor")
ELEVEN_ROOT_GROUPS = ("worker18", "arm9", "node6", "arm_child", "subreaper",
                      "task_directory_arm", "task_directory", "children")
GRAPH65_CAPTURE_DEPENDENCIES = ('.github/workflows/hia-current-cargo-graph-v65.yml',
 'hia/qualification/current-cargo-graph-v65/README.md',
 'scripts/ci/hia_exact_ci_graph_v65.py',
 'scripts/ci/hia_exact_ci_inputs_v65.py',
 'scripts/ci/hia_exact_current_graph_v65.py',
 'scripts/ci/hia_genuine_graph_domains_v65.py',
 'scripts/ci/hia_verified_imports_v65.py',
 'scripts/ci/test_hia_exact_ci_graph_v65.py',
 'scripts/ci/test_hia_exact_ci_inputs_v65.py',
 'scripts/ci/test_hia_genuine_graph_domains_v65.py',
 'config/pon/hia-current-cargo-graph-v65.json',
 'hia/qualification/current-cargo-graph-v65/normalized-graphs.json.gz')
PREVIOUS_CHECKOUT_CONSUMERS = tuple(name.replace("v4", "v3") for name in RETAINED_CHECKOUT_V4_SOURCES)
COMBINED_DOWNSTREAM_RUNTIME_SOURCES = (
    "hia/platform/worker_followup_combined_profile_source_v1/coexist.py",
    "hia/platform/worker_followup_combined_profile_source_v1/qualify_ordinary.py",
    "hia/tests/test_worker_followup_combined_ordinary.py",
)


MAIN_DOWNSTREAM_RUNTIME_SOURCES = (
    "hia/platform/worker_followup_main_profile_source_v1/coexist.py",
    "hia/platform/worker_followup_main_profile_source_v1/qualify_ordinary.py",
    "hia/tests/test_worker_followup_main_ordinary.py",
)


GENERATION65_DOWNSTREAM_SOURCES = ('.github/workflows/generation-current-consumers-v65.yml', '.github/workflows/generation-witness-owned-transport-current-v6.yml', '.github/workflows/hia-release-unsigned-current-graph-v9.yml', 'hia/platform/release_unsigned_current_graph_v9/README.md', 'hia/platform/release_unsigned_current_graph_v9/__init__.py', 'hia/platform/release_unsigned_current_graph_v9/contract.py', 'hia/platform/release_unsigned_current_graph_v9/current.py', 'hia/platform/release_unsigned_current_graph_v9/source-transition.json', 'scripts/ci/README-hia-current-execution-v65.md', 'scripts/ci/hia_current_execution_scope_v65.py', 'scripts/ci/hia_current_graph_compat_v65.py', 'scripts/ci/join_generation_current_consumers_v65.py', 'scripts/ci/run_current_profile_v65_release_unsigned_current_v9.py', 'scripts/ci/run_generation_current_consumers_v65.py', 'scripts/ci/run_generation_witness_owned_transport_current_v6.py', 'scripts/ci/test_generation_witness_owned_transport_current_v6.py', 'scripts/ci/test_hia_generation_current_admission_v65.py', 'scripts/ci/test_hia_generation_feature_metadata_v65.py', 'scripts/ci/test_hia_release_unsigned_current_v9.py')


def main_root_argument(value, role):
    require(role in MAIN_ROOT_ARGUMENTS, "unknown combined historical role")
    key = "TRNM_HIA_CURRENT_GRAPH_" + role.upper() + "_ROOT"
    configured = os.environ.get(key)
    require(value or configured, "explicit genuine combined historical root required: " + role)
    if value and configured:
        require(value == configured, "combined root argument and environment differ: " + role)
    return canonical_root(value or configured)


def main_roots(root, historical):
    require(type(historical) is dict and set(historical) == set(MAIN_ROOT_ARGUMENTS),
            "all ten independent genuine historical roots required")
    roots = {"current": canonical_root(str(root)),
             **{role: canonical_root(str(path)) for role, path in historical.items()}}
    for role, path in roots.items():
        for other, second in roots.items():
            if role != other:
                require(path != second and not path.is_relative_to(second) and not second.is_relative_to(path),
                        "combined current and historical roots must be independent")
    return roots


def admit_main_source_anchor(root, head):
    anchor = MAIN_SOURCE_ANCHOR
    require(git(root, ["rev-parse", "--verify", anchor["commit"] + "^{commit}"]).decode().strip()
            == anchor["commit"], "genuine main source anchor commit differs")
    require(git(root, ["rev-parse", "--verify", anchor["commit"] + "^{tree}"]).decode().strip()
            == anchor["tree"], "genuine main source anchor tree differs")
    require(git(root, ["rev-list", "--parents", "-n", "1", anchor["commit"]]).decode().split()
            == [anchor["commit"], *anchor["parents"]], "genuine main source anchor parents differ")
    git(root, ["merge-base", "--is-ancestor", anchor["commit"], head])


def admit_main_roots(root, head, historical):
    roots = main_roots(root, historical)
    require(re.fullmatch(r"[0-9a-f]{40}", head or "") is not None, "full current commit required")
    require(git(root, ["rev-parse", "--show-toplevel"]).decode().strip() == str(root)
            and git(root, ["rev-parse", "HEAD"]).decode().strip() == head, "actual combined current root/head differs")
    admit_main_source_anchor(root, head)
    for role, expected in MAIN_ROOT_IDENTITIES.items():
        actual = roots[role]
        require(git(actual, ["rev-parse", "--show-toplevel"]).decode().strip() == str(actual)
                and git(actual, ["rev-parse", "HEAD"]).decode().strip() == expected["commit"]
                and git(actual, ["rev-parse", "HEAD^{tree}"]).decode().strip() == expected["tree"],
                "genuine combined historical root/commit/tree differs: " + role)
        if role not in ("publication_parent", "subreaper"):
            git(root, ["merge-base", "--is-ancestor", expected["commit"], head])
    return roots


def main_native_call(module, root, head, roots):
    return module.verify_existing(root, head, roots["baseline"], roots["source_parent"], roots["incoming"],
        roots["publication_parent"], roots["subreaper"], bounded_root=roots["bounded"],
        arm_child_root=roots["arm_child"], subreaper_parent_root=roots["subreaper_parent"],
        node_parent_root=roots["node_parent"], predecessor_root=roots["predecessor"])


def producer_dag_v5(group, result):
    names = producer_dag(group, result)
    require(not (names & set(GRAPH65_CAPTURE_DEPENDENCIES)),
            "upstream publication binds later V65 capture")
    require(not (names & set(PREVIOUS_CHECKOUT_CONSUMERS)),
            "upstream publication binds previous downstream checkout consumer")
    require(not (names & set(COMBINED_DOWNSTREAM_RUNTIME_SOURCES)),
            "upstream publication binds combined downstream ordinary consumer")
    require(not (names & set(MAIN_DOWNSTREAM_RUNTIME_SOURCES)),
            "upstream publication binds main downstream ordinary consumer")
    require(not (names & set(GENERATION65_DOWNSTREAM_SOURCES)),
            "upstream publication binds later generation, Witness or Release consumer")
    return names


class MainVerifiedProjectImports(VerifiedProjectImports):
    def snapshot(self):
        for name, module in tuple(sys.modules.items()):
            filename = getattr(module, "__file__", None)
            if not filename:
                continue
            path = Path(filename).absolute()
            if self.owner(path) is not None:
                if name == "__main__" and path == self._entry_source:
                    require(module is self._entry_module, "reader entry module changed")
                    super().source(path)
                else:
                    self.source(path)
        return {str(root): {"head": self.roots[root], "sources": dict(sorted(self.executed[root].items()))}
                for root in self.roots}

    def _audit_exec(self, event, arguments):
        if event != "exec" or not self._audit_active:
            return
        filename = arguments[0].co_filename
        path = Path(filename)
        if path.is_absolute() and self.owner(path) is not None:
            self.source(path)

    def __enter__(self):
        super().__enter__()
        self._entry_module = sys.modules.get("__main__")
        filename = getattr(self._entry_module, "__file__", None)
        path = Path(filename).absolute() if filename else None
        self._entry_source = path if path == Path(__file__).absolute() and self.owner(path) is not None else None
        self._audit_active = True
        sys.addaudithook(self._audit_exec)
        return self

    def __exit__(self, kind, error, tb):
        self._audit_active = False
        return super().__exit__(kind, error, tb)

    def source(self, path):
        path = Path(path).absolute()
        root = self.owner(path)
        if root is not None:
            name = relative(path.relative_to(root).as_posix())
            for forbidden in (DOWNSTREAM_SOURCES, GRAPH_CAPTURE_DEPENDENCIES,
                              DOWNSTREAM_RUNTIME_SOURCES, GRAPH65_CAPTURE_DEPENDENCIES,
                              PREVIOUS_CHECKOUT_CONSUMERS, COMBINED_DOWNSTREAM_RUNTIME_SOURCES,
                              MAIN_DOWNSTREAM_RUNTIME_SOURCES, GENERATION65_DOWNSTREAM_SOURCES):
                require(name not in forbidden,
                        "upstream publication imports forbidden downstream source: " + name)
        return super().source(path)

    def find_spec(self, fullname, path=None, target=None):
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec is not None and spec.origin not in (None, "built-in", "frozen"):
            origin = Path(spec.origin).absolute()
            root = self.owner(origin)
            if root is not None:
                name = relative(origin.relative_to(root).as_posix())
                require(name not in GRAPH65_CAPTURE_DEPENDENCIES, "upstream publication imports later V65 consumer")
                require(name not in PREVIOUS_CHECKOUT_CONSUMERS, "upstream publication imports previous checkout consumer")
                require(name not in COMBINED_DOWNSTREAM_RUNTIME_SOURCES, "upstream publication imports combined ordinary consumer")
                require(name not in MAIN_DOWNSTREAM_RUNTIME_SOURCES, "upstream publication imports main ordinary consumer")
                require(name not in GENERATION65_DOWNSTREAM_SOURCES, "upstream publication imports later generation, Witness or Release consumer")
        return super().find_spec(fullname, path, target)


def reader(root, head, historical, group):
    require(group in GROUPS and Path.cwd().resolve(strict=True) == root, "reader group/cwd differs")
    roots = admit_main_roots(root, head, historical)
    sys.path.insert(0, str(root))
    heads = {path: head if role == "current" else MAIN_ROOT_IDENTITIES[role]["commit"] for role, path in roots.items()}
    with MainVerifiedProjectImports(heads) as guard:
        if group == "transport":
            result = transport(root)
        else:
            module = original_module(root, MODULES[group])
            result = main_native_call(module, root, head, roots) if group in ELEVEN_ROOT_GROUPS else module.verify_existing()
        producer_dag_v5(group, result)
        imports = guard.snapshot()
    own_imports = set(imports[str(root)]["sources"])
    require(not ((own_imports - {RELATIVE}) & set(DOWNSTREAM_SOURCES + PREVIOUS_CHECKOUT_CONSUMERS)),
            "publication executed downstream checkout consumer")
    require(not (own_imports & set(GRAPH_CAPTURE_DEPENDENCIES + GRAPH65_CAPTURE_DEPENDENCIES)),
            "publication executed later graph capture code")
    require(not (own_imports & set(DOWNSTREAM_RUNTIME_SOURCES + COMBINED_DOWNSTREAM_RUNTIME_SOURCES + MAIN_DOWNSTREAM_RUNTIME_SOURCES + GENERATION65_DOWNSTREAM_SOURCES)),
            "publication executed downstream ordinary consumer")
    return result, imports


def run(args):
    root = canonical_root(args.root)
    historical = {role: main_root_argument(getattr(args, role + "_root"), role) for role in MAIN_ROOT_ARGUMENTS}
    roots = main_roots(root, historical)
    require(re.fullmatch(r"[0-9a-f]{40}", args.head or "") is not None, "expected full genuine SHA-1 commit required")
    out = Path(args.output)
    require(out.is_absolute() and out.resolve(strict=False) == out
            and all(not out.is_relative_to(path) and not path.is_relative_to(out) for path in roots.values())
            and not os.path.lexists(out), "fresh canonical evidence directory outside all eleven sources required")
    require(out.parent.is_dir() and out.parent.resolve(strict=True) == out.parent,
            "evidence parent must already exist and be canonical")
    controller = Path(__file__).resolve(strict=True)
    controller_raw, controller_state = regular(controller)
    require(args.candidate or controller == root / RELATIVE, "production controller must be the tracked checkout entrypoint")
    out.mkdir(mode=0o700)
    report = {"schema": "trnm.checked-checkout-current-publications.v5", "status": "FAIL",
              "root": str(root), "expected_head": args.head,
              "historical_roots": {role: {"root": str(path), **MAIN_ROOT_IDENTITIES[role]} for role, path in historical.items()},
              "controller": {"path": str(controller), **identity(controller_raw)},
              "candidate_controller": bool(args.candidate), "groups": {}, "before": {}, "after": {},
              "required_main_source_anchor": MAIN_SOURCE_ANCHOR,
              "historical_root_count": len(historical), "source_root_count": len(roots),
              "native_execution_repeated": False, "ordinary_execution_qualified": False,
              "production_activation": False, "raw_git_permissions_claimed_compatible": False,
              "permission_materialization_performed_by_this_runner": False}
    before = {}
    try:
        admit_main_roots(root, args.head, historical)
        for role, path in roots.items():
            head = args.head if role == "current" else MAIN_ROOT_IDENTITIES[role]["commit"]
            before[role], report["before"][role] = observation(path, head, out, role + "-before")
            if role != "current":
                require(before[role]["tree"] == MAIN_ROOT_IDENTITIES[role]["tree"], "genuine historical tree differs: " + role)
        if not args.candidate:
            require(RELATIVE in before["current"]["files"] and before["current"]["files"][RELATIVE]["materialized"],
                    "production controller missing from genuine Git tree")
        for group in GROUPS:
            result_path = out / (group + ".result.json")
            argv = [sys.executable, "-I", "-B", "-S", str(controller), "--reader-group", group,
                    "--root", str(root), "--head", args.head, "--result", str(result_path)]
            for role in MAIN_ROOT_ARGUMENTS:
                argv.extend(["--" + role.replace("_", "-") + "-root", str(historical[role])])
            row = {"argv": argv, "cwd": str(root), "status": "FAIL"}
            try:
                proc = subprocess.run(argv, cwd=root, env=clean_env(), capture_output=True, timeout=1800)
                row["returncode"] = proc.returncode
                row["stdout"] = put(out / (group + ".stdout.raw"), proc.stdout)
                row["stderr"] = put(out / (group + ".stderr.raw"), proc.stderr)
                require(proc.returncode == 0, "original group returned nonzero: " + group)
                result_raw, _ = regular(result_path)
                result = json.loads(result_raw)
                require(type(result) is dict and set(result) == {"group", "root", "head", "historical_roots", "result", "executed_project_sources"}
                        and result["group"] == group and result["root"] == str(root) and result["head"] == args.head,
                        "reader result binding differs")
                exact(result["historical_roots"], {role: str(path) for role, path in historical.items()}, "reader historical roots differ")
                require(proc.stdout == encoded(result), "reader raw stdout/result differ")
                row["result"] = {"path": str(result_path), **identity(result_raw)}
                observed = [{"root": str(path), "graph": before[role]} for role, path in roots.items()]
                row["executed_source_counts"] = checked_import_results(result["executed_project_sources"], *observed)
                names = producer_dag_v5(group, result["result"])
                row["source_count"] = len(names)
                if group == "transport":
                    source_groups = {name: value["sources"] for name, value in result["result"]["consumers"].items()}
                    source_groups["tcp-composition"] = result["result"]["tcp_composition"]["sources"]
                    row["source_group_counts"] = {name: len(sources) for name, sources in source_groups.items()}
                row["status"] = "PASS"
            except BaseException as exc:
                if isinstance(exc, subprocess.TimeoutExpired):
                    row["stdout"] = put(out / (group + ".stdout.raw"), exc.stdout or b"")
                    row["stderr"] = put(out / (group + ".stderr.raw"), exc.stderr or b"")
                    row["returncode"] = None
                row["error"] = {"type": type(exc).__name__, "message": str(exc)}
            report["groups"][group] = row
            put(out / (group + ".command.json"), encoded(row))

        for role, path in roots.items():
            head = args.head if role == "current" else MAIN_ROOT_IDENTITIES[role]["commit"]
            after, report["after"][role] = observation(path, head, out, role + "-after")
            exact(after, before[role], "complete source/physical/Git interval changed: " + role)
        final_raw, final_state = regular(controller)
        require(final_raw == controller_raw and final_state == controller_state, "controller changed during original checks")
        require(set(report["groups"]) == set(GROUPS) and len(GROUPS) == 14
                and all(row["status"] == "PASS" for row in report["groups"].values()),
                "one or more original publication groups failed; original streams retained")
        report.update(status="PASS_CURRENT_PUBLICATION_SOURCE_COMPATIBILITY",
                      exact_source_interval=True, exact_historical_intervals=True, downstream_dag_checked=True,
                      genuine_main_source_anchor_verified=True,
                      head=before["current"]["head"], tree=before["current"]["tree"],
                      materialized_count=before["current"]["materialized_count"],
                      index_only_count=before["current"]["index_only_count"], tracked_count=before["current"]["tracked_count"])
    except BaseException as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
        report["failure"] = put(out / "failure.txt", traceback.format_exc().encode())
        for role, observed in before.items():
            if role in report["after"]:
                continue
            try:
                head = args.head if role == "current" else MAIN_ROOT_IDENTITIES[role]["commit"]
                after, report["after"][role] = observation(roots[role], head, out, role + "-failure-after")
                report.setdefault("failure_source_intervals", {})[role] = encoded(observed) == encoded(after)
            except BaseException as secondary:
                report.setdefault("after_errors", {})[role] = {"type": type(secondary).__name__, "message": str(secondary)}
    finally:
        pin = put(out / "report.json", encoded(report))
    print(json.dumps({"status": report["status"], "report": pin,
                      "groups": {name: row["status"] for name, row in report["groups"].items()}}, sort_keys=True))
    return 0 if report["status"] == "PASS_CURRENT_PUBLICATION_SOURCE_COMPATIBILITY" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--head")
    for role in MAIN_ROOT_ARGUMENTS:
        parser.add_argument("--" + role.replace("_", "-") + "-root", help="Explicit genuine " + role + "; matching environment fallback")
    parser.add_argument("--output")
    parser.add_argument("--candidate", action="store_true", help="External candidate controller, not a committed entrypoint")
    parser.add_argument("--reader-group", choices=GROUPS, help=argparse.SUPPRESS)
    parser.add_argument("--result", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.reader_group:
        require(args.head and args.output is None and not args.candidate and args.result, "invalid child-reader invocation")
        root = canonical_root(args.root)
        historical = {role: main_root_argument(getattr(args, role + "_root"), role) for role in MAIN_ROOT_ARGUMENTS}
        roots = main_roots(root, historical)
        result_path = Path(args.result)
        require(result_path.is_absolute() and result_path.resolve(strict=False) == result_path
                and all(not result_path.is_relative_to(path) and not path.is_relative_to(result_path) for path in roots.values()),
                "child result must be canonical and external to all roots")
        result, imports = reader(root, args.head, historical, args.reader_group)
        value = {"group": args.reader_group, "root": str(root), "head": args.head,
                 "historical_roots": {role: str(path) for role, path in historical.items()},
                 "result": result, "executed_project_sources": imports}
        raw = encoded(value)
        put(result_path, raw)
        sys.stdout.buffer.write(raw)
        return 0
    require(args.result is None and args.head and args.output, "--head and --output are required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
