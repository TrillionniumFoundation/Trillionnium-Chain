"""Descriptive plots of every row from two separately completed campaigns."""
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
before = [json.loads(line) for line in (HERE.parent / 'phase4' / '17-strong-matched.stdout.jsonl').read_text().splitlines()]
after = [json.loads(line) for line in (HERE / '26-strong-matched.stdout.jsonl').read_text().splitlines()]
before = {(r['mode'], r['repeat']): r for r in before if r['event'] == 'observation'}
after = {(r['mode'], r['repeat']): r for r in after if r['event'] == 'observation'}
assert len(before) == len(after) == 12 and before.keys() == after.keys()

modes = ['parallel_1_w64', 'strong_parallel_1_w64', 'parallel_2_w64', 'strong_parallel_2_w64']
labels = ['Legacy\n1 peer', 'Strong\n1 peer', 'Legacy\n2 peers', 'Strong\n2 peers']
metrics = [
    ('fully_validated_goodput_mib_s', 1, 'Fully validated goodput', 'MiB / s', (0, 55)),
    ('fully_validated_process_cpu_ns', 1e-6, 'Full process CPU incl. final readback', 'ms', (0, 650)),
    ('client_fetch_thread_cpu_ns', 1e-6, 'Native client thread CPU', 'ms', (0, 315)),
]
colors = ['#27689c', '#c75a24']
fig, axes = plt.subplots(1, 3, figsize=(15.4, 5.1))
fig.subplots_adjust(left=.05, right=.985, top=.77, bottom=.24, wspace=.24)
for ax, (field, scale, title, unit, ylim) in zip(axes, metrics):
    for group, mode in enumerate(modes):
        values = [[campaign[(mode, i)][field] * scale for i in range(3)] for campaign in [before, after]]
        for repeat in range(3):
            ax.plot([group - .16, group + .16], [values[0][repeat], values[1][repeat]],
                    color='#adb2b7', linewidth=.8, alpha=.7, zorder=1)
        for index, ys in enumerate(values):
            x = group + [-.16, .16][index]
            median = statistics.median(ys)
            ax.scatter([x] * 3, ys, s=23, facecolors='white', edgecolors=colors[index], linewidths=1.1, zorder=3)
            ax.scatter([x], [median], s=58, marker='_', linewidths=2.4, color=colors[index], zorder=4)
            offset = 9 if index == 0 else -16
            ax.annotate(f'{median:.1f}', (x, median), xytext=(0, offset), textcoords='offset points',
                        fontsize=8, color=colors[index], ha='center', va='center')
    ax.set_title(title, fontsize=11, pad=10)
    ax.set_ylabel(unit)
    ax.set_xticks(range(4), labels, fontsize=9)
    ax.set_ylim(*ylim)
    ax.set_xlim(-.55, 3.55)
    ax.grid(axis='y', alpha=.2)
    ax.spines[['top', 'right']].set_visible(False)

fig.suptitle('Checked-byte borrow: all 24 observations retained', x=.05, ha='left', y=.98, fontsize=15, weight='bold')
fig.text(.05, .905, '32 MiB valid synthetic tensor member · W64 · same-host 10 ms proxy each way · unchanged source budgets', fontsize=10)
fig.legend(handles=[Line2D([], [], marker='o', linestyle='none', markerfacecolor='white', color=colors[0], label='Baseline bf81219'),
                    Line2D([], [], marker='o', linestyle='none', markerfacecolor='white', color=colors[1], label='Reviewed checked-byte patch')],
           loc='upper right', bbox_to_anchor=(.985, .985), frameon=False, fontsize=9)
fig.text(.05, .11, 'Points: all three repetitions per mode; short marks and labels: medians. Gray lines match repeat IDs across separate campaigns.', fontsize=9)
fig.text(.05, .065, 'Full readback is included in goodput and process CPU. Descriptive comparison only: no randomized causal, WAN, full-model or P99 claim.', fontsize=9)
fig.savefig(HERE / 'checked_storage_optimization.png', dpi=200)
fig.savefig(HERE / 'checked_storage_optimization.svg')
plt.close(fig)
