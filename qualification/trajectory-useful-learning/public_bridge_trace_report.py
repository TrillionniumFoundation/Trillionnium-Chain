"""Summarize complete local process logs, retaining failures and selected timelines."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from public_bridge_candidate import HERE, manifest
from public_bridge_chain import CELL, source_files
from public_bridge_chain_report import suite
from public_bridge_trace_run import FIXTURES, ORDERS, PARTIAL, schedule
from public_bridge_verify import require


def read_trial(text, name):
    prefix = "cell::bep52_storage::peer::tests::window::parallel_controls::"
    require(text.count(f"test {prefix}{name} ... ") == 1, "wrong fixture")
    result = re.findall(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; "
                        r"0 ignored; 0 measured; 1023 filtered out;", text, flags=re.M)
    require(result in ([("ok", "1", "0")], [("FAILED", "0", "1")]), "incomplete test")
    passed = result[0][0] == "ok"
    rows = re.findall(r"CELL_OBS (\d+) (\d+) (\w+) (\d+) (\d+)$", text, flags=re.M)
    require(0 < len(rows) == text.count("CELL_OBS ") < 2048, "missing or truncated events")
    events = [(int(t), int(peer), phase, int(rx), int(tx)) for t, peer, phase, rx, tx in rows]
    times = [row[0] for row in events]
    require(times == sorted(times) and times[0] == 0, "observation order")
    roles = {0, 2} if name == PARTIAL else {0, 1}
    require(Counter(row[1] for row in events if row[2] == "connect") == Counter(roles)
            and all(row[1] in roles for row in events), "unexpected peers")
    counts = Counter(row[2] for row in events)
    require(counts["client_return"] == 1 and counts["stored"] <= 2
            and counts["server_cancels"] <= 2 and counts["server_partial_sent"] <= 1,
            "invalid completion or fault counts")
    kinds = re.findall(r"kind: (\w+)", text)
    require(not passed or not kinds, "successful test with IO error")
    reason = None if passed else "+".join(kinds) or "other_failure"
    if name == PARTIAL:
        phases = [row[2] for row in events if row[1] == 0]
        reached = (counts["stored"] == 2 and counts["server_partial_sent"] == 1
                   and "active_failure" in phases
                   and phases.index("server_partial_sent") < phases.index("active_failure"))
    else:
        triggered = {row[1] for row in events if row[2] == "server_cancels"}
        reached = triggered == {0, 1} and not counts["stored"]
    return passed, reached, reason, events


def panel(root, directory, examples=False):
    path = root / directory
    expected = {name for _, name, _, _ in schedule()}
    require({p.name for p in path.iterdir()} == expected, "incomplete or extra logs")
    result = {}
    for name in FIXTURES:
        counts = Counter()
        failures = Counter()
        passed_by_order = dict.fromkeys(ORDERS, 0)
        for order in ORDERS:
            for i in range(1, 13):
                text = (path / f"{order}-{i}-{name}.log").read_text()
                passed, reached, error, events = read_trial(text, name)
                c = Counter(row[2] for row in events)
                passed_by_order[order] += int(passed)
                counts["fixture_completed"] += int(passed and reached)
                counts["pass_without_all_fault_events"] += int(passed and not reached)
                counts["client_return_before_some_handshake"] += int(
                    any(row[0] > next(r[0] for r in events if r[2] == "client_return")
                        and row[2] == "before_handshake" for row in events))
                if not passed:
                    failures[error] += 1
                    counts["fail_with_two_stored"] += int(c["stored"] == 2)
                    counts["fail_both_setup"] += int(c["setup_failure"] == 2)
                    if name == PARTIAL:
                        counts["fail_no_partial"] += int(c["server_partial_sent"] == 0)
                    else:
                        counts["fail_one_cancel"] += int(c["server_cancels"] == 1)
                if examples and i == 1 and order == ("first_late" if name == PARTIAL else "second_late"):
                    result[order + "_1"] = [r for r in events if r[2] in {
                        "accepted", "before_handshake", "ready", "server_partial_sent",
                        "stored", "active_failure", "server_cancels", "client_return"}]
        result[name] = dict(tests=36, passed=sum(passed_by_order.values()), **counts,
                            passed_by_order=passed_by_order, failure_types=failures)
    return result


def changes(base, folder, traced, sync=True):
    original = source_files(base / "trillionnium")
    candidate = source_files(folder / "trillionnium")
    prefix = CELL.removeprefix("trillionnium/")
    peer = prefix + "/bep52_storage/peer/"
    files = {name: data for name, data in candidate.items() if original.get(name) != data}
    allowed = {peer + "tests/window/parallel_controls.rs", peer + "tests.rs"}
    if traced:
        allowed.update({prefix + ".rs", prefix + "/bridge_trace.rs", peer + "parallel.rs",
                        peer + "parallel/setup.rs", peer + "tests/window.rs"})
    if not sync:
        allowed.remove(peer + "tests.rs")
    require(original.keys() <= candidate.keys() and set(files) == allowed, "unexpected changes")
    return manifest(files)


def summarize(base, original, candidate, clean):
    data = {}
    for label, root in (("observed_original", original), ("observed_sync", candidate)):
        data[label] = dict(probe=panel(root, "probe", True), paired=panel(root, "paired"),
                           changed=changes(base, root, True, root == candidate))
    prior = json.loads((HERE / "public_bridge_chain_tests.json").read_bytes())["196"]
    results = {tag: suite(clean / f"da-{tag}.log", 1024) for tag in ("sync", "hardlink")}
    for result in results.values():
        require(result["test_names"] == prior["test_names"], "test inventory drift")
    require(not (clean / "fmt.log").read_bytes(), "clean format")
    check = (clean / "clippy.log").read_text()
    require("Finished" in check and "error" not in check, "clean Clippy")
    data["unobserved_sync"] = dict(suites=results, changed=changes(base, clean, False))
    data["event_columns"] = ["elapsed_ns", "peer_ordinal", "event", "received_bytes", "sent_bytes"]
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("base", "original", "candidate", "clean"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.base, args.original, args.candidate, args.clean),
                     indent=2, sort_keys=True))
