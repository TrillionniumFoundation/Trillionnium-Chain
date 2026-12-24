# Native V6 evidence for the 2026-12-19 system audit

The [public audit](../../docs/development/specs/pon/system-audit-20261219-8d0f/README.md)
explains the bounded claim. The [validation record](native-v6-validation.json)
is copied byte-for-byte from the completed second native run.

[native-v6-evidence.tar.xz](native-v6-evidence.tar.xz) contains the complete retained
first failure, initial applied-source bundle, second-run correction snapshots,
command logs and every recorded before/after source inventory. The
[member manifest](native-v6-evidence-manifest.json) records each exact byte count
and SHA-256. Archive metadata is normalized; member contents are unchanged.

Attempt 1: six original tests passed and the new two-generation test failed when
it read a contribution after normal parent-based cleanup. Attempt 2: all seven
tests, focused strict Clippy and package formatting passed. The correction only
changes the added test's observation of transient contributions and persistent
release/reservation state.

These records use the original Cargo profiles and dependency graph. The native
run covered 204 PNW1 blocks and cold database reopens at 128 and 204. Its later
expiry/refund suffix is application-only M06 execution. It does not claim
continued model training, current hosted CI acceptance, public WAN qualification,
independent operators or production activation.
