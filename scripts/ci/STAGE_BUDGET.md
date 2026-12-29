# Matched native reader timing

Use Python 3.12 on existing measurements after the normal native checks. The tool reads previously collected data. It never sends a request, executes a node, alters a deadline or certifies a result.

```sh
python3 -ISBO scripts/ci/test_stage_budget.py
python3 -ISBO scripts/ci/stage_budget.py --report "$A/confirmation/report.json"
python3 -ISBO scripts/ci/stage_budget.py --report "$A/confirmation/report.json" --project > stages.json
python3 -ISBO scripts/ci/stage_budget.py --replay stages.json
python3 -ISBO scripts/ci/stage_budget.py --report "$A/confirmation/report.json" --compare-report "$B/confirmation/report.json"
```

The input is a two-window report with an in-window independent confirmation in the first window, seven ordered successful submissions in both and a nonempty contiguous import prefix of one-packet pages. Both windows must use the same seven packets and the original four-second deadline. The service observer must retain complete records, and the relevant call intervals must be serial with the observed nesting. Source manifests, full native checks and workload equivalence remain external requirements. A projection contains numeric spans and a report digest. It cannot verify omitted packets on replay.

The two-report mode checks exact packet sequence and policy inputs, truncates the comparison to a common accepted prefix and retains each report's actual credit and prefix size. It does not truncate execution. Compare the same build configuration, storage, load and host, alternate trial order and keep all original reports. Different jobs with matching packets can illustrate accounting but cannot establish an improvement.

Single-report analysis partitions wall time from the original epoch through that prefix. Submission handler time is the interval from body decode end to response encoding start. The two recorded waits and the paid task queue are separate from handler time. The front includes the remaining pre-handler intervals. Return starts at response encoding. Caller gaps include time before the first submission. Reader calls use the full History duration. Import waits cover both page and packet waits, followed by work, admission, result and the non-overlapping remainder. Never add nested commit time into admission or CPU time into elapsed time.

For each stage, a hypothetical improvement can at most remove that stage's positive second-minus-first excess. The marker scenario appends the first window's observed post-prefix tail through the confirmation marker. The outer scenario extends the tail to the conservative replay timer endpoint, bounded by the first History start plus the reported replay duration and capped by the observed first-window credit. A strict deadline leaves at most 3,999,999,999 integer nanoseconds. Enumeration returns all smallest groups covering the deficit, if any. The finer view splits the two recorded waits and separates submission work, admission, result and other handler time. Counts depend on the grouping. Stage shifts need not be independently attainable. This arithmetic never substitutes for running the complete second window.
