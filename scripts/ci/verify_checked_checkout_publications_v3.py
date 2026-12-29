#!/usr/bin/env python3
"""Read-only current epoch checks after explicit v3 checkout materialization."""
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

RELATIVE = "scripts/ci/verify_checked_checkout_publications_v3.py"
C1 = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
C1_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
SOURCE_PARENT = "b2db49104fc746e3af1fffae045edd2bee45eb9d"
SOURCE_PARENT_TREE = "64163625ddc886cb2c3fd95b36838887ec7174d2"
INCOMING = "ef8b3d4c758e222b0cc156601f94078e5a90ef65"
INCOMING_TREE = "bf32eda9cc5a185c8bc6ba7a595b228594a102cf"
CURRENT_GROUPS = ("worker18", "arm9", "node6")
DOWNSTREAM_SOURCES = (
    "scripts/ci/checkout_source_permissions_v3.py",
    "config/hia/checkout-source-modes-v3.json",
    RELATIVE,
    "scripts/ci/tests/test_checkout_source_permissions_v3.py",
    "scripts/ci/tests/test_verify_checked_checkout_publications_v3.py",
    ".github/workflows/hia-checked-checkout-modes-v3.yml",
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
    "worker18": "hia.platform.worker_proc_children_merged_profile_source_v1.publish",
    "arm9": "hia.platform.worker_proc_children_merged_profile_source_v1.arm",
    "node6": "hia.platform.worker_proc_children_merged_profile_source_v1.node",
    "executor": "hia.platform.executor_schedule_native_v1.publish",
    "m05": "hia.platform.mempool_durable_node_v1.publish",
    "proc": "hia.platform.worker_proc_identity_consumer_v1.publish",
    "profile": "hia.platform.executor_profile_native_v1.publish",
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


def reader(root, head, baseline_root, source_parent_root, incoming_root, group):
    require(group in GROUPS and Path.cwd().resolve(strict=True) == root, "reader group/cwd differs")
    admit_historical_roots(root, head, baseline_root, source_parent_root, incoming_root)
    sys.path.insert(0, str(root))
    with VerifiedProjectImports({root: head, baseline_root: C1,
                                 source_parent_root: SOURCE_PARENT, incoming_root: INCOMING}) as guard:
        if group == "transport":
            result = transport(root)
        else:
            module = original_module(root, MODULES[group])
            if group in CURRENT_GROUPS:
                result = module.verify_existing(root, head, baseline_root, source_parent_root, incoming_root)
            else:
                result = module.verify_existing()
        producer_dag(group, result)
        imports = guard.snapshot()
    own_imports = set(imports[str(root)]["sources"])
    require(not ((own_imports - {RELATIVE}) & set(DOWNSTREAM_SOURCES)),
            "publication executed downstream checkout consumer")
    require(not (own_imports & set(GRAPH_CAPTURE_DEPENDENCIES)),
            "publication executed later V63/V64 capture code")
    require(not (own_imports & set(DOWNSTREAM_RUNTIME_SOURCES)),
            "publication executed downstream ordinary consumer")
    return result, imports


def run(args):
    root = canonical_root(args.root)
    baseline_root = baseline_argument(args.baseline_root)
    source_parent_root = historical_argument(args.source_parent_root, "source_parent")
    incoming_root = historical_argument(args.incoming_root, "incoming")
    roots = independent_roots(root, baseline_root, source_parent_root, incoming_root)
    require(re.fullmatch(r"[0-9a-f]{40}", args.head or "") is not None,
            "expected full genuine SHA-1 commit required")
    out = Path(args.output)
    require(out.is_absolute() and out.resolve(strict=False) == out
            and all(not out.is_relative_to(path) and not path.is_relative_to(out) for path in roots.values())
            and not os.path.lexists(out),
            "fresh canonical evidence directory outside source required")
    require(out.parent.is_dir() and out.parent.resolve(strict=True) == out.parent,
            "evidence parent must already exist and be canonical")
    controller = Path(__file__).resolve(strict=True)
    controller_raw, controller_state = regular(controller)
    require(args.candidate or controller == root / RELATIVE,
            "production controller must be the tracked checkout entrypoint")
    out.mkdir(mode=0o700)
    report = {"schema": "trnm.checked-checkout-current-publications.v3", "status": "FAIL",
              "root": str(root), "expected_head": args.head, "baseline_root": str(baseline_root),
              "baseline_commit": C1, "baseline_tree": C1_TREE,
              "source_parent_root": str(source_parent_root), "source_parent_commit": SOURCE_PARENT,
              "source_parent_tree": SOURCE_PARENT_TREE, "incoming_root": str(incoming_root),
              "incoming_commit": INCOMING, "incoming_tree": INCOMING_TREE,
              "controller": {"path": str(controller), **identity(controller_raw)},
              "candidate_controller": bool(args.candidate), "groups": {},
              "native_execution_repeated": False, "ordinary_execution_qualified": False,
              "production_activation": False, "raw_git_permissions_claimed_compatible": False,
              "permission_materialization_performed_by_this_runner": False}
    before = None
    try:
        admit_historical_roots(root, args.head, baseline_root, source_parent_root, incoming_root)
        before, report["before"] = observation(root, args.head, out, "before")
        baseline_before, report["baseline_before"] = observation(baseline_root, C1, out, "baseline-before")
        require(baseline_before["tree"] == C1_TREE, "actual baseline tree differs")
        parent_before, report["source_parent_before"] = observation(source_parent_root, SOURCE_PARENT, out, "source-parent-before")
        incoming_before, report["incoming_before"] = observation(incoming_root, INCOMING, out, "incoming-before")
        require(parent_before["tree"] == SOURCE_PARENT_TREE and incoming_before["tree"] == INCOMING_TREE,
                "genuine parent trees differ")
        if not args.candidate:
            require(RELATIVE in before["files"] and before["files"][RELATIVE]["materialized"],
                    "production controller missing from genuine Git tree")
        for group in GROUPS:
            result_path = out / (group + ".result.json")
            argv = [sys.executable, "-I", "-B", "-S", str(controller), "--reader-group", group,
                    "--root", str(root), "--head", args.head, "--baseline-root", str(baseline_root),
                    "--source-parent-root", str(source_parent_root), "--incoming-root", str(incoming_root),
                    "--result", str(result_path)]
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
                        and result["root"] == str(root) and result["head"] == args.head
                        and result["baseline_root"] == str(baseline_root)
                        and result["source_parent_root"] == str(source_parent_root)
                        and result["incoming_root"] == str(incoming_root), "reader result binding differs")
                require(proc.stdout == encoded(result), "reader raw stdout/result differ")
                row["result"] = {"path": str(result_path), **identity(result_raw)}
                row["executed_source_counts"] = checked_import_results(result["executed_project_sources"],
                    {"root": str(root), "graph": before}, {"root": str(baseline_root), "graph": baseline_before},
                    {"root": str(source_parent_root), "graph": parent_before},
                    {"root": str(incoming_root), "graph": incoming_before})
                producer_dag(group, result["result"])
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
        baseline_after, report["baseline_after"] = observation(baseline_root, C1, out, "baseline-after")
        exact(baseline_after, baseline_before, "genuine C1 bytes/physical/Git interval changed")
        parent_after, report["source_parent_after"] = observation(source_parent_root, SOURCE_PARENT, out, "source-parent-after")
        incoming_after, report["incoming_after"] = observation(incoming_root, INCOMING, out, "incoming-after")
        exact(parent_after, parent_before, "genuine b2db bytes/physical/Git interval changed")
        exact(incoming_after, incoming_before, "genuine ef8 bytes/physical/Git interval changed")
        final_raw, final_state = regular(controller)
        require(final_raw == controller_raw and final_state == controller_state,
                "controller changed during original checks")
        require(set(report["groups"]) == set(GROUPS)
                and all(row["status"] == "PASS" for row in report["groups"].values()),
                "one or more original publication groups failed; original streams retained")
        report.update(status="PASS_CURRENT_PUBLICATION_SOURCE_COMPATIBILITY", exact_source_interval=True,
                      exact_baseline_interval=True, exact_source_parent_interval=True,
                      exact_incoming_interval=True, downstream_dag_checked=True,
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
    return 0 if report["status"] == "PASS_CURRENT_PUBLICATION_SOURCE_COMPATIBILITY" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--head")
    parser.add_argument("--baseline-root", help="genuine independent C1; explicit matching environment fallback")
    parser.add_argument("--source-parent-root", help="genuine b2db source parent; matching environment fallback")
    parser.add_argument("--incoming-root", help="genuine ef8 incoming parent; matching environment fallback")
    parser.add_argument("--output")
    parser.add_argument("--candidate", action="store_true",
                        help="observe an external draft controller, not a committed entrypoint")
    parser.add_argument("--reader-group", choices=GROUPS, help=argparse.SUPPRESS)
    parser.add_argument("--result", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.reader_group:
        require(args.head and args.output is None and not args.candidate and args.result,
                "invalid child-reader invocation")
        root = canonical_root(args.root)
        result_path = Path(args.result)
        require(result_path.is_absolute() and result_path.resolve(strict=False) == result_path
                and not result_path.is_relative_to(root), "child result must be canonical external path")
        baseline_root = baseline_argument(args.baseline_root)
        source_parent_root = historical_argument(args.source_parent_root, "source_parent")
        incoming_root = historical_argument(args.incoming_root, "incoming")
        roots = independent_roots(root, baseline_root, source_parent_root, incoming_root)
        require(all(not result_path.is_relative_to(path) for path in roots.values()),
                "child evidence overlaps a historical root")
        result, imports = reader(root, args.head, baseline_root, source_parent_root, incoming_root, args.reader_group)
        value = {"group": args.reader_group, "root": str(root), "head": args.head,
                 "baseline_root": str(baseline_root), "source_parent_root": str(source_parent_root),
                 "incoming_root": str(incoming_root), "result": result, "executed_project_sources": imports}
        raw = encoded(value)
        put(result_path, raw)
        sys.stdout.buffer.write(raw)
        return 0
    require(args.result is None and args.head and args.output, "--head and --output are required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
