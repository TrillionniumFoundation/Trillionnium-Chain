"""Model producer succession on archived serial readiness times. No new native run."""
import argparse
from bisect import bisect_right
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from cover import Cover, need, paced


HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent
if not (PUBLIC / "v10b_bootstrap_service").is_dir():
    PUBLIC = HERE.parents[1] / "Chain/tests/experiments"
BASE = PUBLIC / "v10b_pacer_delivery"
for f, expected in {
    "intervals.py": "456f9724767419c0440063f7a23332981a5fa462acde89624534368ca46de54e",
    "evidence.py": "fa7e7c4c15bf0f80549dd4327e6a8352e87a52cf93e31702ddc026a2c11bdd7c",
}.items():
    need(sha256((BASE/f).read_bytes()).hexdigest() == expected, "prior reader")
sys.path.insert(0, str(BASE))
import evidence as old

S = 10**9
BASE_HEIGHT = 128
RAW = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
REV = "66585be5b018df47fcc005ea9cb9ef544dd3e88d"
TREE = "d21ed868cdca076817ba0cdb8f004fd1bcda58ed"
REGISTER = "config/pon/joint-consensus-qualification-v1.json"
BLOBS = {
    REGISTER: "96ce001f29a6f3028b8d50a3517c28c8346d2beb",
    "config/pon/devnet-v1.json": "a60f403b2f0e7343aed61170ca2aef875a787790",
    "formal/pon-nakamoto-v1/NATIVE_FORK_MAPPING_V1.md": "42ec28c4bf6fb6f3723d6844360e4a550848e495",
    "formal/pon-nakamoto-v1/joint_consensus_qualification.py": "8c4526887aeb2d731ae76035b3fa13e380505b05",
    "formal/pon-nakamoto-v1/dynamic_participation_v1.py": "f391d3ce90a90c770b2a08e23c80e50a88ef0f73",
    "docs/protocol/pon-nakamoto-v1/details/DYNAMIC_PARTICIPATION_V1.md":
        "e489f7b01969712ab24acb68a13be7896f0a1258",
    "scripts/ci/pq_source_reader.py": "a35092e9d3d4457d8e9a9f30b73ca65a34359546",
}


def inspect(source, repo):
    pins = dict(old.membership.cohort.SOURCES)
    pins[REGISTER] = "433d1eae36ce71eb114cb92b4c7328581e78355fc5e7418aea481c30d815f146"
    need(set(pins) == set(BLOBS), "source set")
    if repo:
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
                   GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
        def git(*args):
            return subprocess.check_output(["git", "-C", str(repo), *args], env=env)
        need(git("rev-parse", REV+"^{tree}").decode().strip() == TREE, "V11 tree")
        for rev in (REV, RAW):
            out = git("ls-tree", "-r", rev, "--", *BLOBS).decode().splitlines()
            need(dict((x.split()[3], x.split()[2]) for x in out) == BLOBS, "unchanged inputs")
    for path, digest in pins.items():
        data = (source/path).read_bytes()
        need(sha256(data).hexdigest() == digest, "installed source")
        if repo:
            need(data == git("cat-file", "blob", BLOBS[path]), "same source bytes")
    cfg = json.loads((source/REGISTER).read_bytes())
    unknown = [x for group in cfg["unknown_parameters"].values() for x in group.values()]
    item = cfg["obligations"]["dynamic-participation"]
    need(len(cfg["obligations"]) == 13 and all(
        a["status"] == "open" for a in cfg["obligations"].values()), "open register")
    need(len(unknown) == 18 and all(x is None for x in unknown)
         and cfg["qualification"] == "HOLD_NO_GO" and not cfg["production_activation"], "hold")
    return dict(blobs=BLOBS, source=REV, source_tree=TREE, timing_source=RAW, obligation=item,
                qualification=cfg["qualification"], production_activation=False,
                unknown_parameters=len(unknown), open_obligations=13)


