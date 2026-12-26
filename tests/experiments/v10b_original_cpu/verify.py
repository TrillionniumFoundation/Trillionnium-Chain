"""Reconcile source steps, named test exits, owner CPU charge and stored credit."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zlib
import collect

HERE = Path(__file__).resolve().parent
NAMES = [
    "store::detached_admission::tests::admitted_custom_genesis_over_eight_mib_keeps_original_held_schedule_and_cpu_owner",
    "store::detached_admission::tests::authenticated_large_parent_original_schedule_supplementary_denominator",
    "ingress::public_v2::tests::public_loop_exit_records_lifetime_before_internal_stop",
    "ingress::public_v2::tests::public_loop_exit_records_external_stop_after_signed_read",
]
need = collect.need
BURST = 2_000_000_000


def dispatch(diag, stages, parity):
    auth = diag["authenticated_backend"]
    need(diag["schema"] == "native-large-parent-original-dispatch-diagnostic-v1" and
         stages["schema"] == "native-large-parent-arithmetic-stages-v1" and
         parity["schema"] == "native-large-parent-schedule-parity-v1", "kind")
    need(type(auth) is bool and auth == stages["authenticated_backend"] ==
         parity["authenticated_backend"], "backend")
    need(diag["complete_key_utf8_and_canonical_value_bytes"] ==
         parity["complete_key_utf8_and_canonical_value_bytes"] == 8625548 and
         diag["observed_held_capacity_lower_bound_bytes"] ==
         parity["early_capacity_observed_lower_bound_bytes"] == 8391103 > 8 * 2**20, "fixture")
    need(parity["native_result"] == diag["original_dispatch_result"] ==
         diag["original_native_result"] == {"Ok":"ok"}, "native outcome")
    need(all(parity[key] is False for key in ("host_qualified","budget_depletion_demonstrated",
                                             "all_honest_service_qualified")), "scope")
    receipt = parity["original_cpu_receipt"]
    need(not receipt["accounting_unavailable"] and not receipt["live_refused"], "meter")
    need(all(receipt[k] == 2 for k in ("finished_workers","started_workers","known_workers",
                                      "spawned_workers")), "workers")
    total = receipt["total_cpu_ns"]
    need(0 < total == receipt["owner_cpu_ns"] + receipt["scoped_worker_cpu_ns"] ==
         receipt["live_paid_cpu_ns"] + receipt["residual_cpu_ns"], "CPU identity")
    for label, spent in (("before", 0), ("after", total)):
        budget = diag["cpu_budget_" + label]
        ledger = diag["actual_cpu_flow_" + label]
        need((budget["burst_ns"], budget["refill_ns_per_second"], budget["start_reserve_ns"],
              budget["worker_limit"]) == (BURST,250_000_000,100_000_000,2), "policy")
        need(not budget["accounting_unavailable"] and ledger["balance_identity_verified"] is True,
             "meter")
        need(budget["in_flight"] == ledger["live_owners"] == ledger["booked_reservation_ns"] ==
             ledger["settlement_discard_ns"] == ledger["unsettled_known_live_cpu_ns"] == 0,
             "settled")
        need(ledger["initial_credit_ns"] == BURST and
             ledger["settled_full_cpu_ns"] == ledger["paid_cpu_debit_ns"] == spent ==
             ledger["live_debited_cpu_ns"] + ledger["settlement_residual_cpu_ns"], "debit")
        need(0 <= budget["stored_credit_ns"] == ledger["stored_credit_ns"] ==
             ledger["remaining_paid_credit_ns"] == BURST + ledger["credited_refill_ns"] - spent <=
             BURST, "credit")
    return dict(authenticated=auth, paid_ns=total, dispatch_ns=int(diag["dispatch_elapsed_ns"]),
                refill_ns=ledger["credited_refill_ns"], left_ns=ledger["remaining_paid_credit_ns"],
                state=parity["genesis_state_root"], parent=parity["admitted_parent"])


def case(record, name, expected, source=None):
    need(record["name"] == name and record["codes"] == [0,0,0], "exits")
    need(record["gate"] == dict(executed_tests=1,result="PASS",scope="named-libtest-execution-only",
                                test=name), "reader")
    raw = zlib.decompress(base64.b64decode(record["transcript"],validate=True))
    need(sha256(raw).hexdigest() == record["sha256"] and len(raw) == record["size"], "log")
    if source:
        with tempfile.TemporaryDirectory() as scratch:
            log = Path(scratch) / "test.log"
            log.write_bytes(raw)
            out = subprocess.check_output([sys.executable,"-B","scripts/ci/check_required_native_test.py",
                                           str(log),"--test",name],cwd=source)
            need(json.loads(out) == record["gate"], "replay")
    text = raw.decode()
    start = "test " + name + " ... "
    need(text.count("running 1 test\n") == text.count(start) == text.count("test result:") == 1,
         "single named test")
    lines = text.split(start,1)[1].splitlines()
    need("ok" in lines and re.search(
        r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 1703 filtered out;",text,re.M),
        "terminal")
    rows = [json.loads(s) for s in lines if s.startswith("{")]
    need(len(rows) == 3 * len(expected), "native rows")
    out = [dispatch(*rows[i:i+3]) for i in range(0,len(rows),3)]
    need([o["authenticated"] for o in out] == expected, "backends")
    return out


def summary(doc, source=None):
    need(doc["commit"] == collect.REV and (doc["system"], doc["architecture"]) ==
         ("Linux","x86_64") and doc["hosted"] is False, "identity")
    if source:
        need(sha256((source / collect.FLOW).read_bytes()).hexdigest() == doc["workflow_sha256"],
             "workflow")
        need({k:collect.sha(v.encode()) for k,v in collect.bodies(source).items()} ==
             doc["steps"], "exact embedded blocks")
    results = {}
    need(set(doc["runs"]) == {"test","release"}, "profiles")
    for key, r in doc["runs"].items():
        test = key == "test"
        cmd = ["cargo","+1.95.0","test"] + ([] if test else ["--release"]) + [
            "--locked","--manifest-path","trillionnium/Cargo.toml","-p","trnm-pon-node","--lib",
            "--no-run","--message-format=json"]
        need(r["command"] == cmd and r["features"] == ["default"] and
             r["compiler"].startswith("rustc 1.95.0 "), "command")
        need(r["environment"] == {"CARGO_BUILD_JOBS":"2","CARGO_INCREMENTAL":"0",
                                   "CI":"true","RUST_TEST_THREADS":"1"}, "environment")
        for kind, opt in [("profile","3"),("dependency","1" if test else "3")]:
            need(r[kind] == dict(debug_assertions=test,overflow_checks=test,
                                 debuginfo=2 if test else 0,opt_level=opt,test=kind=="profile"),
                 "original profiles")
        need(len(r["tests"]) == 4, "case count")
        matched = []
        for rec, name, want in zip(r["tests"],NAMES,([False,True],[True],[],[])):
            matched.extend(case(rec, name, want, source))
        results[key] = matched
    rows = results["test"] + results["release"]
    need(len({(r["state"],r["parent"])for r in rows}) == 1, "fixture identity")
    return dict(dispatches=results, named_cases=8, hosted=False, production=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    print(json.dumps(summary(json.loads((HERE/"records.json").read_bytes()),args.source),
                     indent=2,sort_keys=True))
