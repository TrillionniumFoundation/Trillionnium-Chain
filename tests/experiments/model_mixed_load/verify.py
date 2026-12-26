"""Check three 190-block histories, native account deltas and the timing denominators."""
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

import phase
from mixed import (BASE, HERE, ORDER, ROOT, VECTOR, LIBS, compact, digest, dump, prepare,
                   require, sha, source)

MODEL_HEIGHTS = {1, 16, 32, 56, 129, 144, 160, 184}
PROOF = 4 + 3*64*64*4 + 32
EMPTY = 318 + 2 + PROOF
LOADS = (0, 1, 8)


def read(p):
    return json.loads(p.read_bytes())


def eq(x, y, label):
    require(compact(x) == compact(y), label)


def ident(x):
    return isinstance(x, str) and len(x) == 64 and bytes.fromhex(x).hex() == x


def original():
    path = BASE/"observations/history.json"
    require(sha(path) == "770ddcdf6bfe7a76ab229ba50c5fde3100f74af8ba848be7250f5b23e0a94730",
            "prior native history")
    subprocess.run([sys.executable, "-B", str(BASE/"verify.py")], check=True,
                   stdout=subprocess.DEVNULL)
    vector = read(ROOT/VECTOR)
    ref = read(path)
    for i, key in enumerate(("first", "second")):
        eq(ref["rounds"][i]["current"], vector[key]["release"], "prior release")
    return ref


def load_history(folder, level):
    row = read(folder/f"history-{level}.json")
    ids = []
    for i in range(0, 182*level, 512):
        part = read(folder/f"ids-{level}-{i//512}.json")
        require(len(part) == min(512, 182*level-i), "transfer group")
        ids.extend(part)
    row["transfers"] = ids
    return row


