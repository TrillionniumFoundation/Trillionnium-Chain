# Executor GroupingProfile callable

This component computes one of the 50 public derived GroupingProfile methods
in a genuine Selfhost HIA object. Its original algorithm inputs are the 17
profile fields in their Rust declaration order. The existing bench profile
source and its component entry retain their original bytes. The new source
owns a request entry point, the two addition-sensitive helpers, and the
entropy accumulator's finite signed binary64 addition and a private logarithm
compatibility path for positive normal ratios of nonzero u64 integers. The
logarithm uses an explicit software fused multiply-add operation with one
rounding; no libc logarithm or FMA is called by the native artifact. The
remaining helpers are explicit imports of the existing implementations. Wrapping stage totals can
make a share exceed one; the entropy then retains the original negative
result. The owned accumulator preserves cancellation and the observed signs
of zero. The existing shared nonnegative adder retains its original contract.

The compatibility logarithm retains Arm's MIT-licensed coefficient and
reduction tables from the exact upstream revision recorded in
log-compat-origin.json. upstream-log-MIT.txt contains the original license.
Its explicit operation order matches the qualified Linux x86-64 FMA
implementation. The prior high-precision Bench logarithm remains unchanged.
The original Rust result on a wrapping regression requires
0xc01ba6f12d572d79; the mathematically rounded intermediate logarithm instead
produced a one-ULP-different final result. This implementation preserves the
observed original method's complete bits for the actual qualified target.

## Borrowed-span contract

The public C symbol is trnm_executor_profile_hia_v1. Its result type is u32,
and its arguments are three pointer/usize pairs: immutable input, mutable
output, mutable scratch. Callers supply live, disjoint, non-null spans.
Alignment of one byte is sufficient. The safe Rust bridge enforces those
ownership requirements through slices and retains no pointer.

The exact request is 160 bytes: EXPM0001, an LE u64 metric, an LE u64 overflow
policy, and 17 LE u64 profile words. Fields 5 and 6 preserve the original f64
bits, including non-finite values; these fields are not consumed by the 50
derived methods. Output needs 24 bytes and scratch needs 2048 bytes.

A successful result is EXPMOUT1, the requested metric and its exact result
word. Integer outputs retain the original 64-bit usize values. Floating
outputs retain binary64 bits, including negative zero. Stage values map
none, ww, wr, rw and mixed to 0, 1, 2, 3 and 4.

All validation occurs before either mutable span is written. Statuses are
checked in this order:

| Status | Condition |
| --- | --- |
| 1 | Input length differs from 160 |
| 2 | Request magic differs |
| 3 | Output or scratch capacity is insufficient |
| 4 | Metric is outside 0 through 49 |
| 5 | Overflow policy is outside 0 or 1 |
| 6 | A checked addition needed by this metric overflows |

Every rejection preserves both mutable spans completely. Every call
preserves input. Success preserves output and scratch tails beyond 24 and
2048 bytes. The selected method uses only the required helpers; overflow in
unrelated profile fields does not reject a simpler getter.

Policy 0 performs the original wrapping additions. Policy 1 rejects only
the relevant original additions: metric 14 checks the sum of reused
placements and retry fallback groups; metrics 34, 37, 38 through 47 and 49
check the two successive stage-hit additions. Saturating subtraction,
integer conversion, ratio rounding, ranking, logarithm and entropy retain
the original method behavior.

## Original method map

| Metric | Original public method | Result |
| --- | --- | --- |
| 0 | `conflict_checks_per_tx` | Binary64 bits |
| 1 | `conflict_hits_per_tx` | Binary64 bits |
| 2 | `candidate_groups_per_tx` | Binary64 bits |
| 3 | `retry_fallback_new_group_share` | Binary64 bits |
| 4 | `retry_fallback_share_of_new_groups` | Binary64 bits |
| 5 | `retry_fallback_share_of_retry_hits` | Binary64 bits |
| 6 | `retry_fallback_scan_share` | Binary64 bits |
| 7 | `retry_pressure` | Binary64 bits |
| 8 | `reused_group_placements` | Integer |
| 9 | `reused_group_share` | Binary64 bits |
| 10 | `new_group_share` | Binary64 bits |
| 11 | `candidate_groups_per_retry_hit` | Binary64 bits |
| 12 | `candidate_groups_per_reused_placement` | Binary64 bits |
| 13 | `retry_scan_reuse_rate` | Binary64 bits |
| 14 | `retry_reuse_salvage_rate` | Binary64 bits |
| 15 | `retry_scan_hit_rate` | Binary64 bits |
| 16 | `retry_scan_misses` | Integer |
| 17 | `retry_scan_miss_rate` | Binary64 bits |
| 18 | `retry_scan_misses_per_tx` | Binary64 bits |
| 19 | `retry_scan_misses_per_group` | Binary64 bits |
| 20 | `retry_scan_overhang_per_hit` | Binary64 bits |
| 21 | `retry_scan_overhang_per_reused_placement` | Binary64 bits |
| 22 | `retry_fallback_share_of_retry_misses` | Binary64 bits |
| 23 | `ww_retry_hit_rate` | Binary64 bits |
| 24 | `wr_retry_hit_rate` | Binary64 bits |
| 25 | `rw_retry_hit_rate` | Binary64 bits |
| 26 | `ww_retry_hits_per_tx` | Binary64 bits |
| 27 | `wr_retry_hits_per_tx` | Binary64 bits |
| 28 | `rw_retry_hits_per_tx` | Binary64 bits |
| 29 | `ww_retry_share` | Binary64 bits |
| 30 | `wr_retry_share` | Binary64 bits |
| 31 | `rw_retry_share` | Binary64 bits |
| 32 | `dominant_retry_stage` | Stage code |
| 33 | `dominant_retry_share` | Binary64 bits |
| 34 | `dominant_attributed_retry_share` | Binary64 bits |
| 35 | `dominant_retry_lead_hits` | Integer |
| 36 | `dominant_retry_lead_share` | Binary64 bits |
| 37 | `dominant_attributed_retry_lead_share` | Binary64 bits |
| 38 | `attributed_retry_hits` | Integer |
| 39 | `unattributed_retry_hits` | Integer |
| 40 | `unattributed_retry_share` | Binary64 bits |
| 41 | `retry_attribution_coverage` | Binary64 bits |
| 42 | `retry_stage_overlap_hits` | Integer |
| 43 | `retry_stage_overlap_share` | Binary64 bits |
| 44 | `retry_stage_overlap_share_of_attributed` | Binary64 bits |
| 45 | `singly_attributed_retry_hits` | Integer |
| 46 | `singly_attributed_retry_share` | Binary64 bits |
| 47 | `singly_attributed_retry_share_of_attributed` | Binary64 bits |
| 48 | `retry_stage_concentration` | Binary64 bits |
| 49 | `retry_stage_mix_entropy` | Binary64 bits |

