"""Compose the public577 caller inverse with both unchanged Worker history readers.

This module admits only the three ordinary-caller source transitions. Registry,
ARM roster, transport and native-publication admission remain separate gates.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from hia.platform.worker_proc_source_v1 import source_history as strict
from hia.platform.worker_proc_children_source_v1 import source_history as children

if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
    raise RuntimeError("Worker public577 history requires unoptimized Python")

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/worker_proc_public577_source_v1/"
SELF = HERE + "source_history.py"
CONTRACT = HERE + "source-transition.json"
CONTRACT_SHA256 = "ed1366a8c761eaac1300d12601774a3a2c609278146123c429c44a9f4ed75a89"
PREDECESSOR = "e2ebe34db54ca9a545afcb2cd71c987d3854073d"
PREDECESSOR_TREE = "c1f3edfc1340c14316b16169c4f72215e1101122"
PUBLIC_ORIGIN = "577cb34d07a5c4a74e44796ec018f27ef3d93d3d"
PUBLIC_ORIGIN_TREE = "03a9a49a89426fc1c19d723d7f2961c003a3d8cf"
PATHS = children.PATHS
ORIGINALS = children.ORIGINALS
PARENT, PARENT_TREE = children.PARENT, children.PARENT_TREE
FROZEN = {
    children.CONTRACT: {
        "bytes": 3919,
        "sha256": "08a7b71706a616542b65e138c448489ee2db1bd7ccf25467f16ed5db47392a87",
    },
    children.SELF: {
        "bytes": 9668,
        "sha256": "6fc66f98f1977bb2123824936f3ca1e977f44de605d8814a386c4bc3079a6d0e",
    },
    children.LEGACY_VALIDATOR: {
        "bytes": 6602,
        "sha256": "cedca080b95ebae613b30276c5ad055c376419eaa6d407e008ba03779c891068",
    },
    strict.CONTRACT: {
        "bytes": 5972,
        "sha256": "61f632e3f372e32f141071b0c48054aa870e7443b5f649b6dc78a3a5964ab911",
    },
}
CALLER_MODULES = {
    "trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs": {
        "bytes": 12613,
        "sha256": "e9ae8a0564a042399c1aa09029e5f6894764d7bcee4ed1f2184c4d2e2910fc17",
    },
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs": {
        "bytes": 3818,
        "sha256": "174c917d356b2f65986142d1260cd5be954c78ac12d7642ed32ba3a6d8fa52fc",
    },
}
SOURCES = tuple(sorted({
    SELF, CONTRACT, HERE + "__init__.py",
    *children.SOURCES, *PATHS, *ORIGINALS, *FROZEN, *CALLER_MODULES,
}))
need, identity, exact_json, pin = strict.need, strict.identity, strict.exact_json, strict.pin
arm_additions = children.arm_additions


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def git(root, *args):
    environment = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                       GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root, env=environment,
                          capture_output=True, check=True, timeout=30).stdout


def state(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_uid, value.st_gid, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)


def read_bound(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "canonical public577 source file required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and stat.S_IMODE(before.st_mode) in (0o644, 0o755)
         and 0 <= before.st_size <= 16 << 20,
         "bounded regular public577 source with its Git permission class required")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        need(state(os.fstat(fd)) == state(before), "source open identity differs")
        chunks = []
        remaining = before.st_size + 1
        while remaining:
            piece = os.read(fd, min(remaining, 1 << 20))
            if not piece:
                break
            chunks.append(piece)
            remaining -= len(piece)
        raw = b"".join(chunks)
        need(len(raw) == before.st_size
             and state(os.fstat(fd)) == state(before)
             and state(path.lstat()) == state(before),
             "source changed during complete read")
        return raw, state(before)
    finally:
        os.close(fd)


def canonical_root(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(),
         "canonical public577 source root required")
    forbidden = (
        "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_SHALLOW_FILE", "GIT_REPLACE_REF_BASE", "GIT_CONFIG_COUNT",
    )
    need(not any(name in os.environ for name in forbidden),
         "ambient Git redirection is not admitted")
    need(Path(__file__).resolve(strict=True) == root / SELF
         and Path(children.__file__).resolve(strict=True) == root / children.SELF
         and Path(strict.__file__).resolve(strict=True) == root / children.LEGACY_VALIDATOR,
         "executing public577/children/identity reader belongs to another root")
    return root


def document(root=ROOT):
    root = canonical_root(root)
    raw, _ = read_bound(root / CONTRACT)
    need(identity(raw)["sha256"] == CONTRACT_SHA256,
         "frozen public577 transition differs")
    value = exact_json(raw)
    need(isinstance(value, dict) and encoded(value) == raw and set(value) == {
        "schema", "predecessor_commit", "predecessor_tree",
        "public_origin_commit", "public_origin_tree", "required_file_mode",
        "historical_children_contract", "historical_children_reader",
        "historical_identity_reader", "files",
    }, "exact public577 transition fields required")
    need(value["schema"] == "trnm.worker-proc-public577-caller-transition.v1"
         and value["predecessor_commit"] == PREDECESSOR
         and value["predecessor_tree"] == PREDECESSOR_TREE
         and value["public_origin_commit"] == PUBLIC_ORIGIN
         and value["public_origin_tree"] == PUBLIC_ORIGIN_TREE
         and type(value["required_file_mode"]) is int
         and value["required_file_mode"] == 0o644,
         "public577 actual source origins or Git mode differ")
    need(isinstance(value["files"], dict) and tuple(value["files"]) == PATHS
         and [len(row["hunks"]) for row in value["files"].values()] == [1, 2, 9],
         "exact three-file public577 hunk roster required")
    for row in value["files"].values():
        strict.validate_row(row)
    for field, name in (
        ("historical_children_contract", children.CONTRACT),
        ("historical_children_reader", children.SELF),
        ("historical_identity_reader", children.LEGACY_VALIDATOR),
    ):
        need(value[field] == {"path": name, **FROZEN[name]},
             "a frozen history reader or contract was rebound")
    need(children.CONTRACT_SHA256 == FROZEN[children.CONTRACT]["sha256"]
         and strict.CONTRACT_SHA256 == FROZEN[strict.CONTRACT]["sha256"],
         "original children or identity contract constant differs")
    return value


def git_file(root, commit, path):
    need(commit in (PREDECESSOR, PUBLIC_ORIGIN)
         and path in (*PATHS, *FROZEN, *ORIGINALS, *CALLER_MODULES),
         "unreviewed Git source coordinate")
    line = git(root, "ls-tree", "-z", commit, "--", path)
    pieces = line.split(b"\0")
    need(len(pieces) == 2 and pieces[1] == b"",
         "exactly one genuine Git source entry required")
    metadata, name = pieces[0].split(b"\t", 1)
    fields = metadata.split()
    need(name == path.encode() and len(fields) == 3
         and fields[0] in (b"100644", b"100755") and fields[1] == b"blob",
         "genuine Git source mode or type differs")
    raw = git(root, "show", commit + ":" + path)
    return raw, int(fields[0], 8) & 0o7777


def git_context(root):
    index = Path(git(root, "rev-parse", "--git-path", "index").decode().strip())
    index = index if index.is_absolute() else root / index
    need(index.resolve(strict=True) == index, "canonical real index required")
    raw, stamp = read_bound(index)
    return {
        "head": git(root, "rev-parse", "HEAD"),
        "tree": git(root, "rev-parse", "HEAD^{tree}"),
        "stage": git(root, "ls-files", "-s", "-z"),
        "flags": git(root, "ls-files", "-v", "-z"),
        "refs": git(root, "for-each-ref", "--format=%(refname) %(objectname)"),
        "index_path": str(index),
        "index_raw": raw,
        "index_state": stamp,
    }


def require_unchanged(root, captured, context):
    need(all(read_bound(root / path) == before for path, before in captured.items()),
         "public577 source interval changed")
    need(git_context(root) == context, "public577 Git or raw-index interval changed")


@contextmanager
def children_view(root=ROOT):
    """Run unchanged children admission on exact genuine e2ebe caller bytes."""
    root = canonical_root(root)
    transition = document(root)
    context = git_context(root)
    for commit, expected_tree in (
        (PREDECESSOR, PREDECESSOR_TREE), (PUBLIC_ORIGIN, PUBLIC_ORIGIN_TREE),
    ):
        git(root, "merge-base", "--is-ancestor", commit, "HEAD")
        need(git(root, "rev-parse", commit + "^{tree}").decode().strip() == expected_tree,
             "actual public577 source-origin tree differs")
    names = tuple(sorted({*PATHS, *ORIGINALS, *FROZEN, *CALLER_MODULES,
                          SELF, CONTRACT, HERE + "__init__.py"}))
    captured = {name: read_bound(root / name) for name in names}
    for path, expected in FROZEN.items():
        raw, stamp = captured[path]
        need(identity(raw) == expected and stat.S_IMODE(stamp[2]) == 0o644,
             "frozen historical source differs: " + path)
        for commit in (PREDECESSOR, PUBLIC_ORIGIN):
            need(git_file(root, commit, path) == (raw, 0o644),
                 "historical reader differs from genuine source origin: " + path)
    for path, expected in CALLER_MODULES.items():
        raw, stamp = captured[path]
        need(identity(raw) == expected and stat.S_IMODE(stamp[2]) == 0o644
             and git_file(root, PUBLIC_ORIGIN, path) == (raw, 0o644),
             "actual added ordinary caller module differs: " + path)
    previous = {}
    for path, row in transition["files"].items():
        before, before_mode = git_file(root, PREDECESSOR, path)
        origin, origin_mode = git_file(root, PUBLIC_ORIGIN, path)
        raw, stamp = captured[path]
        need(before_mode == origin_mode == stat.S_IMODE(stamp[2]) == 0o644
             and identity(before) == row["prior"]
             and identity(origin) == row["current"] and origin == raw
             and strict.project(raw, row, reverse=True) == before
             and strict.project(before, row, reverse=False) == raw,
             "complete genuine public577 caller relation differs: " + path)
        previous[path] = before
    head = context["head"].decode().strip()
    objects = Path(git(root, "rev-parse", "--git-path", "objects").decode().strip())
    objects = (objects if objects.is_absolute() else root / objects).resolve(strict=True)
    shallow = Path(git(root, "rev-parse", "--git-path", "shallow").decode().strip())
    shallow = shallow if shallow.is_absolute() else root / shallow
    shallow_before = read_bound(shallow) if shallow.exists() else None
    error = None
    try:
        with tempfile.TemporaryDirectory(prefix="worker-public577-children-") as folder:
            view = Path(folder).resolve(strict=True)
            need(view != root and root not in view.parents and view not in root.parents,
                 "historical proof view must be outside the live source")
            git(view, "init", "-q", "-b", "feature/chain-hia-native")
            with (view / ".git/objects/info/alternates").open("x") as stream:
                stream.write(str(objects) + "\n")
            if shallow_before is not None:
                with (view / ".git/shallow").open("xb") as stream:
                    stream.write(shallow_before[0])
            git(view, "update-ref", "refs/heads/feature/chain-hia-native", head)
            for path, (raw, stamp) in captured.items():
                destination = view / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as stream:
                    stream.write(previous.get(path, raw))
                destination.chmod(stat.S_IMODE(stamp[2]))
            yield view
    except BaseException as exc:
        error = exc
        raise
    finally:
        try:
            require_unchanged(root, captured, context)
            need((read_bound(shallow) if shallow.exists() else None) == shallow_before,
                 "genuine shallow metadata changed")
        except BaseException as interval_error:
            if error is None:
                raise
            error.add_note("public577 final interval also failed: " + repr(interval_error))


def contract(root=ROOT):
    transition = document(root)
    with children_view(root) as view:
        historical = children.contract(view)
    need(all(row["prior"] == historical["children"]["files"][path]["current"]
             for path, row in transition["files"].items()),
         "public577 predecessor is not the exact children successor")
    return {"public577": transition, **historical}


def historical_chain(value):
    return {key: value[key] for key in ("children", "identity")}


def validate(value):
    need(isinstance(value, dict) and set(value) == {"public577", "children", "identity"},
         "exact public577/children/identity source chain required")
    need(identity(encoded(value["public577"]))["sha256"] == CONTRACT_SHA256,
         "frozen public577 caller transition changed")
    children.validate(historical_chain(value))
    need(all(row["prior"] == value["children"]["files"][path]["current"]
             for path, row in value["public577"]["files"].items()),
         "public577 and children source chains are disconnected")


def inverse(path, raw, value):
    validate(value)
    need(path in PATHS, "unreviewed public577 inverse path")
    intermediate = strict.project(raw, value["public577"]["files"][path], reverse=True)
    return children.inverse(path, intermediate, historical_chain(value))


def forward(path, raw, value):
    validate(value)
    need(path in PATHS, "unreviewed public577 forward path")
    intermediate = children.forward(path, raw, historical_chain(value))
    return strict.project(intermediate, value["public577"]["files"][path], reverse=False)


def proof(value):
    validate(value)
    return {
        "schema": "trnm.worker-proc-public577-source-chain.v1",
        "public_origin_commit": PUBLIC_ORIGIN,
        "public_origin_tree": PUBLIC_ORIGIN_TREE,
        "caller_predecessor_commit": PREDECESSOR,
        "caller_predecessor_tree": PREDECESSOR_TREE,
        "public577_contract": {"path": CONTRACT, **identity(encoded(value["public577"]))},
        "children_identity_proof": children.proof(historical_chain(value)),
        "inverse_order": [
            "public577-to-children", "children-to-identity", "identity-to-retained-owner",
        ],
        "original_history_readers_changed": False,
        "added_ordinary_caller_modules": CALLER_MODULES,
        "registry_admission_claimed": False,
        "arm_source_roster_admission_claimed": False,
        "native_qualification_claimed": False,
    }
