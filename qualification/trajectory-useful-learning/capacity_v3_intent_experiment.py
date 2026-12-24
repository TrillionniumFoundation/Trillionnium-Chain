"""Process crash, split-history and cost controls on fresh disposable native logs."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import capacity_v3 as history
import capacity_v3_finite as finite
from capacity_v3_intent import NS, PROTOCOL
from capacity_v3_owner import _request
from capacity_v3_owner_experiment import (
    NativeRefusal, child, connect, finish, fresh, operation, refused,
)
from checkpoint_transport import canonical, decode, decode_checkpoint
from test_capacity_v3 import reserve
from test_capacity_v3_finite import fixture, opened
import useful_learning_gate as gate


HERE = Path(__file__).resolve().parent
STAGES = (("before-intent", 83, "new"), ("after-intent", 84, "original-retried"),
          ("exit-before-export", 81, "target-verified"), ("exit-after-export", 82, "target-verified"),
          ("after-confirm", 85, "already-confirmed"))


def broker(binary, base, request, stage="normal", exit_code=0):
    run = subprocess.run([sys.executable, "-B", HERE / "capacity_v3_intent.py", binary, base, stage],
                         input=canonical(request), capture_output=True, timeout=30)
    gate.require(run.returncode == exit_code,
                 f"{stage} expected {exit_code} got {run.returncode} {run.stdout[:300]} {run.stderr[:500]}")
    if exit_code not in (0, 2):
        gate.require(run.stdout == b"", "crash acknowledged a request")
        return None
    reply = decode(run.stdout)
    gate.require(("refused" in reply) == (exit_code == 2), "response shape")
    return reply


@contextmanager
def reservation_fixture(binary):
    with fresh(binary) as (base, owner):
        broker(binary, base, {}, "enroll")
        opened_reply = broker(binary, base, _request(operation(0), None, opened(), None))
        head = opened_reply["receipt"]["current_checkpoint"]
        request = _request(operation(1), head, reserve(), None)
        alternate = _request(operation(1), head, reserve(2), None)
        yield base, owner, request, alternate


def progress(base, owner):
    return dict(native_log_bytes=owner.client.log.stat().st_size, exports=owner.client.count(),
                intents=len(list((base / "witness").glob("*.intent"))),
                confirmed=len(list((base / "witness").glob("*.confirm"))) - 1)


def failures(binary):
    results = {}
    for stage, code, expected in STAGES:
        with reservation_fixture(binary) as (base, owner, request, alternate):
            broker(binary, base, request, stage, code)
            before = progress(base, owner)
            if stage == "exit-before-export":
                with refused(NativeRefusal):
                    owner.status()
            rejected = []
            if stage != "before-intent":
                for invalid in (dict(request, request_id=operation(99)), alternate):
                    refusal = broker(binary, base, invalid, exit_code=2)
                    rejected.append(refusal["refused"])
                gate.require(progress(base, owner) == before, "rejected request mutated progress")
            recovered = broker(binary, base, request)
            repeated = broker(binary, base, request)
            gate.require(recovered["route"] == expected and repeated["route"] == "already-confirmed",
                         "recovery branch")
            gate.require(recovered["receipt"] == repeated["receipt"], "unstable receipt")
            after = progress(base, owner)
            spend = owner.status()["report"]["spent_attempts"]
            gate.require(spend == 1 and after["confirmed"] == after["exports"] == after["intents"] == 2,
                         "duplicated or missing commitment")
            results[stage] = dict(exit=code, before=before, after=after, recovery=expected,
                                  rejected_alternatives=rejected, spent_attempts=spend,
                                  recovery_native_calls=recovered["native_calls"])
    # No intent was accepted, so there is nothing to bind an alternate proposal.
    with reservation_fixture(binary) as (base, owner, request, alternate):
        broker(binary, base, request, "before-intent", 83)
        other = broker(binary, base, alternate)
        gate.require(other["route"] == "new" and owner.client.count() == 2, "before-intent control")
        results["before-intent"]["alternate_if_first_to_register"] = "accepted"
    return results


def concurrent_retries(binary):
    with reservation_fixture(binary) as (base, owner, request, _):
        broker(binary, base, request, "exit-before-export", 81)
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(broker, binary, base, request) for _ in range(2)]
            replies = [job.result() for job in jobs]
        routes = sorted(r["route"] for r in replies)
        gate.require(routes == ["already-confirmed", "target-verified"]
                     and replies[0]["receipt"] == replies[1]["receipt"], "concurrent retry")
        state = progress(base, owner)
        gate.require(state["confirmed"] == state["exports"] == state["intents"] == 2,
                     "concurrent history fork")
        return dict(routes=routes, final=state)


def save(base, names):
    for name in names:
        shutil.copytree(base / name, base / ("before-" + name))


def restore(base, names):
    for name in names:
        (base / name).rename(base / ("after-" + name))
        (base / ("before-" + name)).rename(base / name)


def conflicts(binary):
    result = {}
    with reservation_fixture(binary) as (base, owner, request, alternate):
        # Bypass the witness in a controlled counterexample and keep the ordinary
        # export stale. Neither independently allowed full journal matches.
        save(base, ("custody",))
        broker(binary, base, request, "after-intent", 84)
        owner.apply(operation(1), alternate["expected"], reserve(2))
        restore(base, ("custody",))
        refusal = broker(binary, base, request, exit_code=2)
        gate.require(refusal["refused"] == "NativeRefusal", "fork not checked against native history")
        result["unregistered_same_height_fork"] = refusal["refused"]
    with reservation_fixture(binary) as (base, owner, request, _):
        broker(binary, base, request, "exit-before-export", 81)
        item = decode((base / "witness" / "2.intent").read_bytes())
        cp = decode_checkpoint(bytes.fromhex(item["target"]), owner.scope, owner.profile)
        (base / "objects" / (cp.event_root + ".json")).unlink()
        refused_read = broker(binary, base, request, exit_code=2)
        gate.require(refused_read["refused"] == "FileNotFoundError" and owner.client.count() == 1,
                     "missing object promoted")
        result["target_missing_event"] = refused_read["refused"]
    with reservation_fixture(binary) as (base, owner, request, _):
        save(base, ("native",))
        broker(binary, base, request, "exit-after-export", 82)
        restore(base, ("native",))
        stale = broker(binary, base, request, exit_code=2)
        gate.require("newer export" in stale["detail"], "newer export ignored")
        result["new_export_older_native"] = stale["refused"]
    with reservation_fixture(binary) as (base, owner, request, _):
        # Reproduce the previous experiment's unregistered unknown, without
        # inventing a new intent after the fact.
        finish(child(binary, base, "exit-before-export", request["expected"]), 81)
        refused_read = broker(binary, base, request, exit_code=2)
        gate.require(refused_read["refused"] == "NativeRefusal", "legacy unknown promoted")
        result["legacy_unknown_without_intent"] = refused_read["refused"]
    with reservation_fixture(binary) as (base, owner, request, _):
        save(base, ("native", "objects", "custody"))
        broker(binary, base, request, "exit-before-export", 81)
        prepared = decode((base / "witness" / "2.intent").read_bytes())
        restore(base, ("native", "objects", "custody"))
        retry = broker(binary, base, request)
        target = decode_checkpoint(bytes.fromhex(prepared["target"]), owner.scope, owner.profile)
        gate.require(retry["route"] == "original-retried" and
                     retry["receipt"]["operation_checkpoint"] == target.head,
                     "reconstructed target differs")
        result["unconfirmed_rollback"] = dict(route=retry["route"], same_target=True,
                                               actual_previous_cas_identifiable=False)
    return result


def rollback(binary):
    results = {}
    for label, names in [("ordinary_and_native", ("native", "objects", "custody")),
                          ("witness", ("witness",)),
                          ("all_three", ("native", "objects", "custody", "witness"))]:
        with reservation_fixture(binary) as (base, owner, request, alternate):
            save(base, names)
            accepted = broker(binary, base, request)
            original = accepted["receipt"]["current_checkpoint"]
            restore(base, names)
            if label == "all_three":
                # The original open descriptor still detects directory replacement.
                # A genuinely cold reader has no such process-local evidence.
                with refused(ValueError, "object directory identity changed"):
                    owner.status()
                with connect(binary, base) as cold:
                    prior = cold.status()["report"]["spent_attempts"]
                other = broker(binary, base, alternate)
                gate.require(prior == 0 and other["receipt"]["current_checkpoint"] != original,
                             "whole-system rollback counterexample")
                results[label] = dict(warm_reader_refused=True, reused_id_allowed=True,
                                      prior_spend_after_rollback=prior,
                                      different_candidate_accepted=True)
            else:
                denial = broker(binary, base, alternate, exit_code=2)
                recovery = broker(binary, base, request, exit_code=2)
                results[label] = dict(alternative=denial["refused"], original=recovery["refused"])
    # Distinguish losing the only copy of an as-yet unexecuted intention from
    # losing a confirmed record whose newer export is still held elsewhere.
    with reservation_fixture(binary) as (base, owner, request, alternate):
        save(base, ("witness",))
        broker(binary, base, request, "after-intent", 84)
        broker(binary, base, alternate, "ordinary-baseline", 2)
        restore(base, ("witness",))
        reply = broker(binary, base, alternate)
        gate.require(reply["route"] == "new", "lost intention control")
        results["only_unexecuted_intent_lost"] = dict(different_candidate_accepted=True)
    return results


def size(directory):
    return sum(f.stat().st_size for f in directory.iterdir() if f.is_file())


def one_cost(binary, witnessed):
    frozen, batch, _ = fixture()
    events = frozen + (finite.Observe(batch[:16]), finite.Observe(batch[16:]),
                       history.Stop(), history.Close())
    with fresh(binary) as (base, owner):
        if witnessed:
            broker(binary, base, {}, "enroll")
        raw_sizes = {name: size(base / name) for name in ("objects", "native", "custody")}
        head = None
        calls = copied = 0
        start = time.perf_counter_ns()
        for i, event in enumerate(events):
            reply = broker(binary, base, _request(operation(i), head, event, None),
                           "normal" if witnessed else "ordinary-baseline")
            calls += reply["native_calls"]
            copied += reply["copied_bytes"]
            head = reply["receipt"]["current_checkpoint"]
        ns = time.perf_counter_ns() - start
        gate.require(owner.client.count() == 7 and owner.status()["checkpoint"] == head, "cost history")
        delta = {name: size(base / name) - old for name, old in raw_sizes.items()}
        if witnessed:
            delta["witness"] = size(base / "witness") - (base / "witness" / "0.confirm").stat().st_size
        return dict(processes=7, native_calls=calls, scratch_copied_bytes=copied,
                    retained_logical_bytes=delta, final_checkpoint=head), ns


def costs(binary):
    samples = {"ordinary": [], "witnessed": []}
    data = {}
    for i in range(3):
        for witnessed in ((False, True) if i % 2 == 0 else (True, False)):
            key = "witnessed" if witnessed else "ordinary"
            row, elapsed = one_cost(binary, witnessed)
            gate.require(row == data.setdefault(key, row), "unstable logical costs")
            samples[key].append(elapsed)
    gate.require(data["ordinary"]["final_checkpoint"] == data["witnessed"]["final_checkpoint"],
                 "witness changed native target")
    for key, ns in samples.items():
        data[key].update(elapsed_ns=ns, median_ns=sorted(ns)[1], range_ns=[min(ns), max(ns)])
    return data


def run(binary):
    return dict(schema=NS + "/process-results", protocol=PROTOCOL,
                source_sha256={name: sha256((HERE / name).read_bytes()).hexdigest()
                               for name in ("capacity_v3_intent.py", "capacity_v3_intent_experiment.py",
                                            "capacity_v3_owner_probe.rs", "capacity_v3_owner.py")},
                failures=failures(binary), concurrent=concurrent_retries(binary),
                conflicts=conflicts(binary), rollback=rollback(binary), costs=costs(binary),
                independent_custody_verified=False, production_activation=False,
                credit_authorized=False, reward_authorized=False, consensus_work_admitted=False)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("supply the unchanged compiled V3F native probe")
    print(json.dumps(run(Path(sys.argv[1]).resolve(strict=True)), sort_keys=True, indent=2))
