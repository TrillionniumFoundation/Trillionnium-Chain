# Research work-schedule anchor and target-route projection v1

This is a pure, bounded native foundation for the original private
`branch_anchor` and `required` operations in
`trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs`.
It uses the original checked chronological Point projection and does not
reconstruct or authenticate history, validate proof-of-work, choose consensus
policy or compute a new target arithmetic implementation. Existing Rust
retarget and ASERT remain the target-math authority at the boundary. The
explicit route returns the exact arguments needed by those existing owners.
No production selection or ordinary Node admission ownership is asserted.

Input: exact little-endian frame of (160 + 80n) bytes, (0 \le n \le 4096).
Offsets in the 160-byte header: magic `NWTG0001` (0), operation 0=anchor /
1=required route (8), policy 0=fixed / 1=anchored ASERT (16), activation
(24), legacy interval (32), count (40), spacing (48), half-life (56),
profile identity (64, 32 bytes), initial target (96, 32), pow limit
(128, 32). Each chronological Point row has block hash (0,32),
height (32,8), timestamp (40,8), target (48,32). The first row is the
original genesis point, when present. Profile construction and checked
context validation remain prerequisites, not things this raw projection
purports to replace. Fixed profile uses canonical zero activation/half-life.

Output: first 192 bytes of disjoint mutable output; zero-initialized only
after successful route selection. Words are LE u64 and hashes retain their
original bytes. Offsets: tag 0, target 8, limit 40, anchor profile 72,
anchor block 104, anchor height 136, first/anchor-parent time 144,
current parent time 152, intervals 160, spacing 168, half-life 176,
legacy retarget source index 184. Unused fields are zero. Tag 0 is no
anchor, 1 anchor present, 2 fixed target, 3 legacy held target, 4 legacy
retarget argument set, 5 anchored ASERT argument set. ASERT receives signed
time difference derived by the actual math owner as
`i128(parent_time) - i128(anchor_parent_time)`; no unsigned clipping.
An absent anchor is a successful observation only for the anchor operation;
a required anchored route without an anchor refuses.

Statuses: 0 selected successfully; 1 frame/shape/count invalid; 2 short
output; 3 unknown/noncanonical projected profile/operation; 32 required
history absent / legacy source unavailable; 33 parent height increment
overflow; 34 next height horizon; 35 required anchor missing; 36 impossible
anchor-height subtraction in malformed raw context. Statuses 1–3 and 36
are transport/context guards, not new original semantic errors. Refusal
leaves output and scratch unchanged. Input remains unchanged in every case.
The current public Rust checked context cannot produce malformed raw
profiles or impossible anchor contexts; those controls are classified
separately.

The Rust differential adapter calls the actual locked original crate's
`CheckedBranchSchedule::from_parent_first`, its genuine `anchor()` and
`required_target()`, and invokes the original downstream
`consensus::retarget` or `asert_target` with the projected route arguments.
It asserts that the resulting target is the original checked target before
emitting the expected native projection. Synthetic histories are schedule
fixtures, not authenticated blocks. Test both native Direct and Selfhost;
negative raw-frame controls exercise the boundary separately.
