"""Read-only accounting for a native seven-page independent confirmation report."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

LIMIT = 4_000_000_000
SCHEMA = "native-confirmation-reader-clock-v1"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def duration(value):
    require(type(value) is int and value >= 0, "integer nanoseconds")
    return value


def cpu_difference(whole, parts):
    if whole is None or any(item is None for item in parts):
        return None
    return duration(duration(whole) - sum(duration(x) for x in parts))


def extract(doc, phase):
    """Bind normal calls to one tip before discarding all payloads and identifiers."""
    require(phase["requested_window_ns"] == LIMIT, "original four-second window")
    ids = [doc["genesis"]]
    packets = doc["signed_honest_packets"]
    submissions = phase["honest_submissions"]
    require(len(packets) == len(submissions) == 7, "seven sequential submissions")
    for index, submission in enumerate(submissions):
        require(submission["status"] == "ok" and not submission["returned_after_window"]
                and submission["height"] == index+1 and submission["packet_index"] == index,
                "single chain")
        value = submission["response"]["value"]
        require(value["active"] == value["block"] and value["generation"] == index+1,
                "active publication")
        ids.append(value["active"])
    require(len(set(ids)) == 8, "distinct steps")
    page_calls = phase["honest_history"]
    import_calls = phase["independent_history_page_replay"]
    require(1 <= len(import_calls) <= 7 and len(page_calls)-len(import_calls) in (0, 1),
            "one replay per returned page and at most one terminal call")
    pages = []
    accepted = 0
    for index, row in enumerate(page_calls):
        require(row["request"]["after"] == ids[accepted] and row["request"]["tip"] == ids[-1],
                "requested cursor")
        item = {"history": [row[k] for k in
                            ("started_ns", "ended_ns", "elapsed_wall_ns", "client_thread_cpu_ns")]}
        on_time = row["status"] == "ok" and row["returned_after_window"] is False
        if index < len(import_calls):
            require(index == accepted and on_time, "contiguous replay")
            reply = row["response"]["value"]
            require(reply["after"] == ids[index] and reply["next"] == ids[index+1]
                    and reply["tip"] == ids[-1] and reply["packets"] == [packets[index]]
                    and reply["complete"] == (index == 6)
                    and all(reply[k] == doc[k] for k in ("network", "parameters", "genesis")),
                    "history contents")
            replay = import_calls[index]
            require(replay["history_call_index"] == index and replay["prior_after"] == ids[index]
                    and replay["history_request_ended_ns"] == row["ended_ns"], "page association")
            ok = replay["replay_accepted"]
            require(type(ok) is bool and replay["next_after"] == (ids[index+1] if ok else None),
                    "cursor progression")
            if ok:
                packet, = replay["native_import_observation"]["packets"]
                require(bytes(packet["packet_id"]).hex() == ids[index+1], "accepted packet identity")
            item["replay"] = [replay[k] for k in
                              ("replay_started_ns", "replay_ended_ns", "replay_wall_ns",
                               "replay_thread_cpu_ns")] + [ok]
            accepted += int(ok)
        else:
            require(not on_time and index == accepted < 7, "no terminal replay")
        pages.append(item)
    marker = phase["confirmation_ended_ns"]
    clock = phase["business_receive_clock"]
    stage = phase["independent_final_confirmation_stage"]
    native = phase["independent_client_confirmation"]
    credited = phase["client_confirmed_before_original_window_end"]
    require(type(credited) is bool and phase["client_confirmed_transactions"] == int(credited),
            "native count")
    final = None
    if accepted == 7:
        require(stage["observation_returned"] and native["confirmed"] is True and
                native["finalized"] is native["execution_authority"] is False and
                native["observed_tip"] == ids[-1] and native["included_block"] == ids[1]
                and native["depth"] == 6 and
                all(native[k] == doc[k] for k in ("network", "parameters", "genesis")),
                "independent confirmation only")
        require(phase["client_confirmation_latency_ns"] == marker-phase["business_started_ns"]
                and clock["independent_confirmation_in_observer_ns"] ==
                marker+clock["traffic_epoch_in_observer_ns"], "confirmation clock projection")
        final = [stage[k] for k in ("confirmation_started_ns", "confirmation_ended_ns",
                                    "confirmation_wall_ns", "confirmation_thread_cpu_ns")] + [marker]
    else:
        require(stage is native is marker is clock["independent_confirmation_in_observer_ns"] is None
                and not credited, "no independent observation")
    return dict(last_submit=submissions[-1]["ended_ns"], pages=pages, final=final,
                credited=credited, window=LIMIT,
                outer_wall=phase["independent_replay_and_confirmation_wall_ns"],
                outer_cpu=phase["independent_replay_and_confirmation_cpu_ns"])


def span_bounds(submit, wall, latest_first_start, earliest_known_end, latest_end=None):
    """Feasible independent wall endpoints in the stated time-order model."""
    earliest = max(submit + wall, earliest_known_end)
    latest = latest_first_start + wall
    if latest_end is not None:
        latest = min(latest, latest_end)
    require(earliest <= latest, "common monotonic interval")
    return [earliest, latest]


def clipped(begin, end, deadline):
    return max(0, min(end, deadline) - begin)


def account(record):
    submit, wall = duration(record["last_submit"]), duration(record["outer_wall"])
    require(record["window"] == LIMIT, "unchanged deadline")
    calls = record["pages"]
    histories, replays = [], []
    scope = {"history_inside_ns": [0, 0], "replay_inside_ns": 0, "final_inside_ns": 0}
    last, accepted, first_bound = submit, 0, None
    for j, page in enumerate(calls):
        begin, end, elapsed, cpu = page["history"]
        require(last <= begin <= end and end-begin <= elapsed, "history span")
        histories.append((elapsed, cpu))
        earliest, latest = max(last, end-elapsed), begin
        observed_stop = end
        if "replay" in page:
            start, stop, replay_wall, replay_cpu, ok = page["replay"]
            require(start >= end and stop-start == replay_wall >= 0 and j == accepted,
                    "page interval")
            # The request's elapsed clock starts no later than begin, ends
            # no earlier than end and is nested before the replay starts.
            upper = latest = min(begin, start-elapsed)
            require(max(last, end-elapsed) <= upper, "elapsed timer placement")
            if j == 0:
                first_bound = upper
            observed_stop = last = stop
            scope["replay_inside_ns"] += clipped(start, stop, LIMIT)
            replays.append((replay_wall, replay_cpu))
            accepted += int(ok)
        else:
            require(j == len(calls)-1 and j == accepted > 0, "terminal history")
            last = max(last+elapsed, end)
        # These bounds omit any further restrictions on the unknown outer origin.
        for k, edge in enumerate((latest, earliest)):
            scope["history_inside_ns"][k] += clipped(edge, edge+elapsed, LIMIT)
    final_wall, final_cpu, marker, tail = 0, 0, None, None
    if record["final"] is not None:
        start, stop, final_wall, final_cpu, marker = record["final"]
        require(last <= start <= stop <= marker and stop-start == final_wall and accepted == 7,
                "returned confirmation")
        tail = [start-last, final_wall, marker-stop]
        observed_stop = last = marker
        scope["final_inside_ns"] = clipped(start, stop, LIMIT)
    else:
        require(accepted < 7 and not record["credited"], "partial prefix")
    lo, hi = span_bounds(submit, wall, first_bound, last,
                         LIMIT-1 if record["credited"] else None)
    pieces = histories + replays + [(final_wall, final_cpu)]
    wrapper = duration(wall-sum(t for t,_ in pieces))
    unknown_cpu = cpu_difference(record["outer_cpu"], [c for _,c in pieces])
    cpu_by_kind = {}
    amounts = {}
    for name, items in [("history", histories), ("replay", replays), ("final", [(final_wall, final_cpu)])]:
        cpu_by_kind[name] = None if any(c is None for _,c in items) else sum(c for _,c in items)
        amounts[name] = sum(t for t,_ in items)
    amounts["outside"] = wrapper
    cpu_by_kind["outside"] = unknown_cpu
    scope["outer_inside_ns"] = [clipped(f-wall, f, LIMIT) for f in (hi, lo)]
    return dict(inside_window=scope, calls=len(histories), replays=len(replays), imported=accepted,
                last_stage="confirmation" if marker is not None else
                ("history" if len(histories)>len(replays) else "replay"),
                reported_in_window=record["credited"], observed_confirmation_ns=marker,
                clock_origin_bounds_ns=[lo-wall, hi-wall], outer_end_bounds_ns=[lo, hi],
                after_last_record_ns=[lo-observed_stop, hi-observed_stop],
                strict_budget_left_at_outer_end_ns=[LIMIT-1-hi, LIMIT-1-lo],
                post_import_to_marker_ns=tail, wall_ns=amounts, caller_cpu_ns=cpu_by_kind,
                total_wall_ns=wall, total_caller_cpu_ns=record["outer_cpu"])


def project(raw):
    doc = json.loads(raw)
    require(doc["schema"] == "public-v3-signed-confirmation-pressure-v1", "native schema")
    return dict(schema=SCHEMA, report_sha256=hashlib.sha256(raw).hexdigest(),
                phases=[extract(doc, phase) for phase in doc["phases"]])


def matched_prefix(records, phases):
    """Compare equal accepted work. The first observed tail is a scenario, not a deadline."""
    if len(phases) != 2 or not phases[0]["reported_in_window"] or not 0 < phases[1]["imported"] < 7:
        return None
    count = phases[1]["imported"]
    comparison = []
    for window in records:
        rows = window["pages"][:count]
        finish = rows[-1]["replay"][1]
        fetch = sum(row["history"][2] for row in rows)
        apply = sum(row["replay"][2] for row in rows)
        cpus = [row[key][3] for row in rows for key in ("history", "replay")]
        comparison.append(dict(submitted_by_ns=window["last_submit"], history_ns=fetch,
                         replay_ns=apply, unassigned_ns=duration(finish-window["last_submit"]-fetch-apply),
                         paired_cpu_ns=None if None in cpus else sum(cpus), prefix_ns=finish))
    x, y = comparison
    difference = {k: None if None in (x[k], y[k]) else y[k]-x[k] for k in x}
    over = [max(0, difference["prefix_ns"] + limit - (LIMIT-1))
            for limit in phases[0]["outer_end_bounds_ns"]]
    after = [max(0, v-y["history_ns"]-y["unassigned_ns"]) for v in over]
    return dict(accepted=count, prefix_windows=comparison, delta=difference,
                conditional_advance_ns=over,
                conditional_advance_after_free_fetch_and_gaps_ns=after)


def summarize(data):
    require(data["schema"] == SCHEMA, "projection schema")
    phases = [account(item) for item in data["phases"]]
    return dict(report_sha256=data["report_sha256"], diagnostic_only=True, phases=phases,
                matched=matched_prefix(data["phases"], phases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--report", type=Path)
    group.add_argument("--archive", type=Path)
    group.add_argument("--replay", type=Path)
    parser.add_argument("--project", action="store_true", help="emit only the retained numeric projection")
    args = parser.parse_args()
    if args.archive:
        with ZipFile(args.archive) as archive:
            data = project(archive.read("from-zero-native/confirmation/report.json"))
    elif args.report:
        data = project(args.report.read_bytes())
    else:
        data = json.loads(args.replay.read_bytes())
    summary = summarize(data)
    print(json.dumps(data if args.project else summary, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
