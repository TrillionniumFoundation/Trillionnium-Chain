# Counter bounds at business markers

Use Python 3.12 with the standard library. This tool consumes observations and does not change native CI eligibility. Its CLI does no live sampling.

```sh
python3 -ISBO scripts/ci/test_marker_counters.py
python3 -ISBO scripts/ci/marker_counters.py --example a b
python3 -ISBO scripts/ci/marker_counters.py --series trace.json start accepted
python3 -ISBO scripts/ci/marker_counters.py --projection reader.json --phase 1 submit_7 page_1
python3 -ISBO scripts/ci/marker_counters.py --projection reader.json --phase 1 --series sidecar.json submit_7 page_1
```

## Collection contract

A generic trace contains one increasing clock, one continuous cgroup and optionally one continuous process. The producer must establish these identities, coverage, clock origin and units externally. Use integer monotonic nanoseconds throughout. A trace can span one job phase. Do not combine observations across jobs, resets, restarts or clock domains.

```json
{
  "schema": "monotonic-counter-series-v1",
  "markers": {"start": 100, "accepted": 900},
  "samples": [
    [40, 80, {"usage_usec": 120}],
    [130, 150, {"usage_usec": 120}],
    [850, 870, {"usage_usec": 121}],
    [920, 950, {"usage_usec": 121}]
  ]
}
```

Rows are nonoverlapping, ordered triples of start time, finish time and cumulative readings. Keep one bracket around the reads. Supported Linux cgroup v2 `cpu.stat` fields are `usage_usec`, `nr_periods`, `nr_throttled` and `throttled_usec`. An optional `process_cpu_ns` includes all threads of the same measured process. No simultaneous update across fields is assumed. To use separate brackets, emit one row per read with only its observed fields.

The Python helper `capture(read_stat, process_cpu=None, clock=time.monotonic_ns)` calls the clock, the supplied zero-argument text or bytes reader, the optional CPU callable, then the clock. Parse work follows the second timestamp. Use a fresh read of the already identified parent for each sample. In a Python workload, pass `time.process_time_ns` only for that workload. A separate Python observer cannot measure the native process this way. Leave that field absent or collect it in the native process.

For native integration, buffer rows at existing call boundaries and emit them after the measurement. Keep the existing business timestamps. Four distinct samples suffice for inner and outer bounds, one strictly before and one strictly after each endpoint, with two of the four wholly between the endpoints. Samples can be shared between intervals. Do not wait for another tick, extend the window, subtract sampling cost or replace the deadline verdict. Compare against a separate unchanged run to assess observer overhead.

## Seven-page reader projection

Supply an already validated `native-confirmation-reader-clock-v1` projection and zero-based phase. Available markers are `window_start`, `submit_7`, each successful contiguous `page_1` through `page_7`, and, if reached, `confirmation_return` and `confirmation_marker`. The latter two denote different instants. They do not timestamp the final deadline check. A generic trace may carry that additional event if measured.

An optional sidecar uses the same schema and samples as the generic trace. Replace `markers` with `report_sha256`, `phase` and `epoch_ns`. The first two must match the original report digest in the projection and the requested phase. The last is the exact monotonic origin used for that phase's elapsed timestamps, in the samples' domain. A matching label alone cannot establish this origin. Without a known pairing omit the sidecar. Marker differences remain available and all counters remain absent. The adapter performs no report qualification.

## Arithmetic and limitations

Let the marker ticks be S and E with S < E. For each nondecreasing displayed counter, choose A as the last reading wholly before S and D as the first wholly after E. Choose B and C as the first and last of at least two readings strictly between S and E. Equal boundary ticks are excluded. Under the stated assumptions the change between markers lies in [C−B, D−A]. Without two inner readings, the lower bound is zero. Without A or D the program returns no bound. A regressing series is marked discontinuous.

For two readings I and J with timestamp brackets [i₀,i₁] and [j₀,j₁], the read-to-read duration lies in [j₀−i₁, j₁−i₀]. The outer excess is this interval for A,D minus E−S. The inner shortfall is E−S minus the interval for B,C, with the bounds reversed. These measure the sample placement error. They do not bound the kernel's accounting lag, clock quantization error or sampling overhead.

The CPU ratios divide displayed increments in nanoseconds by E−S. The throttle count ratio divides the interval for changes in `nr_throttled` by the interval for changes in `nr_periods`. The lower endpoint uses the largest denominator, the upper the smallest. Results are exact rational strings or null for missing data or a potentially zero denominator. These ratios describe reported counts. Per-thread delays and causal attribution remain unknown. Shared and process CPU can overlap. Do not add them. `throttled_usec` may exceed elapsed microseconds. `attributable_wait_ns` is always null. Same-tick and missing events remain unresolved.

The synthetic example spans 400 ms. Both the outer excess and inner shortfall are 2 to 2.8 ms. The parent delta is 60,000 to 80,000 µs, the process delta is 42 to 44 ms and the throttle count ratio lies between 1/2 and 2/3. These are arithmetic examples only.
