# Accepted research work-schedule timestamp window append v1

This bounded native foundation projects one **already accepted** timestamp
onto the chronological recent-11 window and all-prefix maximum, separately
from original history authentication, target math, proof replay and the
final cancellation/commit checkpoint. The original Rust owner is
`trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs`:
`median` takes the last 11 chronological points then sorts and indexes
floor(length/2); `IncrementalWorkSchedule::finish_append` computes the
max of the previous all-prefix maximum and accepted header timestamp before
its final cancellation checkpoint. The original publisher remains solely
authoritative. This does not duplicate the existing raw consensus
`cw_time` time/future-refusal operation, which does not produce a
chronological accepted successor window.

Input is an exact 120-byte LE frame: magic `NWSW0001` (offset0),
prior window count (8; 1..11), previous all-prefix maximum (16),
already accepted timestamp (24), then 11 chronological timestamp slots
(32..120; oldest retained first). Unused slots must be zero; previous
maximum must be at least each retained timestamp. Valid input comes from
the original actual chronological checked prefix. The supplied maximum is
not independently authenticated by this bounded projection.

Output is the first 112 bytes of a disjoint mutable buffer:
successor count (0), upper median (8), updated all-prefix maximum (16),
then 11 chronological timestamp slots (24..112), unused slots zero.
Append retains all prior slots when count < 11 and drops exactly the
oldest slot when count = 11. Thus old maxima remain in the independent
maximum even when no longer in the recent window. Median is unsigned u64
rank selection, not a destructive sort of the chronological output:
for a nonempty finite window with rank k=floor(n/2), a sample value x is
selected iff count(v<x) <= k < count(v<=x). Sorted rank k always has such
a value, and overlapping rank intervals imply the same value, so duplicates
and even-length upper-median rules are exact. The scan has at most
11 candidates and 11 comparisons per candidate. It handles 0 and u64::MAX
without addition to timestamps; no signed conversion or sentinel value
is used as a timestamp. The mathematically unreachable exhausted-rank path traps explicitly rather than supplying a value.

Statuses: 0 projection succeeds, 1 invalid frame/marker, 2 short output,
3 invalid prior count, 4 nonzero unused timestamp slot, 5 maximum
inconsistent with a retained slot. Shape precedes output, output precedes
count, and chronological used-slot checks precede unused padding checks.
These are raw boundary guards, not new original schedule semantic
refusals. A raw projection is not a history or timestamp acceptance
decision. All refusals leave input, output and scratch unchanged; success
preserves input/scratch and output suffix. No ordinary Node feature,
settings, caller selection or production consensus authority is introduced.

The differential uses the actual locked original Rust crate:
preactivation synthetic checked history observes the private median at
the exact MTP refusal/acceptance boundary and the original all-prefix
maximum; actual PNH1/PGH2 packets go through ordinary Node.make/admit and
IncrementalWorkSchedule append, then next_context is compared to
original full checked reconstruction. These are distinct from raw random
rank/ABI controls. Nothing claims that a synthetic history is an
authenticated block or that this standalone kernel may publish a commit.
