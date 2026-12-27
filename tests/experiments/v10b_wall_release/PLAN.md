# Release at the first eligible measured wall reading

Keep production work and signed packet timestamps exactly as in the two-clock
comparison. After the nominal start and before construction, wait for the
first sampled wall reading at or above the prefix-relative timestamp less the
120 s development allowance. Pass prefix time plus the integer relative wall
seconds directly into both live admission and activation calls on both
owners. Use the original recorded view time for query and receipt comparisons.
The archive is already prepared before this clock starts.

Measure effective delay and original schedule debt separately. Count attempts,
delayed starts and raw 6 s deadline misses. Compare 1.15 s on 16+16 and
128+80, then 8.4 s and 10 s on 128+80. The 8.4 s last due time is 673.6 s
versus the final eligibility time of 680 s. The 10 s case is matched.
Keep 25% CPU, 2 GiB and zero swap. Use an explicitly separate 1,100 s
service limit instead of the earlier 500 s wall limit because the planned
arrivals alone reach 800 s. Never count these runs toward a 500 s test.
Check final IDs, balances, receipts, copies and all handoffs across runs.
One host, one relative clock and one development configuration only.
