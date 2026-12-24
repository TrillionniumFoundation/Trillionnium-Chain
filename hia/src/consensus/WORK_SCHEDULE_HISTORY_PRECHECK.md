# Research work-schedule historical precheck

This development-only HIA leaf implements the ordered namespace, parent,
height, required-target and time prechecks of the pinned original
`CheckedBranchSchedule::check_historical_header` in
`trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs`, and the two
clock eligibility thresholds. It consumes a projection of an *already checked*
parent context. It does not construct or authenticate a checked branch, derive
its target/median, validate a PoW, issue a historical statement/work score,
select a branch, or change any production behavior. No consumer is switched.

The exact 336-byte input has magic NWSH0001, followed by four 32-byte expected
hashes (network, parameters, parent, required target), seven little-endian u64
(parent height, parent time, median, maximum ancestor time, skew, policy tag,
activation height), four 32-byte candidate hashes in the same order, and two
little-endian u64 (candidate height, time). Policy tag 0 requires activation
zero; tag 1 requires activation 1..4095. The output is the two u64 little-endian
eligibility thresholds (candidate then branch); any later bytes remain unchanged.
Scratch is unused. Status 1 is malformed local frame, 2 short output (after
ordered semantic checks), 32 namespace, 33 parent, 34 height, 35 required
target, 36 nondecreasing time and 37 median time past. Error paths do not mutate
output. The activation block is not subject to the new nondecreasing rule.
The maximum ancestor time is not assumed equal to the parent time.

The differential operation invokes the actual original Rust crate built with
locked dependencies, using a real `Profile` and
`CheckedBranchSchedule::from_parent_first` for each context. Cases include
compound failures, fixed/anchored and activation boundaries, a nonmonotone
checked prefix, saturating clock eligibility, and u64 time boundaries. This
independent leaf does not close consensus-research or production gates.
