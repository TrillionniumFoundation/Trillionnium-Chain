"""Compare fixed and sampled permutations with stratified exact coalition sums. Aggregate output only."""
import argparse
import json
from math import sqrt
from pathlib import Path
from time import monotonic_ns, process_time_ns

import public_budget_exact as exact
import public_budget_native as bench
import public_budget_sample as sample
import public_budget_prefix as prefix
import public_budget_envelope as envelope
import public_budget_rebuild as rebuild
import public_budget_full as exhaustive
import public_budget_tail as tail
from public_group import check


METRICS = tuple((role,kind) for role in bench.ROLES for kind in ("joint_margin",*bench.DOMAINS))
INPUTS = ("public_budget_protocol.md","public_budget_native.py","public_budget_exact.py",
          "public_budget_sample.py","public_budget_run.py","public_budget_prefix.py","public_budget_envelope.py",
          "public_budget_rebuild.py","public_budget_rebuild.md","public_budget_full.py","public_budget_tail.py")


def scorer(regional, controls):
    a,b = regional
    x,y = controls

    def score(i,j):
        ar, ac = a[i]
        br, bc = b[j]
        return min(ar-x,br-y),ar,br,min(ac-x,bc-y),ac,bc

    return score


def validate(data):
    check(data["plan"] == bench.PLAN and data["schema"] == "private-budget-workspace-v1"
          and data["implementation"] == bench.native.cpu.digest(bench.HERE/INPUTS[1]), "table binding")
    unit = data["unit"]
    check(type(unit) is int and 0 < unit <= 10**300, "tick unit")
    check(len(data["controls"]) == len(data["tables"]) == len(data["charges"]) == 2
          and all(type(x) is int and -unit <= x <= unit for x in data["controls"]), "domain count")
    for d, table, costs in zip(bench.DOMAINS, data["tables"], data["charges"],strict=True):
        check(len(table) == len(costs) == bench.COUNT, "mask coverage")
        check(all(len(row) == 2 and all(type(x) is int and 0 <= x <= unit for x in row)
                  for row in table), "accuracy range")
        meter = data["work"][d]
        check(all(type(v) is int and v > 0 for v in costs) and sum(costs) <= meter["cpu_ns"]
              and meter["replay_calls"] == 3*bench.COUNT, "cost coverage")


def exact_report(truth, variance, unit):
    out = []
    for six, large, (var, paired) in zip(truth[6],truth[24],variance,strict=True):
        grouped = [sum(large[i::6]) for i in range(6)]
        change = [a-b for a,b in zip(grouped, six, strict=True)]
        check(sum(change) == 0, "coarsening changed full or empty game")
        out.append(dict(single_order_sd_ppm=round(sqrt(float(var/(unit*unit)))*1e6,6),
                        reverse_pair_sd_ppm=round(sqrt(float(paired/(unit*unit)))*1e6,6),
                        same_path_mse_ratio=round(float(2*paired/var),8) if var else None,
                        different_after_summing_fine=sum(v != 0 for v in change),
                        reversed_after_summing_fine=sum(a*b < 0 for a,b in zip(grouped,six,strict=True)),
                        mean_absolute_regrouping_ppm=round(float(sum(map(abs,change))/(6*unit))*1e6,6)))
    return out


def phase(start):
    return dict(cpu_ns=process_time_ns()-start[0], wall_ns=monotonic_ns()-start[1])


def private_read(temp):
    check(not temp.is_symlink() and temp.is_file() and temp.stat().st_mode & 0o077 == 0
          and temp.parent.stat().st_mode & 0o077 == 0 and temp.stat().st_size < 16*1024*1024, "private table")
    wrapper = json.loads(temp.read_bytes())
    data = wrapper["record"]
    check(bench.fixed.digest(data) == wrapper["checksum"], "table checksum")
    return data


