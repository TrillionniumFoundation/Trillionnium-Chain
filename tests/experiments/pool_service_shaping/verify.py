"""Audit actual service, confirmations, cumulative budgets and account effects."""
import json
from domains import compare_partitions, finite
from replay import HERE, BASE, ROOT, inputs
from service import check, dominates, fixture

NAMES = ("hard", "flat", "carry", "one", "fill")
GROUPS = (2, 3, 1, 2)
DEV = json.loads((ROOT/"config/pon/devnet-v1.json").read_bytes())
COMMANDS = json.loads((ROOT/"config/pon/ledger-v1.json").read_bytes())["commands"]
TRANSFER, = [c for c in COMMANDS if c["tag"] == 1]
FEE = TRANSFER["base_fee_units"] + DEV["byte_fee_units"]*199


def audit(trial):
    check(trial["reopened"] and len(trial["rows"]) == 10, "common horizon")
    check(FEE == 299 and TRANSFER["name"] == "transfer", "transfer quote")
    sent, service = fixture(trial["case"])
    accounts = [[DEV["genesis_funding_units_per_account"], 0] for _ in range(4)]
    old = pos = allowed = spent = previous = rewards = wire = 0
    included, confirmations, positive = [], [], []
    actual_sent, actual_use = [], []
    for h, row in enumerate(trial["rows"], 1):
        requests, offered, cap, groups, used, yes, size, book, reward, maturity, tip = row
        end = sent[h-1]
        check(requests == end-old and offered == sum(GROUPS[old:end]), "sender prefix")
        actual_sent.append(offered)
        old = end
        packed, limits, units = service[h-1]
        check(packed == groups and limits == (4, cap) and used == units[1], "pool accounting")
        count = units[0]
        check(used == 199*count and count <= 4 and used <= cap <= 796, "per-block consumption")
        check(sum(GROUPS[:packed]) == count+pos and packed <= end, "ordered complete groups")
        actual_use.append(count)
        allowed += (796 if h % 2 else 398)
        spent += used
        check(used + previous <= 1194 and spent <= allowed, "rolling or cumulative cost")
        previous = used
        for i in range(pos, pos+count):
            accounts[i % 4][0] -= 1 + FEE
            accounts[i % 4][1] += 1
            accounts[(i+1) % 4][0] += 1
            included.append(h)
            confirmations.append(h + DEV["confirmation_depth"])
        pos += count
        check(accounts == book, "account balances or sequences")
        check(reward == DEV["block_subsidy_units"] + count*FEE, "reward accounting")
        check(maturity == h + DEV["reward_maturity_blocks"], "reward maturity")
        rewards += reward
        check(yes == sum(first <= h for first in confirmations), "positive membership count")
        positive.append(yes)
        check(size == 49508 + count*201 and len(bytes.fromhex(tip)) == 32, "wire or tip")
        wire += size
    check(confirmations == trial["first"] and len(confirmations) == 8, "first observation")
    check(wire == 496688 and rewards == 12392 and spent == 1592, "fixed horizon costs")
    return {"sent_first_four": actual_sent[:4], "included_first_four": actual_use[:4],
            "positive_h7_to_h10": positive[6:], "first_positive": confirmations,
            "sum_first_positive_heights": sum(confirmations),
            "scheduled_query_rows_per_backend": sum(11-h for h in included),
            "last_first_positive": max(confirmations), "last_inclusion": max(included),
            "raw_bytes": spent, "packet_bytes": wire, "fees": 8*FEE,
            "unmatured_rewards_at_10": rewards}


def compare(data):
    old = json.loads((BASE/"observed.json").read_bytes())
    check(len(data) == 10, "five schedules in each producer order")
    result = {}
    for i, name in enumerate(NAMES):
        a, b = data[i], data[i+5]
        check(a["auth"] is False and b["auth"] is True and {**a, "auth": True} == b,
              "cross-backend comparison")
        check(a["case"] == name and a["groups"] == old[3]["groups"] and a["tx"] == old[3]["tx"],
              "identical bundle and transaction IDs")
        result[name] = audit(a)
    for new, previous in ((0, 3), (1, 2), (4, 2)):
        for r, row in enumerate(old[previous]["rows"]):
            check(data[new]["rows"][r][-1] == row["tip"], "original public block comparison")
    check([x[3:] for x in data[1]["rows"]] == [x[3:] for x in data[4]["rows"]],
          "flat and fill produce identical block histories")
    for fast, slow in (("fill", "one"), ("carry", "hard"), ("carry", "flat")):
        check(dominates(result[slow]["first_positive"], result[fast]["first_positive"]),
              "individual confirmation delayed")
    return result


def summary():
    inputs()
    data = json.loads((HERE/"observed.json").read_bytes())
    return {"native": compare(data), "producer_orders_per_policy": 2,
            "blocks_in_all_runs": sum(len(x["rows"]) for x in data),
            "finite": finite(), "partitions": compare_partitions()}


if __name__ == "__main__":
    check(summary() == json.loads((HERE/"summary.json").read_bytes()), "summary")
    print("PASS: budgets, group order, fee and reward books, confirmations and finite cases.")
