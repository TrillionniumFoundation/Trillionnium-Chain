"""Execute unchanged v6 readers in an exact, independently owned prior view."""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from hia.platform.worker_clock_aarch64_v1 import static_build as support
from hia.platform.worker_registry_current_v1 import source_history as registry

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/worker_decisions_aarch64_v2/"
CONTRACT = HERE + "source_history.json"
READER = "hia/platform/worker_registry_current_v1/arm_history.py"
CONTRACT_SHA256 = "ddd346a0422e142764d3aef28201e3a0da1721f460e52997c9a90731a25200a4"
PREDECESSOR = "fb533828c6ea15e9711baea9df7b2a43748490c7"
LOADED = Path(__file__).read_bytes()
need, read, identity, put = support.need, support.read, support.identity, support.put


def contract(root=ROOT):
    raw = read(Path(root) / CONTRACT)[0]
    need(identity(raw)["sha256"] == CONTRACT_SHA256, "ARM successor history contract differs")
    value = json.loads(raw)
    need(value["schema"] == "trnm.worker-arm-integration-current-source.v1"
         and value["predecessor_commit"] == PREDECESSOR,
         "ARM successor predecessor identity differs")
    roster = value["source_roster"]
    need(roster == sorted(set(roster)) and len(roster) == 469,
         "complete retained v6 source roster differs")
    need(set(value["sources"]) == {
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs"},
        "ARM successor source inverse roster differs")
    return value


def inverse(name, raw, value=None):
    value = contract() if value is None else value
    need(name in value["sources"], "unknown ARM integration inverse")
    row = value["sources"][name]
    need(identity(raw) == row["current"], "exact current ARM caller required: " + name)
    recovered = raw
    for patch in row["inverse"]:
        current, previous = patch["current"].encode(), patch["previous"].encode()
        need(current and previous and recovered.count(current) == 1,
             "unique complete ARM inverse span required: " + name)
        recovered = recovered.replace(current, previous, 1)
    need(identity(recovered) == row["previous"], "complete retained x64 caller differs: " + name)
    restored = recovered
    for patch in reversed(row["inverse"]):
        current, previous = patch["current"].encode(), patch["previous"].encode()
        need(restored.count(previous) == 1, "unique ARM forward span required: " + name)
        restored = restored.replace(previous, current, 1)
    need(restored == raw, "complete ARM caller inverse/forward roundtrip differs: " + name)
    return recovered


def current_sources(root, original):
    root = Path(root)
    need(root == ROOT and root.resolve() == root and original.ROOT == root,
         "current ARM history must use its own canonical checkout")
    need(Path(original.__file__).resolve()
         == root / "hia/platform/worker_profiles_successor_v6/decisions_producer.py",
         "unchanged retained v6 producer origin required")
    value = contract(root)
    need([list(row) for row in original.ENTRIES] == value["original_entries"]
         and len(original.ENTRIES) == 30, "exact original thirty decisions required")
    roster = value["source_roster"]
    for number in range(2, 7):
        directory = "hia/platform/worker_profiles_successor_v" + str(number) + "/"
        observed = {p.relative_to(root).as_posix() for p in (root / directory).rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts}
        need(observed == {name for name in roster if name.startswith(directory)},
             "complete retained source directory differs: " + directory)
    component = json.loads(read(root / "hia/components.json")[0])
    paths = set(roster) | {CONTRACT, READER} | set(registry.SOURCES)
    leaf_contract = json.loads(read(root / "hia/tests/worker_shell_integration_inverse.json")[0])
    paths.update(leaf_contract["sources"])
    paths.update(leaf_contract["support"])
    paths.update("hia/tests/worker_journal_original_v" + str(number) + ".py"
                 for number in range(2, 8))
    for name, includes in component["includes"].items():
        paths.add("hia/" + name)
        paths.update("hia/" + row["source"] for row in includes)
    paths, imported = registry.python_inputs(root, paths)
    captured = {name: read(root / name) for name in sorted(paths)}
    need(all(captured[name][0] == raw for name, raw in imported.items()),
         "current registry import source changed during capture")
    need(captured[READER][0] == LOADED, "executing ARM source-history reader differs")
    registry_guard = registry.verify_retained(root, captured, value, kind="arm")
    previous = {name: inverse(name, captured[name][0], value) for name in value["sources"]}
    package = importlib.import_module("hepta")
    compiler = Path(package.__file__).resolve().parents[1]
    script = ("import json\nfrom hia.platform.worker_profiles_successor_v6.decisions_producer "
              "import source_map\nprint(json.dumps(source_map(),sort_keys=True))\n")
    with tempfile.TemporaryDirectory(prefix="trnm-worker-arm-history-") as temporary:
        fixture = Path(temporary)
        for name, (raw, pin) in captured.items():
            put(fixture / name, previous.get(name, raw), pin["mode"])
        environment = dict(os.environ, PYTHONPATH=str(compiler), PYTHONDONTWRITEBYTECODE="1")
        completed = subprocess.run([sys.executable, "-B", "-c", script], cwd=fixture,
                                   env=environment, capture_output=True, timeout=180)
        need(completed.returncode == 0,
             "unchanged original v6 history reader refused the exact private view: "
             + completed.stderr.decode(errors="replace"))
        retained = json.loads(completed.stdout)
        expected = {name: identity(previous.get(name, captured[name][0])) for name in roster}
        need(retained == expected, "complete unchanged v6 reader source map differs")
        need(all(read(fixture / name) == (previous.get(name, raw),
                 {**pin, **identity(previous.get(name, raw))})
                 for name, (raw, pin) in captured.items()),
             "private historical view changed while executing original readers")
    need(all(read(root / name) == item for name, item in captured.items()),
         "current ARM inputs changed during original reader execution")
    proof = {
        "schema": "trnm.worker-arm-successor-source-history.v1",
        "predecessor_commit": PREDECESSOR, "contract_sha256": CONTRACT_SHA256,
        "retained_source_count": len(retained), "physical_source_count": len(captured),
        "source_inverses": value["sources"],
        "original_v6_reader": value["retained_hia_inputs"][
            "hia/platform/worker_profiles_successor_v6/decisions_producer.py"],
        "original_reader_stdout": identity(completed.stdout),
        "original_reader_stderr": identity(completed.stderr),
        "original_reader_returncode": completed.returncode,
        "retained_map": retained,
        "complete_current_to_retained_to_original_source_inverses": True,
        "current_source_map_uses_physical_inputs": True,
        "global_Path_methods_changed": False, "reader_functions_replaced": False,
        "historical_reader_assertions_changed": False,
        "historical_result_is_current_qualification": False,
        "current_registry_binding": registry.binding({name: identity(raw) for name, (raw, _) in captured.items()}),
        "current_registry_actual_original_guard": registry_guard,
    }
    return {name: identity(raw) for name, (raw, _) in captured.items()}, proof