def shift(doc, positions, deferred):
    """Insert a leave and fully prepared succession at a specified causal cut."""
    heights = {BASE_HEIGHT+1+i for i in positions}
    generation = 1
    events = []
    pending = None
    for event in doc["events"]:
        r = dict(event)
        if r.get("node") == "source":
            r["generation"] = generation
        events.append(r)
        cut = False
        if r["kind"] == "bind":
            need(pending is None, "one outstanding producer task")
            pending = int(r["task"][1:])
            cut = not deferred
            score = r["parent_score"]
        elif r["kind"] == "view" and r["node"] == "source":
            cut = deferred
            score = r["view_score"]
        if cut and pending in heights:
            common = dict(time=r["time"], node="source")
            events.append(dict(**common, kind="leave", generation=generation))
            generation += 1
            events.append(dict(**common, kind="join", generation=generation, view_score=score))
            events.append(dict(**common, kind="qualify", generation=generation))
        if r["kind"] == "view" and r["node"] == "source":
            pending = None
    need(generation == 1+len(positions), "all chosen cuts")
    for seq, row in enumerate(events, 1):
        row["seq"] = seq
    return dict(doc, events=events)


def readback(checker, doc, positions, deferred, ready, delay, stop):
    projected = shift(doc, positions, deferred)
    answer = checker(projected)
    active = [] if deferred else positions
    picked = paced(ready, S+delay, active)
    mature = [i for i in picked if ready[i]+delay <= stop]
    count = BASE_HEIGHT+len(ready)
    m = BASE_HEIGHT+len(mature)
    p = BASE_HEIGHT+len(picked)
    need(answer["qualification"] == "HOLD_NO_GO" and
         not any(answer[k] for k in ["production_activation", "native_common_prefix_qualified",
                                     "native_chain_growth_qualified", "native_chain_quality_qualified",
                                     "physical_resource_cost_authenticated"]), "original qualification")
    need(not answer["unknowns"] and not answer["uncompleted_tasks"] and answer["credit_partition_exact"]
         and answer["total_ready_credit"] == count*2 and answer["paced_progress_credit"] == 2*p
         and answer["entry_or_carryover_credit_debt"] == 2*len(active)
         and answer["eligible_unpaced_credit"] == 2*(count-p-len(active))
         and answer["startup_honest_credit_debt"] == answer["unclassified_ready_credit"] == 0
         and answer["known_resource_units"] == count and answer["all_resource_charges_known"],
         "credit and accounting")
    def ids(seq):
        return [f"h{BASE_HEIGHT+1+i}" for i in seq]
    need([z["task"] for z in answer["credit_debts"]] == ids(active)
         and all(z["reasons"] == ["ORIGINAL_SESSION_NOT_QUALIFIED"] for z in answer["credit_debts"]),
         "original generation only")
    need([z["task"] for z in answer["pacers"][BASE_HEIGHT:]] == ids(picked)
         and [z["task"] for z in answer["floor_updates"][BASE_HEIGHT:]] == ids(mature)
         and len(answer["pacers"]) == p and len(answer["floor_updates"]) == m
         and answer["final_score_floor"] == 1+2*m and p-m in (0, 1), "pace and maturity")
    need([z["task"] for z in answer["violations"] if z["code"] == "DELIVERY_DEADLINE_CENSORED"]
         == ids(picked[len(mature):]), "censored deadline")
    expected = 1
    for i in range(len(ready)):
        row = answer["task_accounts"][f"h{BASE_HEIGHT+i+1}"]
        need(row["generation"] == expected and row["qualified_at_binding"] and row["ready"]
             and row["known_resource_units"] == 1, "no task rebinding")
        expected += int(i in positions)
    return answer, picked, mature


def deferred_equal(doc, baseline, report, positions):
    # Each planned replacement inserts exactly three events immediately
    # after a source view. Preserve and verify all causal sequence numbers.
    views = [e["seq"] for e in doc["events"]
             if e["kind"] == "view" and e["node"] == "source"][BASE_HEIGHT:]
    cuts = [views[i] for i in positions]
    def moved(row, key, inclusive):
        s = row[key]
        return {**row, key: s+3*bisect_right(cuts, s if inclusive else s-1)}
    for field, key, include in [("pacers", "seq", False),
                                ("floor_updates", "resolved_after_seq", True)]:
        need(report[field] == [moved(row, key, include) for row in baseline[field]],
             "mapped " + field)
    violations = [moved(row, "seq", row["code"] == "DELIVERY_DEADLINE_CENSORED")
                  for row in baseline["violations"]]
    need(report["violations"] == violations, "mapped violations")
    for field in ("admissions", "departures"):
        need(report[field] == baseline[field]+len(positions), "prepared takeover")
    for key in ("credit_debts", "eligible_unpaced_credit", "paced_progress_credit",
                "entry_or_carryover_credit_debt", "declared_contract_holds",
                "final_score_floor", "final_active_nodes", "empty_cohort_intervals"):
        need(report[key] == baseline[key], "retained " + key)


