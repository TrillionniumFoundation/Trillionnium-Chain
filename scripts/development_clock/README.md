# Conditional time intervals for offline development records

A standard-library arithmetic tool for ordered observations. It has no clock
source, network, authority or qualification role. No runtime, time limit or
protocol configuration is modified. Synthetic inputs are examples only.
Callers must justify event order, clock continuity, anchor accuracy, rate
bounds and timestamp errors separately. A successful computation does not
establish any of those premises.

## Usage

From this directory run with Python 3.11 or later.

```sh
python3 -ISBO clock_intervals.py < example.json | cmp - example_result.json
python3 -ISBO test_intervals.py | cmp - checked.json
```

The development-clock-constraints-v1 input has a rates mapping and an ordered
events list of 1 to 127 entries. Labels are distinct. Local observations are
closed integer nanosecond intervals. An optional model_anchor_ns interval
uses the common model time axis. A null anchor provides no absolute constraint.
Use different domains across an unmeasured discontinuity, process namespace
change or reboot. A null domain or missing domain contract contributes only
causal order and any explicitly provided anchor. Never infer causality by
sorting unrelated machine timestamps.

## Derivation

The minimum and maximum rates express model nanoseconds per local nanosecond
in parts per million. For ordered events bracketed by [a,b] and [c,d] in a
continuous domain, timestamp uncertainty E on each read gives an elapsed
bracket [max(0,c−b−2E), d−a+2E]. Multiply each end by the corresponding
rate divided by one million and round outward. Associate each event i with
one model coordinate t_i and the reference origin with t_0. An upper bound
t_j−t_i ≤ U gives an edge i to j weighted U. A lower bound L gives a
reverse edge of weight −L. Concatenating edges adds bounds. All-pairs
shortest distances give the tight bounds for this finite difference system.
A negative cycle is inconsistent. Missing finite paths remain null.
Tightness is relative to the derived difference system. Separate outward
rounding and pairwise projection can discard correlations in a physical model.

The example deliberately crosses a domain boundary without a new anchor.
Causal order supplies a lower bound on the last event, while the upper bound
remains unknown. A related helper for the M15 floor interval uses a half-open
upper endpoint. Keep that convention separate from the closed event intervals.

The finite suite compares the difference solver with direct assignments for
16,000 small three-event networks. It also checks elapsed intervals, nested
observation brackets, clock-domain changes and rational M15 arithmetic.