def run(temp,calibration):
    old = bench.validate()
    data = private_read(temp)
    validate(data)
    check(data["work"]["binary"] == old["local_measurements"]["binary"], "original profile required")
    secondary = private_read(calibration)
    audit = secondary["audit"]
    check(audit["plan"] == rebuild.COMMIT and audit["note"] == rebuild.NOTE
          and audit["lock"] == rebuild.LOCK and audit["binary"] == rebuild.BIN
          and all(audit["binary"][k] != data["work"]["binary"][k] for k in bench.native.cpu.BINS)
          and audit["implementation"] == bench.native.cpu.digest(bench.HERE/"public_budget_rebuild.py")
          and audit["matched_all_old_aggregates"] is True, "independent calibration required")
    audit["cross_build_equal_accuracy_values"] = rebuild.validate_mapping(secondary["values"],data["tables"])
    unit, controls, tables = (data[k] for k in ("unit","controls","tables"))
    score = scorer(tables,controls)
    before = process_time_ns(),monotonic_ns()
    truth, variance = exact.truths(tables,controls,score,unit,[old["models"][r][k] for r,k in METRICS])
    stats = exact_report(truth,variance,unit)
    exact_time = phase(before)
    before = process_time_ns(),monotonic_ns()
    direct = exhaustive.verify(tables, controls, truth[24],unit)
    direct.update(phase(before))
    before = process_time_ns(),monotonic_ns()
    simulations = {str(n): sample.summarize(n, truth[n],unit,score,data["charges"]) for n in (6,24)}
    simulation_time = phase(before)
    bounds = {str(n):prefix.guaranteed(n,data["charges"]) for n in (6,24)}
    for n in bounds:
        for method in sample.METHODS:
            for guaranteed,actual in zip(bounds[n][method], simulations[n][method]["first_budget"],strict=True):
                check(guaranteed["guaranteed_independent_units"] <= actual["complete_units"],
                      "cold admission bound")
    before = process_time_ns(),monotonic_ns()
    robust = envelope.sensitivity(truth,tables,controls,score,unit,simulations)
    sensitivity_time = phase(before)
    before = process_time_ns(),monotonic_ns()
    rare = tail.zero_signal(tables,controls,truth[24],unit)
    check(all(r["rare_coalitions"] == c["retail"] for r,c in zip(rare,direct["limiting_domains"],strict=True)),
          "rare-set enumeration")
    rare_time = phase(before)
    report = bench.native.observed.prior._scope()
    report.update(schema="trajectory-useful-learning/public-budget-v1",plan=bench.PLAN,
                  protocol_sha256=bench.PROTOCOL,prior=bench.PRIOR,
                  source_pins={k:bench.native.cpu.digest(bench.HERE/k) for k in INPUTS},
                  historical_decision="Aborted",history_excluded=423,version_locks=old["version_locks"],
                  synthetic_only=True,real_users=0,issued_receipt=False,fresh_groups=0,new_attempts=0,
                  additional_alpha_ppm=0,costs=dict.fromkeys(bench.native.observed.gate.COST_FIELDS),
                  host=data["host"],metric_order=[k+"_"+v for k,v in METRICS],work=data["work"],
                  exact_analysis=exact_time,permutation_analysis=simulation_time,
                  calibration_repeats=sample.REPEATS,first_family=sample.FAMILY,regional_masks=8192,
                  old_games_448_match=True,individual_values_published=False,orders_enumerated=720,
                  regional_direct_masks=len(bench.SPOTS)*2,exact_variance_and_regrouping=stats,
                  supplementary_expected_work={str(n):prefix.expected_work(n,data["charges"]) for n in (6,24)},
                  supplementary_sparse_paths=rare,sparse_analysis=rare_time,
                  supplementary_explicit_audit=direct,alternate_build_calibration=audit,estimates=simulations,supplementary_fixed_tariff_only=bounds,
                  supplementary_unseen_bounds=robust, envelope_analysis=sensitivity_time)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("temp",type=Path)
    parser.add_argument("calibration",type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True, indent=2, allow_nan=False))
