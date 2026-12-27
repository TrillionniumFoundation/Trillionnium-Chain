"""Two predeclared transfers from the smoke pair to a full control trace."""
import sys

from pair_engine import HERE, check, compact, q, vp
from verify_engine import proof, restore
from release_box import finish


FIELDS = ("history", "owner_residual", "other_service")


def nearest(numerator, denominator):
    check(denominator > 0, "positive ratio base")
    return (2 * numerator + denominator) // (2 * denominator)


def trace(stage, arm):
    folder = HERE / "recheck" / stage
    raw = restore(folder, arm)
    meta = vp.v.prior.packed(folder / f"{arm}-receipt.json")
    return q.reconcile.parts(vp.case(stage + "_native", raw, meta)["joining"])


def model(reference, scale):
    ready, prefix = reference["release_and_initial"]
    work = [sum(nearest(reference[k][i] * scale[k][0], scale[k][1]) for k in FIELDS)
            for i in range(len(ready))]
    due = reference["due"]
    done = finish([prefix, *ready], work)
    if all(n == d for n, d in scale.values()):
        check(done == reference["end"], "identity schedule")
    out = dict(span_ns=done[-1]-due[0], service_ns=sum(work))
    for s in (6, 8):
        out[f"by_{s}s"] = 256 * sum(done[i+6] - due[i] <= s * 10**9
                                    for i in range(len(ready)) if i % 16 < 10)
    return out


def report():
    small = proof("smoke")
    large = proof("dense")
    steps = [small["counts"]["core_reads"], large["counts"]["core_reads"]]
    check(steps == [46_816, 1_386_080], "core projections")
    base, opt = (trace("smoke", arm) for arm in ("base", "opt"))
    full, held = (trace("dense", arm) for arm in ("base", "opt"))
    ratios = {k: (sum(opt[k]), sum(base[k])) for k in FIELDS}
    num, den = ratios["history"]
    control = sum(full["history"])
    actual = control - sum(held["history"])
    estimates = {"per_read": nearest((den-num) * steps[1], steps[0]),
                 "relative": nearest((den-num) * control, den)}
    unit = dict.fromkeys(FIELDS, (1, 1))
    clock = {"measured_base": model(full, unit), "measured_opt": model(held, unit),
             "history_only": model(full, dict(unit, history=ratios["history"])),
             "all_service": model(full, ratios)}
    for m, name in (("control", "measured_base"), ("optimized", "measured_opt")):
        actual_counts = large[m]["clocks"]["inclusion_due"]
        check(clock[name]["by_6s"] == actual_counts["within_six"] and
              clock[name]["by_8s"] == actual_counts["within_eight"] and
              clock[name]["span_ns"] == large[m]["span_ns"], "original count and interval")
    return dict(smoke_opt_and_control_ns=ratios, modeled_reads=steps, history_saved_ns=actual,
                predicted_saved_ns=estimates, prediction_minus_actual_ns={k:v-actual for k,v in estimates.items()},
                conditional=clock)


if __name__ == "__main__":
    sys.stdout.buffer.write(compact(report()))
