"""Compare disjoint same-prefix intervals from an existing native report."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

LIMIT = 4_000_000_000
LABELS = ("sender_gaps", "submit_wait", "submit_queue", "submit_front", "submit_handler",
          "submit_return", "history", "between_pages", "import_wait", "import_work",
          "import_admission", "import_result", "import_other")


def need(ok, what):
    if not ok:
        raise ValueError(what)


def interval(row):
    start, end = row["started_ns"], row["ended_ns"]
    need(row["accepted"] and row["completed"] and end-start == row["wall_ns"] >= 0, "span")
    return start, end


def monotone(points):
    need(all(type(x) is int and x >= 0 for x in points)
         and all(x <= y for x,y in zip(points, points[1:])), "monotonic times")
    return points


def paired_capture(raw):
    report = json.loads(raw)
    a, b = report["phases"]
    need(a["client_confirmed_before_original_window_end"] and
         a["client_confirmed_transactions"] == 1 and a["confirmation_ended_ns"] < LIMIT,
         "first window has native credit")
    need(report["same_packet_sequence_in_both_runs"] is True and
         len(report["signed_honest_packets"]) == 7, "paired history")
    replay = b["independent_history_page_replay"]
    n = sum(r["replay_accepted"] for r in replay)
    need(0 < n <= 7 and all(r["replay_accepted"] for r in replay[:n]), "comparable prefix")
    stamps = []
    submit_ids = []
    for run in (a,b):
        capture = run["observations"]
        need(run["requested_window_ns"] == LIMIT and not capture["counter_overflow"]
             and not capture["records_not_retained"] and not capture["measurement_failures"],
             "fixed measurement contract")
        clock = run["business_receive_clock"]
        offset = clock["traffic_epoch_in_observer_ns"]
        need(clock["clock_scope"] == "same-process-monotonic-observer", "observer offset")
        services = sorted((r for r in capture["records"] if r["operation"] == 1
                           and r["dispatch_accepted"] and r["response_frame_complete"] and r["complete"]),
                          key=lambda r: r["lifecycle"]["accepted_ns"])
        clients = run["honest_submissions"]
        need(len(services) == len(clients) == 7, "seven associated submissions")
        submissions, handlers, ids = [], [], [report["genesis"]]
        for i,(s,c) in enumerate(zip(services, clients)):
            reply = c["response"]["value"]
            need(c["status"] == "ok" and not c["returned_after_window"] and not s["observation_failed"]
                 and c["packet_index"] == i and reply["generation"] == i+1 == c["height"]
                 and reply["active"] == reply["block"], "submission progress")
            ids.append(reply["active"])
            stages = {part["phase"]:part for part in s["submit_phases"]}
            times = [s["lifecycle"]["accepted_ns"]]
            for key in ("challenge_wait", "grant_wait", "paid_task_queue_wait"):
                times.extend(interval(s[key]))
            times.extend(interval(stages["body_decode"]))
            nested = []
            for role in ("work", "admission", "submit_result"):
                nested.extend(interval(stages[role]))
            handlers.append(monotone([x-offset for x in nested]))
            times.extend(interval(stages["response_encoding"]))
            times.extend(interval(s["response_write"]))
            submissions.append(monotone([c["started_ns"]] + [t-offset for t in times] + [c["ended_ns"]]))
        submit_ids.append([(r["body_digest"],c["recorded_request_digest"]) for r,c in zip(services,clients)])
        pages = []
        need(len(run["independent_history_page_replay"]) >= n, "enough pages")
        for j,item in enumerate(run["independent_history_page_replay"][:n]):
            call = run["honest_history"][j]
            page = call["response"]["value"]
            need(call["status"] == "ok" and not call["returned_after_window"] and
                 page["tip"] == ids[-1] and item["replay_accepted"] and
                 page["packets"] == [report["signed_honest_packets"][j]] and
                 page["after"] == item["prior_after"] == ids[j] and
                 page["next"] == item["next_after"] == ids[j+1] and
                 item["history_call_index"] == j and item["history_request_ended_ns"] == call["ended_ns"],
                 "unchanged accepted contents")
            obs = item["native_import_observation"]
            block, = obs["packets"]
            need(not obs["measurement_failures"] and bytes(block["packet_id"]).hex() == ids[j+1],
                 "recorded import")
            page_phases = {v["phase"]:v for v in obs["phases"]}
            phases = {v["phase"]:v for v in block["phases"]}
            local = list(interval(page_phases["cpu_wait"]))
            for key in ("cpu_wait", "work", "admission", "submit_result"):
                local.extend(interval(phases[key]))
            start, stop = item["replay_started_ns"], item["replay_ended_ns"]
            need(stop-start == item["replay_wall_ns"] and local[-1] <= stop-start, "local origin")
            pages.append([monotone([call["started_ns"],call["ended_ns"],start,stop]),
                          call["elapsed_wall_ns"],monotone(local),phases["work"]["thread_cpu_ns"]])
        stamps.append(dict(submit=submissions, handlers=handlers, pages=pages))
    need(submit_ids[0] == submit_ids[1], "same client and service identities")
    end = a["honest_history"][0]["started_ns"]+a["independent_replay_and_confirmation_wall_ns"]
    need(a["confirmation_ended_ns"] <= end, "original bracket")
    return dict(source_sha256=sha256(raw).hexdigest(), runs=stamps,
                reference_ends=[a["confirmation_ended_ns"],min(LIMIT-1,end)])


def ledger(row, detailed=False):
    costs = dict.fromkeys(LABELS, 0)
    end = 0
    waits = [0, 0]
    dispatch = [0, 0, 0, 0]
    for item,details in zip(row["submit"],row["handlers"],strict=True):
        begin, received, c0,c1, g0,g1, q0,q1, d0,d1, e0,e1, r0,r1, finish = monotone(item)
        costs["sender_gaps"] += begin-end
        need(begin >= end, "ordered submissions")
        costs["submit_wait"] += c1-c0+g1-g0
        waits[0] += c1-c0
        waits[1] += g1-g0
        w0,w1,a0,a1,f0,f1 = monotone(details)
        need(d1 <= w0 and f1 <= e0, "submit handler nesting")
        dispatch[0] += w1-w0
        dispatch[1] += a1-a0
        dispatch[2] += f1-f0
        dispatch[3] += w0-d1+a0-w1+f0-a1+e0-f1
        costs["submit_queue"] += q1-q0
        costs["submit_front"] += c0-begin+g0-c1+q0-g1+d1-q1
        costs["submit_handler"] += e0-d1
        costs["submit_return"] += finish-e0
        end = finish
    if detailed:
        del costs["submit_wait"], costs["submit_handler"]
        costs.update(zip(("challenge_wait","grant_wait"), waits))
        costs.update(zip(("submit_work","submit_admission","submit_result","dispatch_other"), dispatch))
    need(sum(costs.values()) == end, "submission duration closure")
    for outer, history, local, cpu in row["pages"]:
        begin, request_end, start, stop = monotone(outer)
        p0,p1,c0,c1,w0,w1,a0,a1,r0,r1 = monotone(local)
        need(end <= begin and request_end-begin <= history <= start-end and r1 <= stop-start,
             "page scope")
        costs["history"] += history
        costs["between_pages"] += start-end-history
        costs["import_wait"] += p1-p0+c1-c0
        costs["import_work"] += w1-w0
        costs["import_admission"] += a1-a0
        costs["import_result"] += r1-r0
        costs["import_other"] += p0 + c0-p1 + w0-c1 + a0-w1 + r0-a1 + stop-start-r1
        end = stop
    need(min(costs.values()) >= 0 and sum(costs.values()) == end, "all intervals disjoint")
    return costs


def options(gains, target):
    """Exact minimum group count under a fixed additive counterfactual."""
    positive = [k for k,v in gains.items() if v > 0]
    total = sum(gains[k] for k in positive)
    if total < target:
        return dict(feasible=False, shortfall=target-total)
    necessary = sorted(k for k in positive if total-gains[k] < target)
    for size in range(len(positive)+1):
        winners = []
        for subset in combinations(positive, size):
            saved = sum(gains[k] for k in subset)
            if saved >= target:
                winners.append(dict(stages=sorted(subset), margin=saved-target))
        if winners:
            return dict(feasible=True, minimum=size, compulsory=necessary,
                        choices=sorted(winners, key=lambda x:(-x["margin"],x["stages"])))


def compare(data):
    earlier, later = data["runs"]
    size = len(earlier["pages"])
    need(0 < size == len(later["pages"]) <= 7 and
         len(earlier["submit"]) == len(later["submit"]) == 7, "paired work")
    x,y = ledger(earlier),ledger(later)
    d = {k:y[k]-x[k] for k in LABELS}
    gains = {k:max(0,v) for k,v in d.items()}
    low,high = monotone(data["reference_ends"])
    need(sum(x.values()) <= low <= high < LIMIT, "reference completes")
    target = [max(0,sum(d.values())+t-LIMIT+1) for t in (low,high)]
    work_cpu = [sum(r[3] for r in run["pages"]) if all(r[3] is not None for r in run["pages"])
                else None for run in (earlier,later)]
    u,v = ledger(earlier,True),ledger(later,True)
    fine = {k:v[k]-u[k] for k in u}
    finer = options(fine,target[1])
    return dict(source_sha256=data["source_sha256"], prefix=size, ns=[x,y], delta_ns=d,
                detailed_delta_ns=fine, detailed_to_outer=finer,
                matched_import_work_thread_cpu_ns=work_cpu, required_ns=target,
                to_marker=options(gains,target[0]), to_outer=options(gains,target[1]),
                diagnostic_only=True)


def benchmark(original, candidate):
    """Compare two independent reports at the same prefix, retaining native results."""
    docs = [json.loads(raw) for raw in (original,candidate)]
    for k in ("schema", "network", "parameters", "genesis", "task", "target",
              "policy_id", "signed_honest_packets"):
        need(docs[0][k] == docs[1][k], "identical work and policy")
    paired = [paired_capture(raw) for raw in (original,candidate)]
    count = min(len(x["runs"][1]["pages"]) for x in paired)
    profiles = []
    for d,p in zip(docs,paired):
        phases = []
        for run,w in zip(p["runs"], d["phases"], strict=True):
            selected = dict(run, pages=run["pages"][:count])
            costs = ledger(selected, True)
            phases.append(dict(prefix_ns=sum(costs.values()), costs_ns=costs,
                               recorded_prefix=sum(v["replay_accepted"] for v in
                                                   w["independent_history_page_replay"]),
                               credited=w["client_confirmed_before_original_window_end"],
                               marker_ns=w["confirmation_ended_ns"]))
        profiles.append(dict(source_sha256=p["source_sha256"], windows=phases))
    delta = []
    for left,right in zip(profiles[0]["windows"], profiles[1]["windows"]):
        change = {k:right["costs_ns"][k]-v for k,v in left["costs_ns"].items()}
        delta.append(dict(prefix_ns=sum(change.values()), stages_ns=change))
    return dict(common_prefix=count, observations=profiles, second_minus_first=delta,
                diagnostic_only=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--report", type=Path)
    inputs.add_argument("--replay", type=Path)
    parser.add_argument("--project",action="store_true")
    parser.add_argument("--compare-report",type=Path,help="second native report, same packets and policy")
    args = parser.parse_args()
    if args.compare_report:
        need(args.report and not args.project, "comparison requires two native reports")
        print(json.dumps(benchmark(args.report.read_bytes(), args.compare_report.read_bytes()),
                         sort_keys=True, indent=2))
        return
    data = paired_capture(args.report.read_bytes()) if args.report else json.loads(args.replay.read_bytes())
    report = compare(data)
    print(json.dumps(data if args.project else report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
