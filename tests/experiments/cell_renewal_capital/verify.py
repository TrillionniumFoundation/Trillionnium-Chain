"""Trace measured one-run cash events, then model new obligations on repeated calendars."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import capital as c
import rotate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAYMENT = HERE.parent / "cell_service_payment"
TERMS = HERE.parent / "cell_provider_terms"
REFERENCE = ROOT / "formal/pon-nakamoto-v1"
PINS = {
    TERMS / "terms.py": "ea66c8b297695af2f22ab3090e22e53d0304b4d5b0421a84c5c3f494ed4aa908",
    TERMS / "accounting.py": "e48f1428033944279d286ad6b7d2ec53b9ccc3050b64f7d4deec1d40d4443522",
    TERMS / "result.json": "fcefcfb45c90fbd698d435ca98c1795c418ea7300a88eb69a13c30e38593fc46",
}


def require(ok, name):
    if not ok:
        raise ValueError(name)


def call(cwd, *args):
    return subprocess.check_output([sys.executable, "-B", *args], cwd=cwd)


def inputs():
    for path, digest in PINS.items():
        require(sha256(path.read_bytes()).hexdigest() == digest, "single-period source")
    raw = call(TERMS, "terms.py")
    require(raw == (TERMS / "result.json").read_bytes(), "single-period measurements")
    profile = json.loads((ROOT/"config/pon/devnet-v1.json").read_bytes())
    ledger = json.loads((ROOT/"config/pon/ledger-v1.json").read_bytes())
    require(profile["not_mainnet"] and not profile["production_activation"] and
            profile["reward_maturity_blocks"] == c.MATURITY and
            profile["genesis_funding_units_per_account"] == c.INITIAL and
            profile["confirmation_depth"] == 6, "dev profile")
    fees = {}
    for tag, name in ((1, "transfer"), (2, "reserve_task"), (4, "record_receipt"), (5, "accept_task")):
        row, = (item for item in ledger["commands"] if item["tag"] == tag)
        require(row["name"] == name, "native tag")
        length = 159 + row["fixed_payload_bytes"]
        fees[tag] = row["base_fee_units"] + profile["byte_fee_units"] * length
    require(fees == {1: c.TRANSFER, 2: c.RESERVE, 4: c.FEE, 5: c.FEE}, "fee table")
    observed = json.loads(raw)
    source = call(PAYMENT, "-c", "import settle,sys; sys.stdout.buffer.write(settle.program())")
    mine = source.split(b"fn mine(", 1)[1].split(b"\n}", 1)[0]
    require(mine.count(b"public(3)") == 2 and b"public(1)" not in mine and b"public(0)" not in mine,
            "separate development producer")
    return observed, fees


def matches(observed):
    cells = set()
    positive = withheld = snapshots = 0
    for name in sorted((PAYMENT/"records").glob("case-*.json")):
        run = json.loads(name.read_bytes())
        w, p = run["width"], run["price"]
        service = run["service"]
        if run["gap"]:
            withheld += 1
            require(service["settlement"] is None, "no renewal inference on held obligations")
            continue
        positive += 1
        cells.add((p, w))
        sponsor, provider, producer = c.service(w, price=p)
        require([sum(v for _, v in account) for account in (sponsor, provider, producer)]
                == list(c.net(p)), "complete accounting")
        require(sum(c.net(p)) == 0, "closed fee-component ledger")
        require(service["before"] == [c.INITIAL+sponsor[0][1], c.INITIAL], "funding")
        key = f"{p}-{w}"
        accepted = observed["native_payment_records"]["observed_by_price_width"][key]
        require([t-1 for t, delta in provider if delta > 0] ==
                accepted["confirmed_acceptance_heights"], "credit policy basis")
        for step in service["settlement"]["steps"]:
            h = step["observation"]["height"]
            s = sum(v for t, v in sponsor if t <= h)
            # Actual account credits at inclusion. The liquidity model waits seven heights.
            r = sum(v for t, v in provider if t - 7*int(v > 0) <= h)
            require(step["now"] == [c.INITIAL+s, c.INITIAL+r], "native block-end balances")
            snapshots += 1
    require((len(cells), positive, withheld, snapshots) == (18, 36, 4, 366), "coverage")
    return dict(price_width_cells=len(cells), positive=positive, withheld=withheld,
                block_end_snapshots=snapshots), sorted(cells)


def supplier():
    expr = ("import service_work_settlement_v1 as s,json; "
            "print(json.dumps(s.supply_observation(s.demo_case()[0],[],height=3)))")
    out = json.loads(call(REFERENCE, "-c", expr))
    expected = dict(supplied_contracts=0, actual_demand_verified=False, fresh_work_supply_verified=False,
                    native_funding_verified=False, liveness_qualified=False, synthetic_fill_authorized=False,
                    additional_consensus_credit=0, qualification="HOLD")
    require(all(out[k] == val for k, val in expected.items()), "empty reference supply")
    return expected


def run():
    observed, fees = inputs()
    counts, cells = matches(observed)
    assignments = json.loads(call(TERMS, "-c",
        "import accounting,json; print(json.dumps(list(accounting.partitions())))"))
    require(len(assignments) == 15, "assignments")
    static = c.closing_candidates(assignments)
    require(static == [dict(owners=[0]*4, price=324, return_units=4420)], "static boundary")
    return dict(schema=1, measured=counts, payment_source=observed["inputs"],
                development_fees_by_tag=fees, empty_work_reference=supplier(),
                counterfactual=dict(
                    finite_openings_order=["sponsor", "provider", "producer"],
                    no_refill_16_terms={f"{p}-{w}": c.finite_groups(p, w) for p, w in cells},
                    fixed_assignments_covering_all_parties_by_one_fee_return=static,
                    cycles_by_settlement_width={w: c.renewal(w) for w in c.WIDTHS},
                    operator_rotation=rotate.summary()),
                production=False, paid_successor_observed=False, operating_costs_observed=False,
                producer_transfer_observed=False, new_native_executions=0)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
