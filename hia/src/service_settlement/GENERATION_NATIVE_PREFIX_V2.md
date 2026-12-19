# Single-call native Prepare → Intent → BindJob

[generation_native_prefix_v2.hepta](generation_native_prefix_v2.hepta) replays
a bounded, empty-start, one-record positive lifecycle in one HIA call. It
allocates private loans for the unchanged Prepare, Intent and BindJob reducers.
Native code supplies the next reducer's state from native earlier outputs
and exact statement/event bytes; a caller cannot substitute a returned record
ID, previously accepted anchor, dispatch bit, funding fields or operation.
It publishes all resulting fields only after the last reducer accepts.

Private input: 100-byte original configuration, 866-byte original Prepare
event, 249-byte original Intent event, and one original BindJob event (133–645
bytes). The complete range is 1,348–1,860 bytes. Required scratch is 1,264
bytes. Output (249 bytes plus exact original Borsh job) carries a little-endian
u64 job-byte length, record flags, record ID, Task ID, final anchor, and the
exact retained ProviderJob value. Caller scratch and output suffixes are not
used for ownership. Private bad shape, capacity and allocation refusals are
101–103; a reducer refusal is prefixed 1000, 2000 or 3000. No refusal publishes
an output. The standalone reducer entry points have unchanged ABI, now
delegating to the same named HIA bodies.

The [test](../../tests/test_settlement_generation_native_prefix_v2.py) runs
exact original cold-reopened SQLite histories on both pinned HIA emitters,
checks unchanged original state data, and tests early, middle and late
refusals. Early assembly caught duplicate names and a wrong drop spelling;
both were corrected before differential qualification. This does not
implement the original full journal owner, other replay sequences, atomic
SQLite closing/fencing, or external dispatch/payment authority.

A separate physical test connects the actual admitted SQLite snapshot's
observed bytes to this single native semantic call. A structurally valid and
rehashed wrong record ID still passes the physical integrity gates but this
native reducer refuses it without output. The qualification fixture transports
exact observed BLOB bytes; it is not a persistent replay owner.
The first joined fixture was refused by the carrier's disposable path fence;
a correctly named isolated temporary directory was used without changing or
bypassing the carrier's path validation.
