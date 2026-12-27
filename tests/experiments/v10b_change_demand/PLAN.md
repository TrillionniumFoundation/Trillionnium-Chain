# Direct observation of current-view service during planned changes

In the first current-view tests few scheduled queries happened to fall
inside the replacement interval. Here every planned change generates a
read on the same host clock just after the latest batch has been verified,
before checkpoint handoff starts. It requests that batch again using the
native current view. At change height h the batch was included at h-6.
Add exactly one such read per change, alongside the unchanged 6 and 8 s
reads anchored at producer readiness. Compare the same physical receiver
change with blocking copy and service by a retiring handle. Both modes
read the previous handle once more after successor verification.

The extra reads retain the verification mark, even if an earlier request
has priority. Their zero period tag identifies local demand. It does not
mean a zero response budget. Count every response within 250 ms and 1 s,
p95, maximum and serving reader, separately for 5 local change requests
and 100 scheduled requests per full trial. Keep lateness from the original
plan for 80 blocks, startup, 1 s production binding and all native check
results. Report the estimated gain in delay only where the comparison
is meaningful. No WAN service or guaranteed operator independence.

Run one pilot per mode. Use copy then serve at 1,150 ms, serve then copy
at 1,300 ms, copy then serve at 1,300 ms and serve then copy at 1,150 ms.
The 1,150 ms cadence corresponds to the longer of the earlier historical
delivery settings. The 1,300 ms cadence is a separate lower offered rate.
The earlier one-second run remains in the evidence set. Keep the 25% CPU
cap shared across all threads and subprocesses, 2 GiB and zero swap,
120 of 128 retained, 10 s lead, ten 256-transfer blocks per sixteen,
and changes at 135, 151, 167, 183 and 199. No changes to the node libraries.
