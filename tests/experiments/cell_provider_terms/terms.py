"""Recheck two disjoint ledgers and the separate conditional work-accounting demo."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from accounting import FEE, SINGLE, funded_height, model, packed, required

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAY = HERE.parent / "cell_service_payment"
FUND = HERE.parent / "cell_funding_pipeline"
FORMAL = ROOT / "formal/pon-nakamoto-v1"
PINS = {
    PAY / "records/meta.json": "c6c005dbc0bc6eac62b9a22b901a8b979b3a54e78dc2e9e29b668aa504671d68",
    PAY / "verify.py": "bae8e3bf1db629a3518ebbb2d7cd9b1b5e3fc8bb2635fc92613b901a6126c73e",
    FUND / "observations/metadata.json": "30d551f35b1195f7ca084d760d02622e2821e8454468c43cca5091f2929c8c7b",
    FUND / "account.py": "eae19fe837ba669a9833a040cfa10f21ba3ce3e1b69ca4c485f2fa9c2c216b2b",
    ROOT / "trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs":
        "86365541647e8ded120c87c43959074578ad78c933baeab4e4b0b9387b2c5059",
    ROOT / "trillionnium/crates/trnm-service-settlement/src/native_budget.rs":
        "ca9cbdcf910d777d703793fcb0667426f3003c7c76b4c99feb750dc01815fe81",
    FORMAL / "service_work_settlement_v1.py": "e9fcb38c6f964678fb24de545a65085ab8dbdf6eb4b470aefc98626dfe05e899",
}


def check(condition, label):
    if not condition:
        raise ValueError(label)


def upstream(path):
    return json.loads(subprocess.check_output([sys.executable, "-B", path.name], cwd=path.parent))


def payments():
    report = upstream(PAY / "verify.py")
    check(report == json.loads((PAY / "summary.json").read_bytes()), "payment summary")
    source = subprocess.check_output([sys.executable, "-B", "-c",
                                      "import settle,sys; sys.stdout.buffer.write(settle.program())"],
                                     cwd=PAY)
    check(source.count(b"let until = 50u64;") == 1 and source.count(b"deadline: 40,") == 2
          and source.count(b"assert!(node.active().unwrap().1 < 35);") == 1, "fixture windows")
    counts, measured, budgets = Counter(), {}, {}
    for path in sorted((PAY / "records").glob("case-*.json")):
        row = json.loads(path.read_bytes())
        service = row["service"]
        p, w = row["price"], row["width"]
        amounts = [p, p, p, 400]
        charges = service["charged"]["budgets"]
        check(sum(x["resource_charge"][1] for x in charges) == 11718, "byte blocks")
        counts["original_cases"] += 1
        if row["gap"]:
            check(service["settlement"] is None and service["end"] == service["before"]
                  and service["reads"] == [7, 8, 9, 11, 12, 13, 14, 15], "missing read")
            counts["gap_cases"] += 1
            counts["withheld_claims"] += len(charges)
            budgets[p] = sum(b["committed_units"] for b in charges)
            continue
        base = service["before"][1]
        steps = service["settlement"]["steps"]
        first_ok = [None] * 8
        included = [item[0] for item in steps[-1]["observation"]["items"]]
        check(tuple(included) == packed(w), "retained inclusions")
        for step in steps:
            h = step["observation"]["height"]
            for i, item in enumerate(step["observation"]["items"]):
                if item[4] and first_ok[i] is None:
                    first_ok[i] = h
        check(first_ok == [x+6 for x in included], "individual confirmations")
        # The records hold block-end snapshots, not within-block low balances.
        end_only = max(0, max(base - s["now"][1] for s in steps))
        profile = dict(block_end_deficit=end_only, confirmed_acceptance_heights=first_ok[1::2])
        key = f"{p}-{w}"
        check(measured.setdefault(key, profile) == profile, "backend match")
        check(service["end"][1] - base == sum(amounts) - 4*FEE, "single provider")
        check(max(included[::2]) < min(first_ok[1::2]), "all fees precede first confirmation")
        counts["settled_cases"] += 1
        counts["post_service_block_end_snapshots"] += len(steps)
        counts["paid_claims"] += len(service["settlement"]["payments"])
        counts["payments_reread"] += len(row["reopened"]["payments"])
    check((len(measured), counts["paid_claims"], counts["withheld_claims"]) == (18, 144, 16),
          "case coverage")
    floats = {}
    for key in measured:
        p, w = map(int, key.split("-"))
        floats[key] = {policy: required(SINGLE, p, packed(w), policy)[0]
                       for policy in ("ordered", "prior_block", "confirmed")}
    return (dict(counts=counts, observed_by_price_width=measured,
                 committed_per_gap_run_by_member_price=budgets),
            floats)


def funding():
    report = upstream(FUND / "account.py")["total"]
    dispatch, sensitivity = Counter(), {}
    records = []
    assigned = unused = 0
    for path in sorted((FUND / "observations").glob("*.jsonl")):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            q, s = row["width"], row["spare"]
            m = {14: 3, 16: 2, 18: 1, 19: 0}[row["cut"]]
            records.append((q, s, m))
            local = row["local"]
            h = funded_height(q, s, m, 0)
            check(local["admit"] is (h <= 14), "funding calendar")
            if local["admit"]:
                seen = local["observations"][-1]["height"]
                check(h == seen and len(local["repair"]) == m, "joint readiness")
                dispatch[seen] += 1
            assigned += len(local["repair"])
            unused += len(local["transactions"]) - 4 - len(local["repair"])
    check((len(records), sum(dispatch.values()), assigned, unused) ==
          (report["cases"], report["complete"], report["active_tasks"], report["unused"]),
          "funding totals")
    for d in range(9):
        timings = [funded_height(*case, d) for case in records]
        sensitivity[d] = dict(by_14=sum(h <= 14 for h in timings), by_7=sum(h <= 7 for h in timings))
    return (dict(cases=len(records), admitted_by_height=dispatch, held=report["cases"]-report["complete"],
                 repairs_assigned=assigned, unassigned_extras=unused,
                 beneficiary_payments_measured=False, longest_checked_horizon=6),
            sensitivity)


def evaluation():
    demo = upstream(FORMAL / "service_work_settlement_v1.py")
    check(demo["qualification"] == "HOLD", "formal scope")
    rows = {}
    expected = {
        "no-update": ("NoUpdate", 7, 0, False),
        "retention-regression": ("NoUpdate", 7, 0, False),
        "improved": ("MeasuredImprovement", 7, 11, False),
        "unknown": (None, 0, 0, True),
        "invalid": (None, 0, 0, False),
    }
    for kind, f in demo["scenarios"].items():
        values = (f["decision"], f["conditional_base_fee_units"],
                  f["conditional_improvement_bonus_units"], f["original_reservations_retained"])
        check(values == expected[kind] and f["additional_consensus_credit"] == 0, "conditional fees")
        check(all(f[k] is False for k in ("native_funding_verified", "external_payment_executed",
              "production_activation", "model_adoption_authorized", "resource_cost_certified")),
              "no execution authority")
        rows[kind] = dict(status=f["status"], decision=values[0], conditional_base=values[1],
                          conditional_bonus=values[2], reserved=values[3])
    check(set(rows) == set(expected), "formal scenario coverage")
    return rows


def run():
    for path, digest in PINS.items():
        check(sha256(path.read_bytes()).hexdigest() == digest, "input revision " + path.name)
    measured, floats = payments()
    dispatch, timing = funding()
    return dict(schema=1, inputs="52b07aa6729da9f8094e43799d4a767fb3207ec6",
                native_payment_records=measured, funding_only_records=dispatch,
                synthetic_evaluation_without_external_payment=evaluation(),
                counterfactual=dict(floats_for_observed_calendars=floats,
                                    funding_ready_by_extra_delay_per_wave=timing,
                                    owners_and_delay=model()),
                measured_market_cost=None, market_price=None, production=False)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
