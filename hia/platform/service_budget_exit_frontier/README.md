# Owned Linux exit leader: two-frontier stat comparison

This qualification-only native leaf compares two fixed-width stat projections
from the same leader held across two original observation frontiers. The
[original owner](../../../scripts/llm_runtime_exit_observation.py) still
opens, identifies, and holds the pidfd, process, task directory and task
roster. It verifies the status, namespace coordinates, ownership and all
group members before issuing its own exit-only observation. This leaf cannot
create that observation or replace any of those original procedures.

The native input contains exactly 136 little-endian bytes: positive expected
visible PID and PPID, optional expected starttime ticks (0 if not supplied by
the caller), 56-byte first stat projection, and 56-byte second projection.
Both projections use the exact [native stat projection ABI](../service_budget_proc_stat/README.md).
Both must have the same expected PID and PPID, identical positive starttime,
zombie state (Z), PF_EXITING set, PF_KTHREAD clear, zero virtual bytes and
zero stat RSS pages. These zero stat columns indicate only what the observed
kernel row says in this exit-only diagnostic; no RSS budget or physically
released memory is inferred. The checked outer extent returns 100 on
mismatch; the leaf returns 105 for identity/starttime mismatches, 104
for other exit-only value mismatches and 0 for the checked relation.
The status code order is private; it is not an original public error code.
The output and scratch are never written.

The test starts an actual three-thread child, retains the same pidfd and
no-follow task directory across the live and exited states, and independently
compares the original owner before exit, at two actual original
exit-only frontiers, and after reap; after reap the old directory cannot
supply a new sample. Both HIA emitters consume native stat projections of
the exact physical reads. Live/live and either live/exit pairing are
refused. Only the original bounded exact wait4 path can authorize any
terminal accounting; no test here establishes that the four-second service
window, original placement, or 16-worker pressure gate passed.