## Production and qualification

The builder accepts the pinned real compiler and emits a fresh object.
It renames only the public symbol, requires no undefined imports or
relocations, and checks the complete object and archive identities.
It records the full source and mode interval. A source-bound caller
publication must separately bind its ordinary Rust selection point.

Run from the repository root with the actual pinned toolchain and explicit
Rust compiler configured:

    python3 -B -m hia.platform.executor_profile_native_v1.qualify --output /absolute/fresh/external/path

The qualifier includes the entire original executor from the real a20a
commit. It calls each public method directly; it does not translate the
original Rust algorithms into a second reference implementation. Cargo's
actual dependency artifacts and all dependency directories, including
debug/deps when the primary rlib is in debug, are retained.

The original runs use four explicit configurations: debug with overflow
checks, release without checks, debug with checks disabled, and release with
checks enabled. Checked and wrapping native results are compared against
the corresponding actual original results. C11, C++17 and Rust consumers
execute the same ABI corpus with distinct optimization settings. The
corpus includes arbitrary 64-bit profile words, overflow in either stage
addition, unrelated overflowing fields, denominator zero, all stage ranks,
malformed frames, capacity failures and all 512 pointer-residue triples.
All successful floating values are compared as complete bits. Each run records
the actual platform, GNU libc version, loaded libm path and complete library
identity, round mode and the retained logarithm regression observation. The
report rechecks that environment after execution. Qualification covers that
recorded target and does not claim equal bits across other libc versions or
other logarithm implementations.

The consumers retain whole-span canaries, rejection immutability, exact
output tails and the complete native text in their actual executable.
The qualifier also runs the source/path/archive refusal suite and the safe
typed bridge tests. Every failed command and raw stream is retained in the
fresh external output. Results state their actual scope; standalone
qualification does not claim ordinary Executor selection or whole-chain
completion.

## Ordinary Executor selection

The separate `hia-profile-native` Cargo feature selects all fifty public
`GroupingProfile` derived methods through the typed byte ABI. Set
`TRNM_EXECUTOR_PROFILE=selfhost` together with that feature; either half
without the other is rejected. The loader admits the fixed source roster
and complete pinned archive before linking. Publication emits the archive
again with the real compiler and installs the manifest and hex as one
rollback-protected pair.

The selection is currently qualified on the recorded Linux x86_64 GNU
target described above. It preserves every original public field and
method signature. M06's independent `hia-schedule-native` selection and
its three entry points remain separate and can be selected together.

The adapter first requests checked native evaluation of only the requested
metric. A native overflow response reaches the corresponding original
Rust addition in the ordinary crate. That addition retains the crate's
actual overflow-check option and original panic payload. When the crate
uses wrapping arithmetic, the adapter then requests native wrapping
evaluation. Debug assertions do not select the overflow behavior, and
Rust does not calculate the successful metric result.

Generate and install a fresh ordinary publication from the repository root:

    python3 -B -m hia.platform.executor_profile_native_v1.publish --output /absolute/fresh/external/path --install

Run selected ordinary tests with both the feature and explicit profile:

    TRNM_EXECUTOR_PROFILE=selfhost cargo test --manifest-path trillionnium/Cargo.toml -p trnm-executor --features hia-profile-native

The finite publication controls exercise stale or malformed source and
archive records, source links, changed output modes, exact prior-byte
rollback, and preservation of a concurrent output replacement, deletion,
or mode change. Ordinary Cargo execution and cross-configuration parity
are separate evidence from standalone ABI qualification.

Run the complete ordinary qualification, including four actual Cargo
configurations, original-source comparisons, independent selection,
co-selection with M06, strict Clippy, and selection refusals:

    python3 -B -m hia.platform.executor_profile_native_v1.qualify_ordinary --output /absolute/fresh/external/path
