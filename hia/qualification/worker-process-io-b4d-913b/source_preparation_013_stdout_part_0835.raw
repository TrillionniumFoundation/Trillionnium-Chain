# M00 market reputation finite scalar cross-target evidence

This observation binds the unmodified market reputation HIA program and
original Rust value definitions/test fixture at Chain commit
`3c6d6da586a1bad0d72612fc9495b2b8ea934548`. The frozen original test's
`build_reference` removes only serde import and serialization derive
decorations to compile its value-only reference. The same exact adapter
and all three original fixture methods' assertions generated the admitted
71,178-row input and original result. Fresh pinned Rust 1.95 x86-64 and
AArch64 reference executables reproduce every output; the original five
inline Rust tests also ran successfully on each target.

The unchanged reviewed stock scalar LLVM emitter produced exactly
`reputation_score_bps` and `reputation_tier` as C scalar exports for
both Linux LP64 targets. Actual native x86-64 LLVM, QEMU AArch64 LLVM and
an independent freshly emitted stock Direct x86-64 replay each produced
the complete exact original output, byte for byte:

- All 65,536 possible u16 tier inputs, including out-of-range values.
  Counts are 2,001 trusted, 3,000 watch and 60,535 restricted.
- All 5,642 original score cases: 10 explicit boundary rows, 3,584
  Cartesian rows and 2,048 seeded full-width/near-saturation rows.

The original adapter, fixture source, complete input/output, emitted
objects and IR, compiler receipts, all replay binaries and original Rust
test binaries are archived. Recompilation produced identical LLVM objects.
The unmodified compiler rejected an unsupported target and two tampered
IR inputs. Seven wrong-architecture ELF admissions were refused; each
admitted binary was checked for target, loader, executable entry and
expected executable symbols, nonexecutable stack and non-WX load segments.

Reproduction uses the exact pinned Rust and upstream compiler identities
and the archived scripts. Compile the generated adapted Rust reference
with edition 2021 and overflow checks enabled for each target, use the
same options plus `--test` for its inline tests; link the replay harness
with edition 2024, optimization, and exactly one corresponding archived
object. The ARM64 linker is aarch64-linux-gnu-gcc, with QEMU user-mode
and the recorded sysroot. Build absolute source/toolchain paths are
remapped; no personal paths are published.

This is a bounded scalar cross-target result. It is not physical ARM64,
not ordinary selected M00 consumer cross-target admission, and not whole
M00 or Chain qualification. The stock compiler gate, default route,
component pins, source, and production authority remain unchanged; HOLD.
