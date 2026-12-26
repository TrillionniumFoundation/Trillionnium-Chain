"""Recompute fees, balances, release observations, journal identities and restart receipts."""
from collections import Counter
import json
from pathlib import Path
import sys
from settle import HERE, ROOT, program, require, sha


def load(p):
    return json.loads(p.read_bytes())


def ident(s):
    return isinstance(s, str) and len(s) == 64 and bytes.fromhex(s).hex() == s


def expected_cases():
    # Independent enumeration. The boundary controls share two service widths.
    for backend in ("authenticated", "growth"):
        for v in [200, 323, 324, 325, 343, 344, 400]:
            for w in [1, 2, 4, 8]:
                if w in (1, 8) or v in (200, 324):
                    yield backend, v, w, 0
        yield backend, 200, 8, 10
        yield backend, 400, 8, 10


def tariffs():
    cfg = load(ROOT / "config/pon/devnet-v1.json")
    ledger = load(ROOT / "config/pon/ledger-v1.json")
    require(cfg["not_mainnet"] is True and cfg["production_activation"] is False, "development")
    require([cfg[k] for k in ("genesis_funding_units_per_account", "confirmation_depth",
                               "confirmation_work_multiplier", "byte_fee_units")] ==
            [10_000_000, 6, 6, 1], "pinned settings")
    fees = []
    for tag, name, wire_size in ((2, "reserve_task", 239), (4, "record_receipt", 223),
                                 (5, "accept_task", 223)):
        command, = [c for c in ledger["commands"] if c["tag"] == tag]
        require(command["name"] == name and command["fixed_payload_bytes"] + 159 == wire_size,
                "transaction encoding")
        fees.append(command["base_fee_units"] + wire_size * cfg["byte_fee_units"])
    require(fees == [419, 343, 343], "development fees")
    return fees


def check_observation(row, height, inclusions):
    require(row["height"] == height and row["clock"] == 1 + 10 * height and ident(row["tip"]),
            "anchor")
    require(row["ancestry"] == height and row["bodies"] == len(set(inclusions)), "checked blocks")
    require(len(row["items"]) == len(inclusions), "observation length")
    for entry, start in zip(row["items"], inclusions):
        depth = height - start
        require(entry[:4] == [start, depth, depth * 2, 12]
                and entry[4] is (depth >= 6) and len(entry) == 5, "depth and work")


def ledger_state(data, tasks, amounts, paid):
    require(data["schema"] == "pon-native-owner-six-lane-budget-v1", "journal")
    require(data["sequence"] == (24 if paid else 20) and ident(data["journal_root"]), "events")
    require(data["claim_count"] == data["source_count"] == len(data["budgets"]) == 4, "coverage")
    for flag in ("authorizes_native_payment", "current_branch_payment_finality",
                 "physical_capacity_verified_by_this_adapter", "production_activation"):
        require(data[flag] is False, "authority")
    for i, (b, size) in enumerate(zip(data["budgets"], (234, 200, 217, 651))):
        require(b["budget"] == bytes([51 + i if i < 3 else 73]).hex() * 32
                and b["source"] == "task:" + tasks[i][0], "budget source")
        require(b["resource_cap"] == b["resource_charge"] == [size, size * 9, 0, 0]
                and b["lane"] == "Storage", "full logical reservation")
        require(b["cap"] == b["committed_units"] == amounts[i]
                and b["pending_effects"] == b["unallocated_units"] == 0 and b["closed"] is False,
                "commitment")
        require(b["historically_observed_beneficiary_credit"] ==
                b["historically_observed_native_gross_debit"] == (amounts[i] if paid else 0),
                "credit")


