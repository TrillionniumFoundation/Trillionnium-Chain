"""Verify both original rejections before extracting separate diagnostics."""
import json
import sys

from pair_engine import HERE, ORDER, check, compact, d, q, vp
from verify_engine import medium_observation, proof, restore
import probe_engine


def trial(parent, repeated):
    try:
        proof("smoke", repeat=repeated)
    except ValueError as failure:
        check(str(failure) == "sampled RSS", "exact readback refusal")
    else:
        raise ValueError("expected original refusal")
    folder = parent / "smoke"
    order = ORDER["smoke"][::-1] if repeated else ORDER["smoke"]
    medium = vp.v.prior.packed(folder / "medium.json")
    size = medium_observation(medium, "smoke", repeated)
    profiles = json.loads(vp.v.prior.decode((folder / "profiles.z64").read_bytes()))
    runs = {}
    results = {}
    counts = {}
    for arm in order:
        meta = vp.v.prior.packed(folder / f"{arm}-receipt.json")
        raw = restore(folder, arm)
        check(meta["build"]["cargo_json"] == profiles["streams"][arm], "same build")
        usage = vp.v.prior.packed(folder / f"{arm}-usage.json")
        d.wait4(usage, meta)
        accepted = True
        try:
            vp.case("smoke_native", raw, meta)
        except ValueError as why:
            check(str(why) == "sampled RSS", "no other refusal")
            accepted = False
        check(accepted == (arm == "base"), "preserve rejected pair")
        x = json.loads(raw)["joining"]
        # Separate accounting only. No returned object can qualify a run.
        counts[arm] = d.series(x, 1)
        runs[arm] = x, meta
        t = x["tail"]
        sample = [(r[0], m[2]) for r, m in zip(t["trace"], t["meters"], strict=True)]
        last = t["peak"]
        check(len(sample) == 64 and all(0 < k < 2*1024**2 for h,k in sample) and
              0 < last < 2*1024**2, "in-process observations")
        excess = [[h, k] for h,k in sample if k > last]
        expected = [] if accepted else [71, 72, 73] + ([74] if repeated else [])
        check([h for h, k in excess] == expected, "exact offending heights")
        if not accepted:
            check(all(k - last == 168 for h,k in excess), "observed difference")
        totals = q.costs.totals(x, meta)
        owner = sum(totals["phases_ns"][k] for k in ("admission", "activation"))
        results[arm] = dict(original_case_pass=accepted, wait4_kib=usage["maximum_kib"],
                            final_kib=last, largest_step_kib=max(k for h,k in sample),
                            samples_above_final=excess, owner_ns=owner,
                            history_ns=totals["native"]["verify_history_wall_ns"],
                            child_cpu_ns=totals["process_cpu_ns"], live_ns=totals["span_ns"],
                            delivered=totals["confirmations"], post_reopen=totals["reopened"])
    check(vp.p.same(runs["base"][0]) == vp.p.same(runs["opt"][0]), "receipt identity")
    check(counts["base"] == counts["opt"], "work counts and progress")
    panel = q.lease_counts.panels(runs)
    check(panel["base"] == panel["opt"], "same count projections")
    savings = {name:round(100 * (1-results["opt"][name]/results["base"][name]), 5)
               for name in ("owner_ns", "history_ns", "child_cpu_ns", "live_ns")}
    return dict(order=order, decision="rejected-sampled-RSS", max_storage_sample_kib=size,
                runs=results, per_arm_counts=panel["base"], diagnostic_reduction_pct=savings)


def readback():
    check((HERE / "smoke/profiles.z64").read_bytes() ==
          (HERE / "recheck/smoke/profiles.z64").read_bytes(), "same qualified libraries")
    for root in (HERE, HERE / "recheck"):
        check(not (root / "dense").exists() and not (root / "smoke.json").exists(),
              "no approval or matching long sample")
    for arm in ORDER["smoke"]:
        path = "smoke/" + arm + "-receipt.json"
        a = vp.v.prior.packed(HERE / path)
        b = vp.v.prior.packed(HERE / "recheck" / path)
        check(a["build"]["linked"] == b["build"]["linked"], "identical linked libraries")
        check(a["runs"][0]["stdout"] != b["runs"][0]["stdout"], "independent processes")
    first = trial(HERE, False)
    repeat = trial(HERE / "recheck", True)
    probes = probe_engine.verify(HERE / "probe")
    return dict(initial=first, reversed=repeat, qualified_timing_pairs=0,
                long_measurements=0, functional_only=probes)


if __name__ == "__main__":
    body = compact(readback())
    if sys.argv[1:] == ["--record"]:
        with (HERE / "refusals.json").open("xb") as out:
            out.write(body)
    check(body == (HERE / "refusals.json").read_bytes(), "exact diagnostic summary")
    print("Verified both timing refusals and the separate confirmation probes.")
