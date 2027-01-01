# Grouped-shard byte totals, HIA v1

This candidate replaces the arithmetic in the ordinary grouped storage
planner's `original_bytes` call. The original complete Rust function remains
the reference and the default path. The selected path reads the same immutable
contract fields in the same chunk/slot order and executes every checked
addition in the separate HIA program. It does not alter contract validation,
the stored format, hashing, repair, reservation, journal state or provider I/O.

One native call covers one chunk. Its 72-byte little-endian input contains
previous source bytes at 0, previous wire bytes at 8, the first slot's `u32`
source bytes at 16, four zero reserved bytes at 20, and the six `u64` slot wire
lengths at 24, 32, 40, 48, 56 and 64. The 16-byte output contains the new source
total followed by the new wire total. Scratch is unused. There is no additional
chunk-count bound: the Node adapter carries successful totals through the
original slice traversal, including the empty slice.

The kernel first adds source bytes, then the six wire lengths in their original
order. Every addition detects unsigned overflow before proceeding. Status 1
is the original `NATIVE_CELL_GROUPED_SIZE` refusal. Status 102 denotes malformed
buffer shape or nonzero reserved bytes. No output byte is written before all
seven additions succeed. Every unexpected full-width status becomes
`NativeContract`; no high 32 bits are discarded. The unsafe export requires
valid disjoint live spans; the safe caller establishes those preconditions.

The safe Rust boundary uses private disjoint input/output/scratch arrays,
checks unchanged input and guard/tail bytes, requires refusal to leave output
unchanged, and checks monotonic totals before returning success. It performs
no replacement Rust arithmetic and has no fallback. The independently emitted
E3 object is Linux x86-64 with one exact export and no imports. The candidate's
new explicit feature/profile must be selected together; target and complete
source/archive admission are separate build requirements.

The external arithmetic differential tests execute the unchanged complete
original Rust function over typed snapshots of its `u32`/`u64` getter values,
and the real new safe boundary/adapter linked to the actual HIA object. Those
snapshots exercise this arithmetic domain, not full Node contract validation.
Whole Node, original integration methods, final committed-source checks,
AArch64 support and production activation require their own real validation.
No such outcome is implied by Core admission, emission or this narrow test.