def case(name, x, project, check, d, trace, fingerprint):
    ready = [r[8] for r in trace]
    doc, _, stop = project(x, d, True, False)
    need(doc["source_commit"] == RAW and doc["window"]["end"] == stop and
         doc["bounds"] == dict(delta_pub=d, gamma=S, maximum_weight=2), "original model")
    stop -= BASE_HEIGHT*10*S
    need(stop == trace[-1][14] and ready[0] > S+d, "actual cut and clean opening")
    last_due = bisect_right(ready, stop-d)
    notes = dict(seconds=d//S, stop_ns=stop, due_count=last_due)
    baseline, chosen, matured = readback(check, doc, [], False, ready, d, stop)
    need(baseline == check(doc), "original baseline")
    notes.update(baseline_paced=len(chosen), baseline_mature=len(matured),
                 baseline_violations=sorted(set(v["code"] for v in baseline["violations"])),
                 original_pass=baseline["declared_contract_holds"])
    for tag, length in [("ready", len(ready)), ("due", last_due)]:
        cover = Cover(ready[:length], d+S)
        # Both sides of every transition, plus a single switch and the endpoints.
        budgets = {0, min(1, length)}
        for c in cover.cost:
            budgets.update([c, max(0, c-1)])
        checked = 0
        for budget in sorted(budgets):
            cert = cover.certificate(budget)
            for deferred in [False, True]:
                report, picked, updates = readback(check, doc, cert["carried"], deferred, ready, d, stop)
                if deferred:
                    deferred_equal(doc, baseline, report, cert["carried"])
                else:
                    need(len(picked if tag == "ready" else updates) == cert["minimum"],
                         "attained minimum")
                fingerprint.update(old.compact([name, d, tag, budget, deferred, cert, report]))
                checked += 1
        notes[tag] = dict(carry_needed_for_at_most=cover.cost, checker_calls=checked,
                          single_floor=cover.minimum(1))
    return notes


def build(source, repo=None):
    manifest = inspect(source, repo)
    check, items = old.restore(source)
    fingerprint = sha256()
    rows = []
    for name, x, project in items:
        trace = x["tail"]["trace"]
        need(len(x["rows"]) == BASE_HEIGHT and
             all(row[0] == i and row[6] <= row[7] < row[8]
                 for i, row in enumerate(trace, BASE_HEIGHT+1)), "height and source order")
        need(all(a[8] < b[6] for a, b in zip(trace, trace[1:])), "serial task starts")
        spans = [r[8]-r[7] for r in trace]
        row = dict(trial=name, live=len(trace), max_bind_ns=max(spans),
                   min_to_next_bind_ns=min(b[7]-a[8] for a,b in zip(trace, trace[1:])),
                   min_to_next_start_ns=min(b[6]-a[8] for a,b in zip(trace, trace[1:])),
                   source_times_sha256=sha256(old.compact([[r[6],r[7],r[8]] for r in trace])).hexdigest())
        if max(spans) > S:
            row["status"] = "original_gamma_exceeded"
            row["exceeded_heights"] = [r[0] for r in trace if r[8]-r[7] > S]
        else:
            row["status"] = "declared_serial_projection"
            row["delays"] = [case(name,x,project,check,d*S,trace,fingerprint) for d in [6,8]]
        rows.append(row)
    need(len(rows) == 20, "all post-pilot runs")
    manifest.update(trials=rows, paired_checker_digest=fingerprint.hexdigest())
    return json.dumps(manifest, indent=2, sort_keys=True)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PUBLIC.parents[1])
    parser.add_argument("--repo", type=Path, help="also verify V11 and V10b Git blobs")
    parser.add_argument("--emit", action="store_true")
    args = parser.parse_args()
    need(not args.emit or args.repo, "source blob verification required")
    result = build(args.source.resolve(), args.repo)
    path = HERE / "certificate.json"
    if args.emit:
        with path.open("x") as f:
            f.write(result)
    need(path.read_text() == result, "archived certificate")
    print("Service certificate reproduced. Qualification remains HOLD_NO_GO.")
