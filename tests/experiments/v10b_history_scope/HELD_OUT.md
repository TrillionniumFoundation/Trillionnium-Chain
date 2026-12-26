# Held-out projection rule

After the 64-step smoke measurement, select a width independently for each original projection by minimizing total nanoseconds over the six smoke orders, breaking exact ties toward smaller widths. Use only the short post-recovery data. The selected widths are record 32, block 1, parent 32 and delta 8. Freeze these four choices before either long extraction is available.

For each of the two long processes report the sum of the corresponding separate measured scans per round, query count and typed row count. Compare it with consistently using width 1, 8 or 32. Report all stages and retain slowing or inconsistent outcomes. Mixed results are sums across separate measured scans. No interleaved mixed verifier or new production read path is measured. This local declaration has no external timestamp.
