#!/usr/bin/env python3
"""Plot all 36 retained HOL-v2 transfers; no pooled campaigns or inferred p99."""
from pathlib import Path
from collections import defaultdict
import hashlib
import json
import math
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "storage/hol-v2/hol-matched-io-attempt02.stdout.jsonl"
EXPECTED = "783d8ea8b915418949e99339f2bcda5e3a17d4ff834f48f9602efac2ea13f9d2"
raw = RAW.read_bytes()
assert hashlib.sha256(raw).hexdigest() == EXPECTED
rows = [json.loads(line) for line in raw.splitlines()]
observations = [row["observation"] for row in rows if row["event"] == "observation"]
modes = ["window_w64", "parallel_1_w64", "parallel_2_w64"]
sizes = [8 * 1024**2, 32 * 1024**2]
expected = {(size, mode, arm, repeat) for size in sizes for mode in modes
            for arm in [False, True] for repeat in range(3)}
actual = {(row["payload_bytes"], row["mode"], row["source_budget_on"], row["repeat"])
          for row in observations}
assert len(observations) == 36 and actual == expected
groups = defaultdict(list)
for row in observations:
    assert row["status"] == "PASS_LOCAL_OBSERVATION" and row["complete_payload_verified"]
    rate = row["payload_bytes"] / 1024**2 * 1e9 / row["complete_transfer_wall_ns"]
    assert math.isclose(rate, row["verified_goodput_mib_s"], rel_tol=1e-12)
    groups[(row["payload_bytes"], row["source_budget_on"], row["mode"])].append((row["repeat"], rate))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "svg.hashsalt": "trnm-system-audit-06bb-hol-v2"})
fig, axes = plt.subplots(2, 2, figsize=(13.5, 9), sharey=True)
colors = ["#365b83", "#087f8c", "#c16a26"]
labels = ["Blocking\n1 peer", "Nonblocking\n1 peer", "Nonblocking\n2 peers"]
summary = []
for i, size in enumerate(sizes):
    for j, arm in enumerate([False, True]):
        ax = axes[i, j]
        ax.set_title(f"{size // 1024**2} MiB member  |  source metering {'on' if arm else 'off'}",
                     fontsize=13, loc="left", pad=12, weight="bold")
        for k, mode in enumerate(modes):
            values = [v for _, v in sorted(groups[(size, arm, mode)])]
            median = statistics.median(values)
            ax.vlines(k, min(values), max(values), color=colors[k], alpha=0.6, linewidth=2, zorder=2)
            ax.scatter([k - 0.08, k, k + 0.08], values, s=48, color=colors[k],
                       edgecolor="white", linewidth=0.7, zorder=3)
            ax.hlines(median, k - 0.19, k + 0.19, color=colors[k], linewidth=2.5, zorder=4)
            ax.text(k, max(values) + 2.0, f"{median:.2f}", ha="center", color=colors[k], weight="bold")
            summary.append({"payload_bytes": size, "source_metering_on": arm, "mode": mode,
                            "n": len(values), "median_mib_s": median, "min_mib_s": min(values),
                            "max_mib_s": max(values), "all_points_mib_s": values})
        ax.set_xticks(range(3), labels)
        ax.set_xlim(-0.55, 2.55)
        ax.set_ylim(0, 50)
        ax.set_yticks(range(0, 51, 10))
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.22)
        if j == 0:
            ax.set_ylabel("Complete verified goodput (MiB/s)")
fig.suptitle("Verified Cell-member transfer goodput", fontsize=22, x=0.065, ha="left", weight="bold", y=0.975)
fig.text(0.065, 0.928, "HOL v2: 36 preregistered transfers · same-host 20 ms RTT proxy · full checks, CAS and ordered readback", fontsize=11)
fig.text(0.065, 0.068, "Dots: all three repeats. Bars: min–max; short horizontal line and label: median. No confidence or p99 claim.", fontsize=10)
fig.text(0.065, 0.044, "Warm/unspecified source pages; fresh destination SQLite. Two complete replicas, one operator. No WAN, full-model or chain-TPS claim.", fontsize=9)
fig.text(0.065, 0.020, "Raw SHA-256: " + EXPECTED, fontsize=8)
fig.subplots_adjust(left=0.075, right=0.985, top=0.855, bottom=0.145, hspace=0.40, wspace=0.13)
png = HERE / "verified-weight-goodput-v2.png"
svg = HERE / "verified-weight-goodput-v2.svg"
fig.savefig(png, dpi=180, metadata={"Software": "Matplotlib " + matplotlib.__version__})
fig.savefig(svg, metadata={"Date": None, "Description": "All retained HOL-v2 attempt02 transfer observations; conditional local evidence only."})
plt.close(fig)
receipt = {"schema": "trnm-audit-goodput-figure-v1", "raw_sha256": EXPECTED,
           "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "matplotlib_version": matplotlib.__version__, "qualification_granted": False,
           "summaries": summary,
           "files": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                     for p in [png, svg]}}
(HERE / "goodput-figure.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps({"observations": 36, "files": receipt["files"]}))
