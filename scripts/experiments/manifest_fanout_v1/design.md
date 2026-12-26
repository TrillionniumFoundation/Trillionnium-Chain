# Shared publication and independent readers

## Frozen comparison

The fitted input is the seed-zero split (split index 0) of the point
and mixed workloads archived in [the original experiment](../manifest_packing_v1/README.md).
All cuts are fixed in [certificates.json](certificates.json) before computing
the following fresh observations. The choice of scenarios and constraints
used those earlier results. This is a local design record, with no external
registration or independent data owner.

* Certificate SHA-256 is 71ba152ac618361311aa81702c0c6bfff00263d6bff12b9e0ab9027cc70c09a9.
* Generator SHA-256 is 9bb758cc9c194db4f0cb8aab6e81adfb0d3915a5b47d3049a899528d0665e11b.
* Two disjoint seed panels each have 64 independent release windows of
  256 steps. Each starts cold, with a publication of all components.
  A provider announces each revised group once per directory. One, four
  or sixteen readers have independent persistent caches. They share the
  revision sequence. Smaller cohorts are prefixes of larger ones.
* Point reads select one component uniformly. Mixed demand selects
  individual, three-component and complete requests with probabilities
  1/4, 1/2 and 1/4. A further sensitivity panel draws mixed traffic but
  redirects three quarters of component choices and module writes to
  a shared hot module which rotates every 32 steps. This changes both
  locality and update correlation.
* Evaluate d = 1, 2, 3 and 4. Compare one shared layout, a layout chosen
  for each known d, the previous single-reader two-regime design fitted
  for that d, and fixed widths one, three and six. Include an oracle for
  each panel, reader count, d and traffic type.
* Primary statistic per seed is the largest excess over each own oracle,
  across point and mixed traffic, all reader counts and directory counts.
  An improvement requires a strictly smaller worst excess for the d-aware
  multi-reader design than for the d-aware single-reader design on **both**
  seeds. Report every comparison including ties and losses. Score the
  hot-module sensitivity separately without refitting. These deterministic
  summaries do not estimate an effect on a real deployment.
* The payload, single-record lookup and announcement prices stay as in
  the earlier experiment. No extra message between readers is assumed.
  There is no TTL, capacity eviction, demand-dependent churn, network
  outage, consent transfer, training or execution-time measurement.
