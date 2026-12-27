"""Audit finite progress, logical updates and monetary flows of the V10b signed run."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from growth_sources import REV, TREE, inspect
from intervals import Trace, need

HERE = Path(__file__).resolve().parent
METER = HERE.parent / "v10b_growth_metering"
sys.path.insert(0, str(METER))
import meter  # reuse the archived service, selector and harness checks

PINS = {
    "v10b_growth_metering/record_tmpfs.json":
        "f6a92586155d58876fadcbee088fb7bb4155d2f46d91766e3dc0d58ef56d97c1",
    "v10b_growth_metering/root_tmpfs.json":
        "afaf98ec0ea940c3e29f7cf9910eee8d91de2728a2676958bba013cc0eca3bae",
    "v10b_growth_readback/tmpfs.json":
        "921e6196c08c1bdd84420499f3dae4fe19717b69b54b548669a1435ebd610375",
}
SECOND = 10**9
SPANS = [6, 60, 160, 800, 1800, 3600]
WEIGHTS = ["signed", "account_keys", "other_keys", "depth_screen", "reward_credited"]
FIELDS = ["height", *WEIGHTS, "fee_units", "new_reward", "locked", "account_balance"]


def inputs():
    items = []
    for rel, digest in PINS.items():
        data = (HERE.parent / rel).read_bytes()
        need(sha256(data).hexdigest() == digest, "input " + rel)
        items.append(json.loads(data))
    return items


def link(run, root, db):
    stats = meter.report(run)
    need(stats["medium"] == "tmpfs" and stats["growth_case_passed"], "trial")
    raw = meter.unpack(run["exported"])
    ex = json.loads(raw)
    markers = meter.parts(meter.unpack(run["events"]))
    log = meter.unpack(run["log"]).decode().splitlines(keepends=True)
    heights = [*range(16, 257, 16), 257]
    observations = []
    need(ex["git_head_at_execution"] == root["git_head_at_execution_as_reported"] == REV
         and ex["git_tree_at_execution"] == root["git_tree_at_execution_as_reported"] == TREE
         and root["result"] == "PASS", "revision and current-root result")
    need(sha256(raw).hexdigest() == db["export_sha256"] == root["native_json_sha256"]
         and root["database_files"] == {"native.sqlite": dict(bytes=db["bytes"], sha256=db["db_sha256"])}
         and root["encoded_commitment"] == ex["encoded_commitment"], "export and database")
    need(ex["after_reopen"] == ex["before_reopen"] ==
         dict(tip=db["native_tip"], generation=257, state_root=db["native_root"])
         and db["native_root"] == root["state_root"] and db["native_tip"] == root["tip"],
         "agreement through recovery")
    need(ex["blocks"] == root["height"] == db["block_count"] - 1 == 257 and
         len(db["rows"]) == 258 and len(db["updates"]) == 257 and db["snapshots"] == 65
         and db["active_keys"] == root["actual_state_keys"] == 65562
         and root["actual_accounts"] == ex["active_permanent_accounts"] == 65537
         and ex["created_by_signed_transfers"] == 65533 and ex["initial_accounts"] == 4
         and ex["sender_nonces"] == [16384,16383,16383,16383]
         and ex["observation"]["complete_state_required"]
         and not ex["production_activation"] and not ex["bounded_witness_qualified"], "scope")
    for event, h in zip(markers[:-1], heights, strict=True):
        line = log[event["index"]]
        need(event["bytes"] == len(line.encode()), "line bytes")
        if h == 257:
            need(json.loads(line.split("native-growth-reference ", 1)[1]) == ex, "terminal line")
        else:
            progress = json.loads(line.split("native-growth-progress ", 1)[1])
            need(progress["height"] == h and progress["active_accounts"] == db["rows"][h][1],
                 "visible height and active accounts")
        observations.append((h, event["elapsed_ns"]))
    return stats["service"], observations


def ledger(db, root):
    # Independent direct count and reverse accounting from retained post-state totals.
    genesis = [0, 4, 5, 40000000, 0, 0]
    need(db["rows"][0] == genesis, "initial state")
    fee = 100 + (4+32+32+3*8+1+2+40+64)
    rewards = [0]
    issued = 40000000
    payments = [0]
    ledger_rows = []
    for h, (row, changed) in enumerate(zip(db["rows"][1:], db["updates"], strict=True), 1):
        old, new = db["rows"][h-1], row
        amount = new[1] - old[1]
        need(new[0] == h and amount == new[5] - old[5] ==
             (256 if h <= 255 else 252 if h == 256 else 1), "recipient and nonce growth")
        payments.append(amount)
        account_keys = amount + min(4, amount)
        other_keys = 2 + int(h > 20)
        need(changed == account_keys + other_keys and new[2] == 5 + min(h, 20), "delta keys")
        matured = rewards[h-20] if h > 20 else 0
        reward = new[4] - old[4] + matured
        charge = reward - 1000
        issued += 1000
        need(charge == amount*fee and new[3] == old[3] - charge + matured
             and new[3] + new[4] == issued, "fee and maturity conservation")
        rewards.append(reward)
        eligible_delta = payments[max(0, h-6)]
        ledger_rows.append([h, amount, account_keys, other_keys, eligible_delta, matured,
                            charge, reward, new[4], new[3]])
    commitment = root["commitment"]
    need(commitment["reward_balance"] == sum(rewards[-20:]) == db["rows"][-1][4] and
         commitment["account_balance"] == db["rows"][-1][3] and
         commitment["escrow_balance"] == 0 and commitment["issued"] == issued, "terminal totals")
    return ledger_rows


def aggregate(rows):
    return {k: sum(r[i] for r in rows) for i, k in enumerate(FIELDS) if 1 <= i <= 7}


def curves(rows, marks, end):
    out = {}
    for label, lag, seen in [("observer", None, True), ("native_no_lag_cap", None, False),
                             ("native_lag_0s", 0, False), ("native_lag_6s", 6*SECOND, False),
                             ("native_lag_60s", 60*SECOND, False)]:
        windows = {}
        shortest = {}
        for i, metric in enumerate(WEIGHTS, 1):
            trace = Trace(end, [r[i] for r in rows], marks, lag, observed=seen)
            windows[metric] = {str(s): trace.scan(s * SECOND) for s in SPANS}
            if metric in ("signed", "depth_screen"):
                shortest[metric] = {str(k): trace.guarantee(k) for k in [1, 256, 4096, 64000, 65533]}
        out[label] = dict(windows=windows, guarantee_ns=shortest)
    return out


def report():
    run, root, db = inputs()
    service, marks = link(run, root, db)
    rows = ledger(db, root)
    totals = aggregate(rows)
    need(totals["signed"] == 65533 and totals["depth_screen"] == 64256, "terminal split")
    end = service["elapsed_ns"]
    spans = []
    previous = t0 = 0
    for h, t in marks:
        spans.append(dict(first=previous+1, last=h, received_ns=t, span_ns=t-t0,
                          **aggregate(rows[previous:h])))
        previous, t0 = h, t
    outcome = dict(rev=REV, evidence=PINS, release_selector_index=539, ci_shell_line=516,
                   observer_horizon_ns=end, service=service, markers=spans, totals=totals,
                   logical_delta_keys=sum(db["updates"]), final_outstanding=db["rows"][-1][4],
                   ledger_issued=root["commitment"]["issued"], balance=db["rows"][-1][3],
                   principal=totals["signed"], sender_debits=totals["signed"]+totals["fee_units"],
                   depth_short=totals["signed"]-totals["depth_screen"],
                   customer_submissions=None, work_qualified=None, observed_positive_receipts=None,
                   external_payments=None, training_updates=None, production=False)
    return outcome, rows, curves(rows, marks, end)


def outputs(repo):
    result, rows, service = report()
    files = {"summary.json": result, "windows.json": service}
    if repo:
        files["sources.json"] = inspect(repo)
    data = {k: json.dumps(v, sort_keys=True, indent=2)+"\n" for k, v in files.items()}
    data["heights.tsv"] = "\t".join(FIELDS)+"\n"+"".join(
        "\t".join(map(str, row))+"\n" for row in rows)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="local repository containing the pinned Git objects")
    parser.add_argument("--emit", action="store_true", help="create previously absent results")
    opt = parser.parse_args()
    need(not opt.emit or opt.repo, "source check required to emit")
    files = outputs(opt.repo)
    for name, data in files.items():
        file = HERE / name
        if opt.emit:
            with file.open("x") as f:
                f.write(data)
        need(file.read_bytes() == data.encode(), name)
    print(json.dumps(dict(replay=sorted(files), source_checked=bool(opt.repo),
                          totals=json.loads(files["summary.json"])["totals"])))
