"""Plot measured medians and observed min/max; not confidence intervals."""
import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = pathlib.Path(__file__).resolve().parent
report = json.loads((root / "strong_matched_analysis.json").read_text())
assert report["observations"] == 12
groups = {g["mode"]: g for g in report["groups"]}
fig, axes = plt.subplots(1, 2, figsize=(12, 5.3), layout="constrained")
colors = {False: "#345B8C", True: "#C26233"}
for ax, key, label in zip(axes, ["fully_validated_goodput_mib_s", "fully_validated_process_cpu_ms"], ["Verified throughput (MiB/s)", "Complete process CPU (ms)"]):
    for strong in [False, True]:
        rows = [groups[("strong_" if strong else "") + f"parallel_{n}_w64"] for n in [1, 2]]
        vals = np.array([r[key]["median"] for r in rows])
        lo = np.array([r[key]["range"][0] for r in rows])
        hi = np.array([r[key]["range"][1] for r in rows])
        xs = np.array([0, 1]) + (0.18 if strong else -0.18)
        bars = ax.bar(xs, vals, width=0.31, color=colors[strong], label="TCV2 strong content" if strong else "Legacy SHA-256 entry")
        ax.errorbar(xs, vals, yerr=[vals - lo, hi - vals], fmt="none", ecolor="#202B36", capsize=5, linewidth=1.3)
        for x, value, upper in zip(xs, vals, hi):
            ax.text(x, upper + max(hi) * 0.028, f"{value:.2f}" if "goodput" in key else f"{value:.1f}", ha="center", va="bottom", fontsize=11)
    ax.set_xticks([0, 1], ["1 peer", "2 peers"])
    ax.set_ylabel(label, fontsize=11)
    ax.set_ylim(bottom=0, top=ax.get_ylim()[1] * 1.17)
    ax.grid(axis="y", alpha=0.18)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
axes[0].legend(frameon=False, loc="upper left", fontsize=9)
fig.suptitle("Strong content verification: measured throughput and CPU cost", fontsize=15, weight="bold")
fig.supxlabel("32 MiB · W64 · Same-host 20 ms delay proxy · Three paired repetitions\nIncludes independent complete readback. Whiskers show observed range; no WAN or p99 claim.", fontsize=10)
fig.savefig(root / "strong_matched_tradeoff.png", dpi=180)
fig.savefig(root / "strong_matched_tradeoff.svg")
