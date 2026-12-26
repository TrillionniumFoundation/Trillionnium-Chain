"""Offline readback. Does not regenerate native packets or validate signatures."""
import argparse
import json
import re
from pathlib import Path

from run import HERE, ROOT, VECTOR, LIBS, digest, dump, inputs, require

ORDER = ("legacy", "authenticated_v1", "authenticated_v1", "legacy")
KEYS = ("first", "second", "neutral")
PROOF = 4 + 3 * 64 * 64 * 4 + 32
EMPTY = 318 + 2 + PROOF


def is_id(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def integer(n):
    return type(n) is int and n > 0


def eq(a, b, msg):
    require(dump(a) == dump(b), msg)


def history(data, vector):
    eq(data["profile"], "linear-model-evolution-dev-v5", "profile")
    eq(data["network"], vector["context"]["network"], "network")
    require(len(data["rounds"]) == 3, "round count")
    sizes = [EMPTY] * 318
    blocks = data["blocks"]
    require(len(blocks) == len(sizes), "full chain")
    ids = [data["genesis"]] + [block for block, _ in blocks]
    require(all(map(is_id, ids)) and len(set(ids)) == len(ids), "unique blocks")
    eq(data["tip"], ids[-1], "tip")
    tx = []
    total = 0
    for i, name in enumerate(KEYS):
        ref = vector[name]
        row = data["rounds"][i]
        start = i * 128
        score = (200000, 40000, 0)[i]
        eq(row["contribution"], ref["contribution"], "witness identity")
        genesis_model = vector["context"]["params"]["factor_genesis_artifact"]
        parent = vector[KEYS[i - 1]]
        eq(row["parent"], genesis_model if i == 0 else parent["release"], "parent")
        raw = bytes.fromhex(ref["payload"])
        eq(raw[:6].hex(), "494c46330300", "ILF3")
        eq([raw[10 + j * 32:42 + j * 32].hex() for j in range(6)],
           [vector["context"]["family"], row["parent"], parent["artifact"] if i else genesis_model,
            ref["artifact"], ref["update"], row["contribution"]], "ILF3 references")
        eq(int.from_bytes(raw[234:242], "little"), i, "generation")
        model = bytes.fromhex(ref["model"])
        eq([len(model), model[46], raw[6]], [7758, ref["mask"], ref["mask"]], "ILM3 graph")
        eq(row["current"], vector[KEYS[min(i, 1)]]["release"], "adopted state")
        eq(row["evidence"][:3], [[3, 24, 200000], [24, 25, 40000], [25, 25, 0]][i],
           "fixed control scores")
        require(len(row["evidence"]) == 4 and is_id(row["evidence"][3]), "evidence")
        eq([ref["correct"], ref["score"]], row["evidence"][1:3], "public control")
        layout = [(1, [159 + len(bytes.fromhex(ref["payload"]))]), (16, [255, 255]),
                  (32, [327, 327])]
        if i < 2:
            layout.append((56, [344]))
        eq(len(row["events"]), len(layout), "event count")
        for (offset, lengths), (at, names, actual) in zip(layout, row["events"]):
            eq([at, actual], [start + offset, lengths], "inclusion and wire lengths")
            require(len(names) == len(lengths) and all(map(is_id, names)), "transaction identity")
            tx.extend(names)
            total += sum(lengths)
            sizes[at - 1] += sum(lengths) + 2 * len(names)
        close = row["closure"]
        require(len(close) == 3 and is_id(close[0][3]), "closure observations")
        for offset, sample in zip([48, 54, 62], close):
            at = start + offset
            eq(sample, [at, ids[at], at - 6, close[0][3], ids[start + 48], offset >= 54, score],
               "same closure and confirmed prefix")
        expected = []
        if i < 2:
            for depth in (0, 5, 6):
                at = start + 56 + depth
                expected.append([at, ids[at], at, depth, depth * 2, 12, depth == 6])
        eq(row["release_observations"], expected, "release observation")
        eq(row["refusal"], None if i < 2 else "PUBLIC_EVAL_ADOPTION", "neutral control")
    eq([len(tx), len(set(tx)), data["transactions"]], [17, 17, 17], "transaction count")
    eq([length for _, length in blocks], sizes, "packet bytes")
    eq(data["wire_bytes"], sum(sizes), "wire total")
    return dict(packets=len(sizes), empty=sum(s == EMPTY for s in sizes), packet_bytes=sum(sizes),
                proof_bytes=len(sizes) * PROOF, signed_bytes=total, txs=len(tx),
                candidates=3, distinct_confirmed_releases=2, retained=1, independent_gain=None,
                final_use=None, production=False)


def timing(data, trial, item, row):
    producer = ORDER[trial - 1]
    eq([row["trial"], row["owner"], row["exit"], row["stderr_bytes"], item["producer"]],
       [trial, producer, 0, 0, producer], "producer order")
    t = item["timings_ns"]
    require(len(t) == 318 and all(len(r) == 5 and all(map(integer, r)) for r in t), "clock stages")
    times = item["samples_ns"]
    eq([h for h, _ in times], [62, 190, 318], "reopen heights")
    elapsed = item["elapsed_ns"]
    require(integer(elapsed) and integer(row["process_wall_ns"])
            and sum(map(sum, t)) <= elapsed < row["process_wall_ns"], "wall clock")
    previous = 0
    for h, stamp in times:
        require(integer(stamp) and previous < stamp <= elapsed, "checkpoint clock")
        require(sum(map(sum, t[:h - 1])) <= stamp <= elapsed - sum(map(sum, t[h:])), "timing bounds")
        previous = stamp
    raw = json.dumps({**data, **item}, sort_keys=True, separators=(",", ":")) + "\n"
    eq(digest(raw.encode("ascii")), row["stdout_sha256"], "original stdout")
    return dict(producer=producer, total_ns=elapsed, process_ns=row["process_wall_ns"],
                checkpoints_ns=times, stage_ns=list(map(sum, zip(*t))))


def verify(base):
    meta = json.loads((base / "receipts.json").read_text())
    eq(meta["source_sha256"], inputs(ROOT, HERE), "source bytes")
    p = meta["node_profile"]
    eq([p["opt_level"], p["debug_assertions"], p["overflow_checks"], p["test"]],
       ["3", True, True, False], "profile")
    require(set(meta["linked_sha256"]) == set(LIBS), "library inventory")
    require(all(map(is_id, [*meta["linked_sha256"].values(), meta["binary_sha256"],
                            meta["helper_sha256"]])), "build digests")
    data = json.loads((base / "history.json").read_text())
    per_run = history(data, json.loads((ROOT / VECTOR).read_text()))
    eq(len(meta["runs"]), len(ORDER), "trials")
    runs = [timing(data, n, json.loads((base / f"run-{n}.json").read_text()), row)
            for n, row in enumerate(meta["runs"], 1)]
    return dict(per_run=per_run, distinct_histories=1, runs=runs, useful_updates_per_s=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", nargs="?", type=Path, default=HERE / "observations")
    target = parser.parse_args().observations.resolve()
    summary = verify(target)
    if target == (HERE / "observations").resolve():
        eq(summary, json.loads((HERE / "summary.json").read_text()), "retained summary")
    print(dump(summary), end="")