def check(row, ref, zero, level):
    eq([row[k] for k in ("profile", "network", "genesis")],
       [ref[k] for k in ("profile", "network", "genesis")], "profile")
    require(row["load"] == level and len(row["rounds"]) == 2, "branch")
    blocks = row["blocks"]
    require(len(blocks) == len(row["accounts"]) == 190, "height")
    tips = [ref["genesis"]]+[x[0] for x in blocks]
    require(len(set(tips)) == 191 and all(map(ident, tips)) and tips[-1] == row["tip"], "tips")
    if not level:
        eq(blocks, ref["blocks"][:190], "empty-calendar control")
        eq(row["rounds"], ref["rounds"][:2], "original control observations")
    txids = list(row["transfers"])
    require(len(txids) == 182*level, "transfers")
    for r, record in enumerate(row["rounds"]):
        start = 128*r
        baseline = ref["rounds"][r]
        for key in ("contribution", "parent", "current", "evidence", "refusal"):
            eq(record[key], baseline[key], "same model evidence")
        require(len(record["events"]) == 4, "model events")
        for event, prior in zip(record["events"], baseline["events"]):
            h, ids, sizes = event
            eq([h, sizes], [prior[0], prior[2]], "model layout")
            require(len(ids) == len(sizes), "model identity count")
            if h != start+56:
                eq(ids, prior[1], "identical intake and evaluator IDs")
            else:
                require((ids != prior[1]) == bool(level), "release sender nonce")
            txids.extend(ids)
        require(len(record["closure"]) == 3, "closure count")
        for sample, prev in zip(record["closure"], baseline["closure"]):
            h = prev[0]
            eq(sample, [h, tips[h], h-6, prev[3], tips[start+48], prev[5], prev[6]],
               "unchanged closed evaluation")
        expected = []
        for depth in (0, 5, 6):
            h = start+56+depth
            expected.append([h, tips[h], h, depth, 2*depth, 12, depth == 6])
        eq(record["release_observations"], expected, "release confirmation")
    require(all(map(ident, txids)) and len(set(txids)) == len(txids)
            == row["transactions"] == 12+182*level, "distinct transactions")
    eq(row["audit"], [182*level, 176*level, (182*level+63)//64], "transfer observations")
    n = [0]
    for h, (_, size) in enumerate(blocks, 1):
        extra = 0 if h in MODEL_HEIGHTS else level
        n.append(n[-1]+extra)
        ref_bytes = ref["blocks"][h-1][1]
        eq(ref_bytes == EMPTY, h not in MODEL_HEIGHTS, "available height")
        eq(size, ref_bytes + 201*extra, "packet bytes")
        base_sender, base_recipient, base_nonce = zero["accounts"][h-1]
        x = n[h]
        expected = [base_sender-300*x+299*n[max(0, h-20)], base_recipient+x, base_nonce+x]
        eq(row["accounts"][h-1], expected, "participant balances and delayed fees")
        require(base_nonce == int(h >= 56)+int(h >= 184), "control nonce")
    eq(n[56], 52*level, "confirmed transfer prefix at 62")
    eq(n[184], 176*level, "eligible prefix at 190")
    wire = sum(s for _,s in blocks)
    eq(wire, row["wire_bytes"], "wire total")
    eq(wire, 190*EMPTY+6424+24+182*level*201, "closed byte identity")
    return dict(transfers_included=182*level, transfers_confirmed_at_190=176*level,
                transfer_tail=6*level, additional_signed_bytes=199*182*level,
                packet_bytes=wire, fixed_proof_bytes=190*PROOF, empty=sum(s==EMPTY for _,s in blocks),
                bytes_per_included_transaction=round(wire/len(txids), 3),
                distinct_releases=2, first_confirmed=62, second_confirmed=190,
                between_confirmations_logical_s=1280, implied_newly_eligible_in_interval=124*level,
                implied_interval_eligible_transfers_per_logical_s=round(124*level/1280, 8),
                confirmed_transfers_at_end_per_logical_s=round(176*level/1900, 8),
                fraction_packet_bytes_proof=round(190*PROOF/wire, 8))


def clock(item, row, trial, data):
    owner, level = ORDER[trial-1]
    eq([row["trial"], row["producer"], row["load"], item["producer"], row["exit"],
        row["stderr_bytes"]], [trial, owner, level, owner, 0, 0], "trial identity")
    eq(digest(compact({**data, **item}).encode("ascii")), row["stdout_sha256"], "native stdout")
    replay, audit_end, wall = item["replay_ns"], item["elapsed_ns"], row["process_ns"]
    stages = item["timings_ns"]
    require(len(stages) == 190 and all(len(r) == 5 and all(type(x) is int and x > 0 for x in r)
                                     for r in stages), "stage timing")
    signing = item["signing_ns"]
    require(signing >= 0 and (signing == 0) == (level == 0), "signing")
    require(sum(map(sum, stages)) + signing <= replay <= audit_end < wall, "elapsed")
    samples = item["samples_ns"]
    eq([k for k, _ in samples], [62,190], "reopen points")
    for h, stamp in samples:
        require(sum(map(sum, stages[:h-1])) <= stamp <= replay-sum(map(sum, stages[h:])),
                "checkpoint")
    require(samples[0][1] < samples[1][1], "monotone clock")
    stage_totals = list(map(sum, zip(*stages)))
    return dict(trial=trial, producer=owner, load=level, replay_ns=replay, audit_ns=audit_end-replay,
                process_ns=wall, signing_ns=signing, stage_ns=stage_totals,
                admission_pair_ns=stage_totals[1]+stage_totals[3],
                model_block_stage_ns=sum(sum(stages[h-1]) for h in MODEL_HEIGHTS),
                otherwise_empty_stage_ns=sum(sum(stages[h-1]) for h in range(1,191)
                                             if h not in MODEL_HEIGHTS),
                between_reopens_ns=samples[1][1]-samples[0][1],
                included_transfers_per_replay_s=round(182*level*1e9/replay, 5),
                confirmed_transfers_per_process_s=round(176*level*1e9/wall, 5))


def groups(records):
    comparisons = []
    for i in range(0, len(records), 3):
        batch = {x["load"]: x for x in records[i:i+3]}
        checks = {x["producer"] for x in batch.values()}
        require(len(checks) == 1 and set(batch) == set(LOADS), "matched load triplet")
        for n in (1, 8):
            before, after = batch[0], batch[n]
            delta = {k: after[k]-before[k] for k in (
                "replay_ns", "admission_pair_ns", "otherwise_empty_stage_ns",
                "model_block_stage_ns", "between_reopens_ns")}
            comparisons.append(dict(control=before["trial"], treatment=after["trial"], load=n,
                                    delta=delta))
    by_load = {}
    for n in LOADS:
        runs = [r for r in records if r["load"] == n]
        values = {}
        for key in ("replay_ns", "signing_ns", "audit_ns", "process_ns", "between_reopens_ns",
                    "included_transfers_per_replay_s", "confirmed_transfers_per_process_s"):
            numbers = [r[key] for r in runs]
            values[key] = [min(numbers), median(numbers), max(numbers)]
        values["pooled_admission_pair_share"] = round(
            sum(r["admission_pair_ns"] for r in runs)/sum(r["replay_ns"] for r in runs), 6)
        by_load[n] = values
    return comparisons, by_load


def verify(folder):
    prior = prepare()
    meta = read(folder/"receipts.json")
    eq(meta["generated_sha256"], digest(source().encode()), "compiled caller")
    eq(meta["source_sha256"], {n:sha(HERE/n) for n in ("mixed.py","mixed.rs")}, "scripts")
    for field in ("flags", "helper_sha256", "node_profile"):
        eq(meta[field], prior[field], "reference profile")
    require(set(meta["linked_sha256"]) == set(LIBS) and
            all(ident(v) for v in meta["linked_sha256"].values()) and ident(meta["binary_sha256"]),
            "libraries")
    if meta["exact_prior_artifacts"]:
        eq(meta["linked_sha256"], prior["linked_sha256"], "exact prior libraries")
        eq(meta["rustc"], prior["rustc"], "original compiler")
    if folder.resolve() == (HERE/"observations").resolve():
        require(meta["exact_prior_artifacts"] is True, "retained library mode")
        require(sha(folder/"receipts.json") ==
                "40cea5ab18889e0586b47ef68afdbc8380cf0e9979031e2adb0408a0bd7656c5",
                "retained process receipts")
    expected = ({"receipts.json"} | {f"history-{n}.json" for n in LOADS} |
                {f"run-{i+1}.json" for i in range(len(ORDER))} |
                {f"ids-{n}-{j//512}.json" for n in LOADS for j in range(0,182*n,512)})
    require({f.name for f in folder.iterdir()} == expected, "observation inventory")
    ref = original()
    histories = {n:load_history(folder, n) for n in LOADS}
    branches = {n:check(h, ref, histories[0], n) for n, h in histories.items()}
    require(len(set(h["tip"] for h in histories.values())) == 3, "distinct branches")
    require(len(meta["runs"]) == len(ORDER), "complete order")
    trials = [clock(read(folder/f"run-{k}.json"), r, k, histories[r["load"]])
              for k, r in enumerate(meta["runs"], 1)]
    comparisons, values = groups(trials)
    return dict(branches=branches, runs=trials, comparisons=comparisons, phase_screen=phase.inspect(),
                by_load_min_median_max=values,
                distinct_confirmed_releases=2, independent_training_gain=None,
                production=False, useful_updates_per_second=None)


if __name__ == "__main__":
    require(len(sys.argv) <= 2, "at most one observations folder")
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE/"observations"
    print(dump(verify(folder)), end="")
