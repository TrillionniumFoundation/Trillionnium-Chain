"""Replay pinned ordinary development outputs and the unchanged participation reader."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from intervals import Marks, check, classify, count_by_status, greedy, partition

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent
if not (PUBLIC / "v10b_quota_handoff").is_dir() or not (PUBLIC / "v10b_bootstrap_service").is_dir():
    PUBLIC = HERE.parents[1] / "Chain/tests/experiments"
DEFAULT_SOURCE = PUBLIC.parents[1]
PINS = {
    "v10b_quota_handoff/entry.py": "00479dac3476c7b3e93d11f72e3f167a3dac61e730597c6230ddfb1f64bbf842",
    "v10b_quota_handoff/receipt.py": "680098d4dc2d725120c529a26dbd0c7467b0d87ad5b13eb0d51743ec8072eff3",
    "v10b_quota_handoff/overlap.py": "24a91f3c8cad5359200bf95fb003b2f41e4d8bd1c5bb40b5104635226bcb1ca0",
    "v10b_quota_handoff/observations/receipt.json": "8bf106e4c9c29680b04d327a9c90704a92cb355c865b862919a97fbeda2795cf",
    "v10b_quota_handoff/entries.json": "effd8523ea3ed30e310b772c91abebf058975aed979dbfbd10d8d55b259b4cea",
    "v10b_rolling_catchup/membership.py": "c97e21cc497dd333ac0242504bbff2973c829777847be85d6606354b4b2cf332",
    "v10b_rolling_catchup/stream.rs.in": "5b971e0429f5a22e6640c1f86d4c112e39395936fce69db6e15ef42d762d9b82",
    "v10b_rolling_catchup/verify_stream.py": "3aefedbe28de6ddd5cdc0bed1e67e23590e4a0baf36beeef0f75160cc17b4de1",
    "v10b_repeated_switch/successive.py": "75568bbc75bd67dccddbe65a50174016845ca8c5efff1e86210473f990e81b35",
    "v10b_repeated_switch/receipt_steps.py": "390dd73b48b4b5b1809fa86a0489419ffcf6922efd24f5580086ddf7ccde60df",
    "v10b_repeated_switch/switch.py": "6a7cf984e8b6ac465e83848ec286af92b271cd0371d2ef0e51ed8a94e256b9d9",
    "v10b_repeated_switch/membership.json": "a312a47e55affa43193e7f6bf62b41de080c5f89f9399d734668276a0d8bca1e",
    "v10b_retained_stream/joint.py": "c1a25fd35c6429fb35f0128bfc2100d255ebe21cdffe6b6c9ebefbcecc162b61",
    "v10b_bootstrap_service/cohort.py": "f13bf36f6495ecdee7b5264821ad82dee412fa68ed1fc280f77639c8767bd1b9",
}
for file, expected in PINS.items():
    check(sha256((PUBLIC / file).read_bytes()).hexdigest() == expected, "pinned input " + file)
sys.path.insert(0, str(PUBLIC / "v10b_repeated_switch"))
import successive as switches

entry = switches.entry
membership = switches.m
S = 10**9
G = S
LOW, HIGH = 6*S, 8*S
check(membership.G == G and membership.T == 10*S, "original pacing assumptions")


def restore(source):
    reader = membership.cohort.load(source)
    quota = entry.r.load()
    repeated = switches.s.collect(switches.HERE / "observations")
    check(entry.run(quota, source) == entry.r.read(entry.D / "entries.json"),
          "all inherited single-switch qualification records")
    check(switches.report(repeated, source) == switches.read(switches.HERE / "membership.json"),
          "all inherited multi-switch qualification records")
    check(len(quota) == 13 and len(repeated) == 10, "all archived observations")
    # The first trial and first two trials respectively are the original pilots.
    items = [(name, x, membership.document) for name, _, _, _, x in quota[1:]]
    items += [(name, switches.joint.view_clock(x), switches.serial)
              for name, _, _, _, x, _ in repeated[2:]]
    return reader, items


def compact(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()


def floor_trace(reader, x, project, delay, gaps, *, original=False):
    doc, paced, stop = project(x, delay, gaps, True)
    base = len(x["rows"])
    zero = base * membership.T
    check(base == 128 and all(h == i for i, (h, due) in enumerate(paced[:base], 1)),
          "strictly paced history")
    windows = entry.series(doc)
    if not original:
        levels = [(due, 1+2*j) for j, (height, due) in enumerate(paced, 1)]
        cuts = {k:entry.first(w["qualify"], w["leave"], w["views"], levels)
                for k, w in windows.items()}
        doc = entry.replace(doc, cuts)
    else:
        cuts = {k:w["qualify"] for k,w in windows.items()}
    answer = reader(doc)
    check(answer["qualification"] == "HOLD_NO_GO" and not answer["production_activation"]
          and not any(answer[m] for m in ("native_common_prefix_qualified", "native_chain_growth_qualified",
                                         "native_chain_quality_qualified", "physical_resource_cost_authenticated")),
          "original refusal stays in force")
    check(answer["credit_partition_exact"] and answer["total_ready_credit"] == 2*(base+len(x["tail"]["trace"]))
          and answer["paced_progress_credit"] == 2*len(paced) and not answer["unknowns"]
          and not answer["uncompleted_tasks"] and len(answer["floor_updates"]) == len(paced),
          "all ready and matured events")
    check(answer["declared_contract_holds"] and not answer["violations"], "score-only finite declaration")
    check(answer["admissions"] == sum(q is not None for q in cuts.values()), "admission count")
    live = []
    trace = x["tail"]["trace"]
    for j, (h, due) in enumerate(paced[base:], 1):
        i = h-base-1
        item = trace[i]
        event = answer["pacers"][base+j-1]
        maturity = answer["floor_updates"][base+j-1]
        owner = [k for k,v in windows.items() if cuts[k] is not None and cuts[k] <= due < v["leave"]]
        check(len(owner) <= 1 and maturity["active_nodes"] == (["reader", "source"] if owner else ["source"]),
              "the actual active set at the deadline")
        check(event["task"] == maturity["task"] == f"h{h}" and event["deadline"] == maturity["time"] == due
              and event["required_score"] == maturity["score_floor"] == 1+2*(base+j)
              and event["completion_score"] == 1+2*h and due-zero == item[8]+delay,
              "selected identity, score and original due instant")
        local = due-zero
        visible = None
        if owner:
            score = max(s for when, s in windows[owner[0]]["views"] if when <= due)
            visible = (score - 1)//2
            check(score == 1+2*visible and visible >= base+j, "reader score at original maturity")
        if local < item[10]:
            status = "before_admit"
            check(visible is None or visible < h, "no local declared view before admission")
        elif local < item[13]:
            status = "between"
        else:
            status = "verified"
        live.append(dict(height=h, minimum_height=base+j, declared_reader_height=visible,
                         owner=owner[0] if owner else None,
                         beyond_stop=due > stop, status=status, deadline=local,
                         before_ns=item[10]-local, verified_ns=item[13]-local,
                         done_ns=item[14]-local))
    check([z["height"] for z in live] == [base+1+i for i in greedy([r[8] for r in trace], G, delay)],
          "independent greedy suffix")
    body = [answer["input_sha256"], switches.overlap.digest_report(answer)]
    return live, body


def coverage(live):
    # Use mutually exclusive bins. Even a checked body cannot establish later retention.
    labels = ("absent", "beyond_stop", "before_admit", "between", "verified")
    bins = {key:[] for key in labels}
    for row in live:
        which = "absent" if row["owner"] is None else "beyond_stop" if row["beyond_stop"] else row["status"]
        bins[which].append(row["height"])
    check(sum(len(v) for v in bins.values()) == len(live), "all selected outputs")
    return bins


def fixed(reader, name, x, project):
    trace = x["tail"]["trace"]
    gamma = max(row[8]-row[7] for row in trace)
    item = dict(name=name, blocks=len(trace), maximum_binding_ns=gamma, cases=[])
    for delay in (LOW, HIGH):
        late = sum(row[14]-row[8] > delay for row in trace)
        entry_case = dict(delta_ns=delay, all_release_misses=late)
        if gamma > G:
            entry_case["status"] = "binding_limit_exceeded"
        else:
            for renew in (False, True):
                records, stamps = floor_trace(reader, x, project, delay, renew)
                scope = "gaps" if renew else "continuous"
                entry_case[scope] = dict(selected=len(records), bins=coverage(records), checker=stamps,
                                         additional_retention_ns=max(0,records[-1]["deadline"]-trace[-1][14]))
                if not renew:
                    entry_case["local_miss_witnesses"] = [v for v in records if v["owner"] is not None and
                                                            not v["beyond_stop"] and v["status"] != "verified"]
        item["cases"].append(entry_case)
    return item


def sensitivity(reader, name, x, project):
    rows = x["tail"]["trace"]
    if max(z[8]-z[7] for z in rows) > G:
        return dict(name=name, excluded="binding_limit_exceeded")
    if x["rows"][-1][-1] > rows[0][8]+LOW:
        return dict(name=name, excluded="reader_starts_after_first_six_second_deadline")
    marks = Marks.from_rows(rows)
    bands = partition(marks, G, LOW, HIGH)
    check(bands[0][3] <= LOW, "score sustains at the left endpoint")
    endpoints = []
    for left, right, selected, f, a, v, c in bands:
        for tick in sorted({left, right}):
            live, ids = floor_trace(reader, x, project, tick, False, original=True)
            check([record["height"] for record in live] == [129+i for i in selected] and
                  all(record["owner"] == 1 for record in live), "selected deadline ownership")
            check(f <= tick and (a <= tick) == all(y["before_ns"] <= 0 for y in live)
                  and (v <= tick) == all(y["verified_ns"] <= 0 for y in live)
                  and (c <= tick) == all(y["done_ns"] <= 0 for y in live), "both closed ends")
            endpoints.append([tick, ids])
    runs = classify(bands)
    counts = count_by_status(runs)
    check(sum(counts.values()) == HIGH-LOW+1, "complete discrete coverage")
    return dict(name=name, checks=len(endpoints), endpoint_digest=sha256(compact(endpoints)).hexdigest(),
                all_done_threshold=max(t-r for t,r in zip(marks.done,marks.ready)),
                bands=[[l,r,[129+i for i in p],f,a,v,c] for l,r,p,f,a,v,c in bands],
                intervals=runs, tick_counts=counts)


def replay(source):
    reader, inputs = restore(source)
    fixed_cases = [fixed(reader, *item) for item in inputs]
    ranges = [sensitivity(reader, *item) for item in inputs]
    return dict(source=membership.cohort.b.REV, evidence="20cdfdda42d4e3f8d89980a192fb24e3458fb3fd",
                qualification="HOLD_NO_GO", production=False,
                pilots_excluded=3, binding_limit_ns=G, fixed=fixed_cases), ranges
