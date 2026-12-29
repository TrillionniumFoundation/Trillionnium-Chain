"""Compose the frozen children and identity inverses without changing either producer."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.worker_proc_source_v1 import source_history as legacy

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/worker_proc_children_source_v1/"
SELF = HERE + "source_history.py"
CONTRACT = HERE + "source-transition.json"
CONTRACT_SHA256 = "08a7b71706a616542b65e138c448489ee2db1bd7ccf25467f16ed5db47392a87"
ARM_ADDITIONS = HERE + "arm-source-additions.json"
ARM_ADDITIONS_SHA256 = "dbf59d1416a57a60cd271e97042460251da9ed553fddba5feb5a4816aa6ad961"
PREDECESSOR = "c27883a1f33f76c5dfde82d4743d051f853a0f67"
PREDECESSOR_TREE = "42bd9e0f56f2ca832bf68b1794f1e4f9a5a28e50"
LEGACY_VALIDATOR = "hia/platform/worker_proc_source_v1/source_history.py"
LEGACY_LOADED = Path(legacy.__file__).read_bytes()
PARENT, PARENT_TREE, PATHS, ORIGINALS = legacy.PARENT, legacy.PARENT_TREE, legacy.PATHS, legacy.ORIGINALS
SOURCES = (SELF, CONTRACT, ARM_ADDITIONS, HERE + "CONTRACT.md", LEGACY_VALIDATOR, legacy.CONTRACT,
           "hia/tests/test_worker_proc_children_source_history.py")
need, identity, exact_json, pin = legacy.need, legacy.identity, legacy.exact_json, legacy.pin


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def git(root, *args):
    environment = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                       GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root, env=environment,
                          capture_output=True, check=True, timeout=30).stdout


def predecessor_blob(root, path):
    need(path in (*PATHS, legacy.CONTRACT, LEGACY_VALIDATOR), "unreviewed children predecessor path")
    return git(root, "show", PREDECESSOR + ":" + path)


def document(root=ROOT):
    raw = checked.read_file(Path(root) / CONTRACT)
    need(identity(raw)["sha256"] == CONTRACT_SHA256, "frozen children transition differs")
    value = exact_json(raw)
    need(encoded(value) == raw and set(value) == {
        "schema", "predecessor_commit", "predecessor_tree", "historical_contract",
        "historical_validator", "files"}, "exact children transition fields required")
    need(value["schema"] == "trnm.worker-proc-children-source-transition.v1"
         and value["predecessor_commit"] == PREDECESSOR
         and value["predecessor_tree"] == PREDECESSOR_TREE,
         "reviewed children predecessor differs")
    need(tuple(value["files"]) == PATHS
         and [len(row["hunks"]) for row in value["files"].values()] == [1, 2, 4],
         "exact three-file children hunk roster required")
    for row in value["files"].values():
        legacy.validate_row(row)
    for field, path in (("historical_contract", legacy.CONTRACT),
                        ("historical_validator", LEGACY_VALIDATOR)):
        row = value[field]
        need(isinstance(row, dict) and set(row) == {"path", "bytes", "sha256"}
             and row["path"] == path, "exact unchanged historical input required")
        pin({key: row[key] for key in ("bytes", "sha256")})
    need(value["historical_contract"]["sha256"] == legacy.CONTRACT_SHA256,
         "original identity contract was rebound")
    return value


@contextmanager
def identity_view(root=ROOT):
    """Give the unchanged v1 validator actual c278 bytes in an owned temporary view."""
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root,
         "canonical children source root required")
    transition = document(root)
    git(root, "merge-base", "--is-ancestor", PREDECESSOR, "HEAD")
    need(git(root, "rev-parse", PREDECESSOR + "^{tree}").decode().strip() == PREDECESSOR_TREE,
         "actual children predecessor tree differs")
    names = (*PATHS, *ORIGINALS, legacy.CONTRACT, LEGACY_VALIDATOR, CONTRACT)
    captured = {name: (checked.read_file(root / name), stat.S_IMODE((root / name).stat().st_mode))
                for name in names}
    need(captured[LEGACY_VALIDATOR][0] == LEGACY_LOADED,
         "executing historical validator differs from the frozen source")
    for field in ("historical_contract", "historical_validator"):
        row = transition[field]
        expected = {key: row[key] for key in ("bytes", "sha256")}
        need(identity(captured[row["path"]][0]) == expected
             and predecessor_blob(root, row["path"]) == captured[row["path"]][0],
             "unchanged historical source differs from c278 Git bytes")
    previous = {}
    for path, row in transition["files"].items():
        before = predecessor_blob(root, path)
        raw, mode = captured[path]
        need(mode == 0o644, "reviewed children owner mode differs")
        need(identity(before) == row["prior"]
             and legacy.project(raw, row, reverse=True) == before
             and legacy.project(before, row, reverse=False) == raw,
             "exact children source round trip differs: " + path)
        previous[path] = before
    head = git(root, "rev-parse", "HEAD").decode().strip()
    objects = Path(git(root, "rev-parse", "--git-path", "objects").decode().strip())
    objects = (objects if objects.is_absolute() else root / objects).resolve(strict=True)
    shallow = Path(git(root, "rev-parse", "--git-path", "shallow").decode().strip())
    shallow = shallow if shallow.is_absolute() else root / shallow
    with tempfile.TemporaryDirectory(prefix="worker-proc-children-history-") as folder:
        view = Path(folder).resolve()
        git(view, "init", "-q", "-b", "feature/chain-hia-native")
        (view / ".git/objects/info/alternates").write_text(str(objects) + "\n")
        if shallow.exists():
            (view / ".git/shallow").write_bytes(checked.read_file(shallow))
        git(view, "update-ref", "refs/heads/feature/chain-hia-native", head)
        for path, (raw, mode) in captured.items():
            destination = view / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(previous.get(path, raw))
            destination.chmod(mode)
        yield view
        need(all((checked.read_file(root / path), stat.S_IMODE((root / path).stat().st_mode)) == state
                 for path, state in captured.items())
             and git(root, "rev-parse", "HEAD").decode().strip() == head,
             "physical children source interval changed during historical validation")


def contract(root=ROOT):
    transition = document(root)
    with identity_view(root) as view:
        historical = legacy.contract(view)
    need(all(row["prior"] == historical["files"][path]["current"]
             for path, row in transition["files"].items()),
         "children predecessor is not the exact original identity successor")
    return {"children": transition, "identity": historical}


def validate(value):
    need(isinstance(value, dict) and set(value) == {"children", "identity"},
         "exact two-stage owner transition required")
    need(identity(encoded(value["children"]))["sha256"] == CONTRACT_SHA256
         and identity(encoded(value["identity"]))["sha256"] == legacy.CONTRACT_SHA256,
         "frozen owner transition chain differs")


def inverse(path, raw, value):
    validate(value)
    need(path in PATHS, "unreviewed children inverse path")
    intermediate = legacy.project(raw, value["children"]["files"][path], reverse=True)
    return legacy.inverse(path, intermediate, value["identity"])


def forward(path, raw, value):
    validate(value)
    need(path in PATHS, "unreviewed children forward path")
    intermediate = legacy.project(raw, value["identity"]["files"][path], reverse=False)
    return legacy.project(intermediate, value["children"]["files"][path], reverse=False)


def proof(value):
    validate(value)
    return {
        "schema": "trnm.worker-proc-children-source-chain.v1",
        "children_predecessor_commit": PREDECESSOR,
        "children_predecessor_tree": PREDECESSOR_TREE,
        "historical_source_parent_commit": PARENT,
        "historical_source_parent_tree": PARENT_TREE,
        "children_contract": {"path": CONTRACT, **identity(encoded(value["children"]))},
        "identity_contract": value["children"]["historical_contract"],
        "identity_validator": value["children"]["historical_validator"],
        "inverse_order": ["children-to-identity", "identity-to-retained-owner"],
        "original_identity_contract_changed": False,
        "historical_results_used_as_current_qualification": False,
    }


def arm_additions(root, historical_rosters):
    raw = checked.read_file(Path(root) / ARM_ADDITIONS)
    need(identity(raw)["sha256"] == ARM_ADDITIONS_SHA256,
         "frozen ARM children source additions differ")
    value = exact_json(raw)
    need(encoded(value) == raw and set(value) == {"schema", "historical_rosters", "additions"}
         and value["schema"] == "trnm.worker-proc-children-arm-source-additions.v1"
         and value["historical_rosters"] == historical_rosters
         and set(value["additions"]) == set(historical_rosters),
         "unchanged independent ARM source rosters required")
    for names in value["additions"].values():
        need(isinstance(names, list) and names and names == sorted(set(names))
             and all(checked.relative(path) == path for path in names),
             "exact finite ARM children source-name additions required")
    return value["additions"]
