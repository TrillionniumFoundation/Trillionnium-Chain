"""Recompute bounded lookup timelines, queue observations and outcome counts."""
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import json
import re
import sys

from public_bridge_verify import require

LOOKUP = "tcp_higher_sequence_cannot_hide_observed_earlier_sequence_equivocation"
BUDGET = "authenticated_v3_all_withholding_sources_refuse_with_original_deadline_and_counters"


def events(text):
    buffers = re.findall(r"^cell_rendezvous_timing_buffer .*? used=(\d+) overflow=(\d+)", text, re.M)
    require(len(buffers) == 4 and all(n == "0" for _, n in buffers), "incomplete capture")
    rows = re.findall(r"^cell_rendezvous_timing_event (.+)$", text, re.M)
    require(len(rows) == sum(int(size) for size, _ in buffers), "missing events")
    return [dict(re.findall(r"(\w+)=(\S+)", line)) for line in rows]


def sample(text):
    require(LOOKUP in text, "wrong lookup case")
    [result] = re.findall(r"^cell_discovery phase=selection candidates=(\d+) observation="
                          r".*?received_response_bytes: (\d+), record_validation_attempts: (\d+),", text, re.M)
    [third] = re.findall(r"^cell_discovery phase=exchange ordinal=3 kind=1 last_stage=(\w+) "
                         r"elapsed_ns=(\d+) received_bytes=(\d+)", text, re.M)
    accepted = re.findall(r"^cell_discovery phase=record_validation .* accepted=true failure=None$", text, re.M)
    require(len(accepted) == int(result[2]), "inconsistent successful validation count")
    dials = re.findall(r"^test_dials label=(\w+) count=(\d+)$", text, re.M)
    require(not dials or sorted(label for label, _ in dials) == ["a", "b", "c"], "dial capture")
    return dict(candidates=int(result[0]), total_received=int(result[1]), verified=int(result[2]),
                third_stage=third[0], third_bytes=int(third[2]), third_elapsed_ns=int(third[1]),
                dials={label: int(n) for label, n in dials} if dials else None)


def passed(text):
    states = re.findall(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; 0 ignored; "
                        r"0 measured; 1023 filtered out;", text, re.M)
    require(states in ([("ok", "1", "0")], [("FAILED", "0", "1")]), "wrong test set")
    return states[0][0] == "ok"


def stats(items):
    data = sorted(items)
    return dict(count=len(data), min=data[0], upper_median=data[len(data)//2],
                p95=data[(95*len(data)-1)//100], max=data[-1])


def timeline(rows):
    result = {}
    for row in rows:
        role = row["role"]
        if (row["service"] == "Some(2)" and row["kind"] == "Some(1)"
                and (role, row["ordinal"]) in (("caller", "3"), ("server", "2"))
                and row["stage"] in ("request_deadline", "client_query_write", "client_reply_header",
                                     "client_reply_body", "server_directory_records", "directory_clock_cas",
                                     "directory_write_commit", "directory_readback_begin",
                                     "directory_readback_rows", "server_frame_ready", "server_final_write",
                                     "pause_start", "pause_end")):
            key = f"{role}_{row['stage']}_{row['outcome']}"
            require(key not in result, "duplicate clock observation")
            result[key] = int(row["at_ns"])
            result[role + "_deadline"] = int(row["deadline_ns"][5:-1])
    return result


def durations(rows):
    pending = {}
    for row in rows:
        if row["role"] != "server" or row["kind"] != "Some(1)":
            continue
        key = row["service"], row["ordinal"], row["stage"]
        at = int(row["at_ns"])
        if row["outcome"] == "begin":
            require(key not in pending, "duplicate stage")
            pending[key] = at
        if key in pending and row["outcome"] == "ok":
            duration = at - pending.pop(key)
            require(duration >= 0, "clock order")
            yield key[2], duration


def budget(text, standalone):
    require(BUDGET in text, "wrong budget test")
    [elapsed] = re.findall(r"authenticated-v3 all-withholding: elapsed=([0-9.]+)s, "
                           r"query_counts=\[2, 2\].*?connection_attempts: 4, received_response_bytes: 0,"
                           r".*?rejected_bootstraps: 4,", text)
    out = dict(elapsed_ns=int(Decimal(elapsed)*10**9), queries=4, received=0)
    if standalone:
        rows = re.findall(r"test_budget ordinal=(\d+) overall_left_ns=(\d+) request_ns=(\d+) "
                          r"sent_ns=(\d+) finished_ns=(\d+) received=(\d+)", text)
        require([row[0] for row in rows] == list("1234") and all(row[-1]=="0" for row in rows),
                "incomplete budget")
        out.update(passed=passed(text), spans_ns=[list(map(int, row[1:-1])) for row in rows])
    return out


def summarize(original, unforced, controlled, sync):
    out = dict(time_unit="nanoseconds")
    if str(original) != "-":
        baseline = original.read_text()
        out["original_failure"] = dict(**sample(baseline), timeline=timeline(events(baseline)))
    observed = defaultdict(list)
    n = 0
    for i in range(1, 25):
        text = (unforced / f"{i}.log").read_text()
        if passed(text):
            n += 1
        for key, elapsed in durations(events(text)):
            observed[key].append(elapsed)
    out["observed"] = dict(total=24, passed=n, stages={k: stats(v) for k, v in observed.items()})
    out["withheld"] = dict(first_failure=None if str(sync) == "-" else budget(sync.read_text(), False),
                           span_fields=["overall_left_ns", "request_ns", "sent_ns", "finished_ns"],
                           repeats=[budget((controlled/f"budget-{i}.log").read_text(), True)
                                    for i in range(1, 13)])
    out["controlled"] = {}
    for pause in ("0", "150", "225"):
        totals = Counter()
        records = {}
        for i in range(1, 13):
            text = (controlled / f"{pause}-{i}.log").read_text()
            rows = events(text)
            require([r["value"] for r in rows if r["stage"].startswith("pause_")]
                    == [pause, pause], "wrong intervention")
            row = sample(text)
            require(row["dials"] is not None, "missing dials")
            label = "passed" if passed(text) else "failed"
            key = f"{label}_third_{row['third_bytes']}"
            totals[key] += 1
            detail = {k: value for k, value in row.items() if k != "third_elapsed_ns"}
            sample_record = records.setdefault(key, dict(index=i, observation=detail,
                                                         timeline=timeline(rows), elapsed=[]))
            require(sample_record["observation"] == detail, "mixed outcomes, split groups")
            sample_record["elapsed"].append(row["third_elapsed_ns"])
        for record in records.values():
            record["third_elapsed_ns"] = stats(record.pop("elapsed"))
        out["controlled"][pause] = dict(counts=totals, groups=records)
    return out


if __name__ == "__main__":
    print(json.dumps(summarize(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
