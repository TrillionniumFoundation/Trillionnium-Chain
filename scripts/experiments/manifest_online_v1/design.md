# Forecasting layouts from completed cold releases

This is a finite synthetic transfer experiment. The only live inputs used
to choose a layout are the configured directory count and previous
releases' component reads and changes. No future counters, future regimes
or model labels are available. Counting all possible group costs after
each release assumes local access to complete component traces. Peers
do not automatically have such information.

* Use the previously published [demand generator](../manifest_fanout_v1/demand.py)
  and [frozen fits](../manifest_fanout_v1/certificates.json). The new
  seeds are 59308401, 59308402 and 59308403. Each release starts with
  a full publication and empty reader caches. Generate 96 releases of
  256 steps per seed for each of four separate schedules. Adjacent
  schedules use distinct deterministic streams. Readers 1, 4 and 16
  use nested prefixes of the same draw. Directory counts are 1 and 4.
* The primary demand sequence is point, mixed, hot repeated twice with
  16 consecutive releases in each regime. The other sequences are
  alternating point and hot, always hot, and an independent draw of
  point, mixed or hot per release. For independent draws use a uniform
  two-bit rejection sampler. They are descriptive controls.
* In each release score each admissible interval by application bytes
  d(7257r + 10597p) + (358 + payload)m. Here r counts reader lookups,
  p counts common provider publications and m counts reader cache
  misses. Stick to the previous 48 components, domain boundary at
  component 24, contiguous groups and cap of 16,384 bytes.
* In priority order use the published directory fit, fixed widths 6 and
  3, the optimum from one release ago, the optimum from two releases
  ago, and the optimum on up to eight previous releases. Missing history
  uses the directory fit. Within a shortest path prefer the smaller
  immediate predecessor at each tie. Select the **leader** by minimum
  cumulative past bytes among these six strategies, breaking ties in
  the listed order. The first choice is the directory fit. Record the
  previous-history optimum over all releases as a separate baseline.
* Evaluate the clairvoyant per-release minimum and the best single
  layout for all 96 releases, neither eligible for online selection.
  Verify integer inequalities for leader stability and single-lag drift.
  Record bytes, changes after the initial choice and lead over the best
  fixed layout. Positive lead divided by changes gives the break-even
  uniform additional bytes per layout change. A zero or negative lead
  gives no strictly positive margin.
* The primary criterion is strictly lower total leader bytes than the
  **best fixed layout in hindsight** separately for every phased
  sequence, seed, reader count and directory count (18 comparisons).
  Report the numerator even if this criterion fails. Also report the
  largest excess over the dynamic minimum for each method and schedule.
  Do not substitute an average, remove losing panels, or refit the
  strategies after seeing the outputs.
* Require exact agreement between independent CPU dirty-bit replay
  and T4 prefix maxima, covering all releases, intervals, reader counts
  and the ordered trace digest. All inputs are synthetic. Runtime
  evidence is separate from transfer estimates. There is no inference
  on time to finality, activation rights or network throughput.