def check_case(data, args, fees):
    reserve, receipt, accept = fees
    backend, value, width, gap = args
    require(tuple(data[k] for k in ("backend", "price", "width", "gap")) == args, "scenario")
    funding, service, reopened = (data[k] for k in ("funding", "service", "reopened"))
    tx = funding["transactions"]
    require(len(tx) == 4 and all(len(t) == 3 and all(map(ident, t)) for t in tx), "tasks")
    require(len({t[0] for t in tx}) == len({t[1] for t in tx}) == 4, "task identities")
    observations = funding["observations"]
    require(len(observations) == 7 and all(t[2] == observations[0]["tip"] for t in tx), "funding block")
    for h, row in enumerate(observations, 1):
        check_observation(row, h, [1] * 4)
    require(service["reads"] == [h for h in range(7, 16) if h != gap], "service coverage")
    amounts = [value] * 3 + [400]
    gross = sum(amounts)
    initial = [10_000_000 - gross - 4 * reserve, 10_000_000]
    require(service["before"] == initial, "funding and account fees")
    require(len(service["rows"]) == 4 and len({q[1] for q in service["rows"]}) == 4, "subjects")
    for (claim, subject, amount), num, expected in zip(service["rows"], (43, 41, 42, 72), amounts):
        require(claim == bytes([num]).hex() * 32 and ident(subject) and amount == expected,
                "claim identity")
    require(service["rows"][-1][1] == funding["commitment"], "whole version")
    ledger_state(service["charged"], tx, amounts, False)
    paid = service["settlement"]
    if gap:
        require(paid is None and reopened is None and service["end"] == initial, "hold on missing read")
        return None
    entries = paid["ids"]
    require(len(entries) == 8 and len({t[0] for t in entries}) == 8
            and all(len(t) == 2 and all(map(ident, t)) for t in entries), "receipt and acceptance IDs")
    steps = paid["steps"]
    end = 15 + 8 // width + 6
    require(len(steps) == end - 15, "first complete confirmation")
    for h, state in enumerate(steps, 16):
        count = min(8, width * (h - 15))
        blocks = [16 + i // width for i in range(count)]
        check_observation(state["observation"], h, blocks)
        for (_, block), inclusion in zip(entries[:count], blocks):
            require(block == steps[inclusion - 16]["observation"]["tip"], "included tip")
        sent, accepted = (count + 1) // 2, count // 2
        account = [initial[0] - accept * accepted, initial[1] - receipt * sent + sum(amounts[:accepted])]
        require(state["now"] == account, "per-block balances")
    require(service["end"] == steps[-1]["now"] == reopened["balances"], "final balance")
    ledger_state(paid["journal"], tx, amounts, True)
    require(paid["journal"] == reopened["journal"] and
            paid["journal"]["journal_root"] != service["charged"]["journal_root"], "durable payment history")
    expected = [[entries[i * 2 + 1][0], amount, end, steps[-1]["observation"]["tip"]]
                for i, amount in enumerate(amounts)]
    require(paid["payments"] == reopened["payments"] == expected, "reobserved native payments")
    return dict(net=service["end"][1] - initial[1], final_height=end,
                transaction_observations=sum(len(s["observation"]["items"]) for s in steps))


def verify(folder):
    meta = load(folder / "meta.json")
    require(meta["production"] is False and meta["network_payments"] is False and
            meta["fixture"] == "signed-storage-terms-v1", "fixture")
    require(meta["generated"] == sha(program()) and ident(meta["binary"]), "source")
    require(meta["config"] == {f: sha((ROOT / "config/pon" / f).read_bytes())
                               for f in ("devnet-v1.json", "ledger-v1.json")}, "config")
    profile = meta["node_profile"]
    require(profile["opt_level"] == "0" and profile["debug_assertions"] and profile["overflow_checks"]
            and not profile["test"], "Node profile")
    require(len(meta["library"]) == 9 and all(map(ident, meta["library"].values())), "libraries")
    args = list(expected_cases())
    keys = [f"case-{i:02}.json" for i in range(1, len(args) + 1)]
    require(sorted(meta["cases"]) == keys and {p.name for p in folder.iterdir()}
            == set(keys) | {"meta.json"}, "record set")
    fees = tariffs()
    net = {}
    heights = {}
    observations = paid = held = reads = 0
    backends = Counter()
    for key, spec in zip(keys, args):
        raw = (folder / key).read_bytes()
        require(sha(raw) == meta["cases"][key], "raw record")
        row = json.loads(raw)
        out = check_case(row, spec, fees)
        backends[spec[0]] += 1
        reads += len(row["service"]["reads"])
        if out is None:
            held += 1
            continue
        paid += 1
        observations += out["transaction_observations"]
        v, w = str(spec[1]), str(spec[2])
        require(net.setdefault(v, out["net"]) == out["net"], "matched cash flow")
        require(heights.setdefault(w, out["final_height"]) == out["final_height"], "matched heights")
    require(backends == {"authenticated": 20, "growth": 20} and (paid, held) == (36, 4), "denominators")
    return dict(cases=backends, fully_observed=paid, withheld_by_driver=held,
                service_checks=reads, confirmed_payments=paid * 4, payments_reread=paid * 4,
                funding_tx_observations=28 * len(keys), post_service_tx_observations=observations,
                net_by_member_price=net, first_complete_height_by_width=heights,
                fees_per_group={"provider": 4 * fees[1], "sponsor": 4 * (fees[0] + fees[2])},
                production=False, authenticated_remote_custody=False, market_price=False)


if __name__ == "__main__":
    directory = Path(sys.argv[1]) if len(sys.argv) == 2 else HERE / "records"
    require(len(sys.argv) <= 2, "expected one observations directory")
    print(json.dumps(verify(directory), sort_keys=True, indent=2))
