"""Compare normal, single-branch, seven-block development replay receipts.

Run `python3 -ISB reconcile.py archive.json.gz native.json.gz`. The inputs are
two trusted projections, never a database or a live chain. The archive provides
artifacts[id].states.{partial,complete} and the first-window observation.
Native rows have one stage, one suffix and two subsequent reopen observations
for each of the cases "one" and "three". The source collector checks original
input identities separately. No timing test, gate replacement or grant.
"""
import argparse
import gzip
import hashlib
import json


def check(ok, field):
    if not ok:
        raise ValueError(field)


def snapshot(d):
    tables = d["tables"]
    encoded = json.dumps(tables, sort_keys=True, separators=(",", ":")).encode()
    check(len(tables) == 19, "table count")
    check(hashlib.sha256(encoded).hexdigest() == d["rows_sha256"], "table directory")
    check(tables["blocks"][0] == len(d["blocks"]), "block count")
    check(tables["events"][0] == len(d["events"]) == d["height"], "event count")
    check(tables["kv"][0] == d["keys"], "active key count")
    return d["schema"], tables


def compare_projection(archived, staged):
    """Typed SQL rows and schema must agree. Physical layout may differ."""
    check(snapshot(archived) == snapshot(staged), "stored rows")
    check({k: v for k, v in archived.items() if k != "raw_sha256"} ==
          {k: v for k, v in staged.items() if k != "raw_sha256"}, "projection")
    return archived["raw_sha256"] == staged["raw_sha256"]


def events(blocks, cuts):
    """Expand strictly increasing published heights into (generation, ordinal)."""
    rows = []
    previous = 0
    for generation, height in enumerate(cuts, 1):
        check(previous < height < len(blocks), "publication boundary")
        for pos in range(previous + 1, height + 1):
            rows.append([generation, pos - previous - 1, 1, blocks[pos][0]])
        previous = height
    return rows


def match_observation(obs, reference, blocks, height, generation):
    """Recompute this fixture's positive-branch depth and cumulative work."""
    check(len(blocks) == 8 and reference["included_height"] == 1, "fixture")
    check(reference["genesis"] == blocks[0][0] and
          reference["included_block"] == blocks[1][0], "inclusion")
    check(int(reference["required_work_delta"], 16) == 12, "development work")
    check(1 <= height <= 7, "observed height")
    depth = height - 1
    delta = blocks[height][1] - blocks[1][1]
    expected = dict(reference, active_generation=generation, observed_height=height,
                    observed_tip=blocks[height][0], depth=depth, work_delta=f"{delta:0128x}",
                    confirmed=depth >= 6 and delta >= 12, finalized=False,
                    reorged=False, execution_authority=False)
    check(obs == expected, "observation")
    return dict(height=height, generation=generation, depth=depth, work_delta=delta,
                confirmed=obs["confirmed"])


def at(rows, clock):
    [row] = [r for r in rows if r["observed_now"] == clock]
    return row


def reconcile(arch, wire_digests, trials):
    """Reconcile one stopped prefix. Never backdate the post-restart result."""
    count = arch["accepted_prefix"]
    check(count in (1, 3) and len(wire_digests) == 7, "prefix")
    check(arch["original_finite_target_met"] is False and
          arch["original_second_confirmation_called"] is False, "original window")
    first = arch["first_observation"]
    clock = first["observed_now"]
    partial = arch["states"]["partial"]
    baseline = arch["states"]["complete"]
    blocks = baseline["blocks"]
    match_observation(first, first, blocks, 7, 1)
    check(partial["height"] == partial["generation"] == 0 and
          partial["blocks"] == blocks[:count + 1], "archived prefix")
    check(baseline["height"] == 7 and baseline["generation"] == 1 and
          baseline["events"] == events(blocks, [7]), "complete baseline")
    case = {1: "one", 3: "three"}[count]
    stage, suffix, again, last = [r for r in trials if r["result"]["case"] == case]
    for row, (start, end, action) in zip(
            [stage, suffix, again, last],
            [(0, count, "stage"), (count, 7, "full"), (7, 7, "observe"), (7, 7, "observe")]):
        r = row["result"]
        check(row["exit"] == 0 and (r["start"], r["end"], r["action"]) ==
              (start, end, action), "process sequence")
        check(r["recovered"] == wire_digests[:start] and
              r["history"] == wire_digests[:end], "packet identity")
    file_equal = compare_projection(partial, stage["db"])
    before = match_observation(at(suffix["result"]["initial_obs"], clock),
                               first, blocks, count, 1)
    check(suffix["db"]["events"] == events(blocks, [count, 7]), "recovery events")
    for row in (suffix, again, last):
        db = row["db"]
        check(snapshot(db)[0] == snapshot(baseline)[0], "schema")
        for key in ("height", "blocks", "keys", "active_kv_sha256", "balances",
                    "nonces", "rewards", "issued"):
            check(db[key] == baseline[key], key)
        compare_projection(suffix["db"], db)
        check(db["generation"] == 2, "continuation generation")
        final = match_observation(at(row["result"]["final_obs"], clock),
                                  first, blocks, 7, 2)
    return {"original_finite_target_met": False, "original_second_confirmation_called": False,
            "staged_rows_equal": True, "staged_file_equal": file_equal,
            "prefix": count, "on_reopen": before, "suffix_packets": 7 - count,
            "after_replay": final, "further_reopens": 2,
            "credited_to_original_window": False, "production_authorization": False}


def report(archive, native):
    return {key: reconcile(item, archive["packet_sha256"], native["rows"])
            for key, item in archive["artifacts"].items()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive")
    cli.add_argument("native")
    args = cli.parse_args()
    with gzip.open(args.archive) as a, gzip.open(args.native) as n:
        print(json.dumps(report(json.load(a), json.load(n)), sort_keys=True, indent=2))
