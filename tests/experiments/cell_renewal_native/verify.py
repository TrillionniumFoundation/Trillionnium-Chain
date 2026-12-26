"""Offline checker for two funded releases, all three balances and the closed journal."""
from collections import Counter
import json
from pathlib import Path
import sys

from renewal import HERE, ROOT, program, require, sha
from build import LIBS


def source_tree(root):
    files = [root/"trillionnium"/n for n in ("Cargo.toml","Cargo.lock")]
    for base in ("trillionnium/crates", "config", "formal/pon-nakamoto-v1/vectors"):
        files.extend(p for p in (root/base).rglob("*") if p.is_file()
                     and not {".git","target"}.intersection(p.relative_to(root).parts))
    rows = "".join(sha(p.read_bytes())+"  "+p.relative_to(root).as_posix()+"\n" for p in sorted(files))
    return {"files":len(files), "sha256":sha(rows.encode())}


def same(actual, expected):
    return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)


def ident(value, size=32):
    return isinstance(value, str) and len(value) == 2*size and bytes.fromhex(value).hex() == value


def schedule(w):
    yield from [(1, 2, i) for i in range(4)]
    yield from [(10, 2, 4+i) for i in range(4)]
    for term in range(2):
        for t in range(8):
            yield (16 + 9*term + t//w, 4 + t%2, 4*term + t//2)


def units(i):
    return 400 if i%4 == 3 else 324


def snapshots(ordered):
    # Reward maturity credits the producer before ordinary transactions.
    sponsor = provider = producer = 10_000_000
    rewards = Counter()
    for h in range(1, 53):
        producer += rewards[h]
        rewards[h+20] += 1000
        for height, tag, i in ordered:
            if h != height:
                continue
            if tag == 2:
                sponsor -= 419 + units(i)
                rewards[h+20] += 419
            elif tag == 4:
                provider -= 343
                rewards[h+20] += 343
            else:
                sponsor -= 343
                provider += units(i)
                rewards[h+20] += 343
        yield [sponsor, provider, producer]


def projection(ordered, h):
    due = [t for t, _, _ in ordered if 0 <= h-t <= 6]
    if not due:
        return None
    return [h, len(set(due)), [[t, h-t, 2*(h-t), 12, h-t == 6] for t in due]]


def check(data, backend, width):
    require(data["backend"] == backend and data["width"] == width, "matrix cell")
    s, new = data["service"], data["reopened"]
    ordered = list(schedule(width))
    txs = s["transactions"]
    require(len(txs) == 24 and len(set(x[0] for x in txs)) == 24
            and all(ident(x[0]) for x in txs)
            and [x[1] for x in txs] == [x[0] for x in ordered], "inclusions")
    tips = s["tips"]
    require(len(tips) == len({r[0] for r in tips}) == 52, "active tips")
    counts = Counter(cases=1, blocks=52, transactions=24)
    for h, (row, cash) in enumerate(zip(tips, snapshots(ordered)), 1):
        tip, actual, read, observed = row
        require(ident(tip) and same(actual, cash), "accounts")
        expected = (0 if h < 16 else 1) if 7 <= h < 25 else None
        require(same(read, expected), "consecutive service")
        if read is not None:
            counts["read_checks"] += 1
            counts["payload_bytes_checked"] += 651
        require(same(observed, projection(ordered, h)), "depth and work")
        if observed is not None:
            counts["scheduled_batches"] += 1
            counts["scheduled_observations"] += len(observed[2])
    cp = s["checkpoint"]
    require(ident(cp[3]) and same(cp, [tips[14][0], tips[14][1], 20, cp[3],
                                       [[10, 5, 10, 12, False]]*4]), "intermediate reopen")
    versions = s["entries"]
    require(len(versions) == 2 and len(set(v[1] for v in versions)) == 2
            and len(set(v[2] for v in versions)) == 2, "versions")
    sizes = []
    for t, (start, root, subject, members) in enumerate(versions):
        require(start == 7 + 9*t and ident(root, 64) and ident(subject), "version duty")
        require(sorted(m[0] for m in members) == [200, 217, 234] and
                all(ident(m[1]) for m in members), "member manifests")
        sizes.extend([m[0] for m in members]+[651])
    require(len({i[1] for entry in versions for i in entry[3]}) == 6, "distinct material")
    reason = "cell: version retention complete service unavailable"
    require(same(s["retired"], [[16, versions[0][2], 3, 24576, 12288, 1, 0, 1302, reason],
                                [25, versions[1][2], 3, 12288, 0, 1, 0, 1302, reason]]),
            "expired root and reclaimed slots")
    report = s["journal"]
    require(report["schema"] == "pon-native-owner-six-lane-budget-v1"
            and ident(report["journal_root"]) and report["journal_root"] != cp[3]
            and report["claim_count"] == report["source_count"] == 8
            and report["sequence"] == 48 and len(report["budgets"]) == 8, "journal")
    for flag in ("authorizes_native_payment", "current_branch_payment_finality",
                 "physical_capacity_verified_by_this_adapter", "production_activation"):
        require(report[flag] is False, "authority")
    paid = s["paid"]
    require(len(paid) == 8 and all(len(set(x[k] for x in paid)) == 8 for k in range(4)),
            "payment identities")
    for i, (payment, b) in enumerate(zip(paid, report["budgets"])):
        claim, subject, task, op, amount, h, anchor = payment
        number = [43, 41, 42, 72, 141, 142, 143, 172][i]
        budget = [51, 52, 53, 73, 151, 152, 153, 173][i]
        require(claim == bytes([number]).hex()*32 and ident(subject) and ident(task)
                and op == txs[9+2*i][0] and amount == units(i), "payment")
        if i % 4 == 3:
            require(subject == versions[i//4][2], "whole duty")
        require(h == 15+9*(i//4)+8//width+6 and anchor == tips[h-1][0], "payment anchor")
        res = [sizes[i], sizes[i]*9, 0, 0]
        expected = dict(budget=bytes([budget]).hex()*32, source="task:"+task, lane="Storage",
                        cap=amount, committed_units=amount, unallocated_units=0, pending_effects=0,
                        resource_cap=res, resource_charge=res, closed=False,
                        historically_observed_beneficiary_credit=amount,
                        historically_observed_native_gross_debit=amount)
        require(same(b, expected), "per-task storage accounting")
    require(same(new, dict(tip=tips[-1][0], height=52, balances=tips[-1][1], paid=paid,
                           journal_root=report["journal_root"], sequence=48)), "payment reread")
    counts.update(beneficiary_credits=8, payment_rereads=8, prepaid_tasks=8,
                  overlap_reopens=1, terminal_process_reopens=1)
    return counts


def verify(folder):
    metadata = (folder/"meta.json").read_bytes()
    meta = json.loads(metadata)
    source = json.loads((HERE/"inputs.json").read_text())
    require(source["staged_source"] == source_tree(ROOT), "staged public source")
    if folder.resolve() == (HERE/"records").resolve():
        require(sha(metadata) == source["retained_metadata"], "retained manifest")
    require(meta["schema"] == 1 and meta["production"] is False
            and meta["external_payments"] is False and meta["generated"] == sha(program())
            and ident(meta["binary"]), "caller")
    require(set(meta["libraries"]) == set(LIBS) and
            all(ident(v["sha256"]) for v in meta["libraries"].values()), "libraries")
    profile = meta["libraries"]["trnm_pon_node"]["profile"]
    require(profile["opt_level"] == "0" and profile["debug_assertions"]
            and profile["overflow_checks"] and not profile["test"], "unmodified library profile")
    require(meta["config"] == {f: sha((ROOT/"config/pon"/f).read_bytes())
                               for f in ("devnet-v1.json", "ledger-v1.json")}, "configuration")
    cfg = json.loads((ROOT/"config/pon/devnet-v1.json").read_bytes())
    require(cfg["not_mainnet"] is True and cfg["production_activation"] is False and
            [cfg[k] for k in ("confirmation_depth", "confirmation_work_multiplier",
             "genesis_funding_units_per_account", "reward_maturity_blocks", "block_subsidy_units",
             "subsidy_halving_interval", "byte_fee_units")] == [6, 6, 10000000, 20, 1000, 100000, 1],
            "test units")
    commands = json.loads((ROOT/"config/pon/ledger-v1.json").read_bytes())["commands"]
    require({c["tag"]: c["base_fee_units"]+159+c["fixed_payload_bytes"] for c in commands
             if c["tag"] in (2, 4, 5)} == {2:419, 4:343, 5:343}, "ordinary fees")
    cases = {f"{b}-{w}.json": (b, w) for b in ("authenticated", "growth") for w in (1, 2, 4, 8)}
    require(set(meta["records"]) == cases.keys() and
            {p.name for p in folder.iterdir()} == set(cases)|{"meta.json"}, "complete cases")
    counts, times = Counter(), {}
    matched, releases, deficits = {}, {}, {}
    for name, (backend, width) in cases.items():
        raw = (folder/name).read_bytes()
        require(meta["records"][name] == sha(raw), "record bytes")
        data = json.loads(raw)
        counts.update(check(data, backend, width))
        case = data["service"]
        common = ([x[0] for x in case["transactions"]], case["checkpoint"])
        require(matched.setdefault(backend, common) == common, "matched transactions and checkpoint")
        require(releases.setdefault("both", case["entries"]) == case["entries"], "same releases")
        gap = 10000000 - min(x[1][1] for x in case["tips"])
        require(deficits.setdefault(width, gap) == gap, "matched cash minima")
        pair = [data["service"]["paid"][k][5] for k in (0, 4)]
        require(times.setdefault(width, pair) == pair, "matching confirmation heights")
    return dict(total=counts, observation_heights=times, provider_block_end_deficit=deficits,
                per_run_final_balances=[9991160,10000000,10040840],
                fee_income_per_producer=8840, matured_subsidy_per_producer=32000,
                production=False, real_time_uptime=False, automatic_renewal=False)


if __name__ == "__main__":
    directory = Path(sys.argv[1]) if len(sys.argv) == 2 else HERE/"records"
    require(len(sys.argv) <= 2, "at most one record folder")
    print(json.dumps(verify(directory), indent=2, sort_keys=True))
