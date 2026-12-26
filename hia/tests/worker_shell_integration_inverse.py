"""Exact current leaf-selection inverse before the retained shell proof chain."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READER = "hia/tests/worker_shell_integration_inverse.py"
CONTRACT = "hia/tests/worker_shell_integration_inverse.json"
CONTRACT_SHA256 = "53d62a04a81f3fd9e82253c45a50b664564913bd51def9b8fc4e99b523daab4f"
PREDECESSOR = "1851ea0373889c0b6d3ef2705f13ef6b23a44986"
SOURCES = (
    "hia/platform/worker_decisions/qualify.py",
    "hia/platform/worker_decisions/static_build.py",
    "hia/tests/test_worker_shell_program.py",
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
)
_LOADED_SOURCE = Path(__file__).read_bytes()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def regular(root, name):
    path = Path(root) / name
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "missing or aliased Worker integration source: " + name)
    return path.read_bytes()


def contract(root=ROOT):
    raw = regular(root, CONTRACT)
    require(sha256(raw).hexdigest() == CONTRACT_SHA256,
            "Worker integration inverse contract differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.worker-shell-leaf-integration-inverse.v1"
            and value["predecessor_commit"] == PREDECESSOR
            and tuple(sorted(value["sources"])) == SOURCES,
            "Worker integration inverse source roster differs")
    return value


def inverse(name, raw):
    require(name in SOURCES, "unknown Worker integration source")
    row = contract()["sources"][name]
    require(identity(raw) == row["current"], "active Worker integration source differs: " + name)
    for patch in row["inverse"]:
        current, previous = patch["current"].encode(), patch["previous"].encode()
        require(current and raw.count(current) == 1,
                "Worker integration inverse region is missing or ambiguous: " + name)
        raw = raw.replace(current, previous, 1)
    require(identity(raw) == row["previous"],
            "complete prior Worker integration source differs: " + name)
    return raw


def capture(root=ROOT):
    value = contract(root)
    live = {name: regular(root, name)
            for name in (*SOURCES, *value["support"], READER, CONTRACT)}
    require(live[READER] == _LOADED_SOURCE, "executing Worker integration inverse differs")
    for name, expected in value["support"].items():
        require(identity(live[name]) == expected, "Worker integration support differs: " + name)
    for name in SOURCES:
        inverse(name, live[name])
    return live
