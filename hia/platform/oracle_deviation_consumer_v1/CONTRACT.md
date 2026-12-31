# Ordinary Oracle deviation consumer v1

## Native selection

The `oracle-deviation-candidate` feature and
`TRNM_ORACLE_DEVIATION_PROFILE=selfhost` select the source-bound
`trnm_oracle_deviation_v1` entry on Linux x86-64. Both directions of the
feature/profile contract are checked by the original Cargo build path. The
`oracle_deviation_hia` cfg is emitted only after the loader validates the
complete manifest and archive.

The Rust adapter passes the two 64-bit words of each signed 128-bit value to
operation 0 and decodes the result in 0..=10,000. Operation 1 accepts two u32
operands and returns an exact Boolean for the original inclusive positive
boundary. Reserved or invalid scalar inputs return 100,000. An invalid native
output is rejected by the adapter.

## Ordinary semantics

Both `OraclePolicy::validate_snapshot` implementations and
`validate_snapshot_observed` reach the native deviation operations through the
same private helper aliases. Original canonical IDs, window checks, hash
validation, freshness, quorum and update-rate ordering remain byte-bound through
the whole-crate selection inverse.

The deviation result retains the exact existing order: equality, zero baseline,
unsigned absolute difference, saturating multiplication by 10,000, division by
the unsigned absolute baseline, and the final cap. Signed extrema retain the
existing Rust saturation behavior. The comparison rejects equality at a positive
threshold and accepts zero deviation at a zero threshold.

## Source binding and publication

The loader and publisher bind the same ordered 37-input source roster, including
the complete ordinary caller, typed adapter, native source, fixed toolchain,
registration and retained ID, policy and snapshot qualification machinery.
Native machine code, the deterministic archive, original Rust declarations and
the complete restored original Oracle crate have exact identities.

Publication stages both outputs privately, checks the complete physical file
state before each replacement and validates the installed pair. Cleanup and
rollback require ownership of the exact current file state and bytes. Foreign
writes to prepared or installed files are preserved, including same-inode,
same-byte rewrites. The original publication error remains observable.

## Qualification

The ordinary qualifier executes all 118 original tests in every actual profile.
It covers all independent ID, policy, snapshot and deviation feature selections
in debug and release through the original retained qualifiers and the sixteen
deviation-enabled profiles. Each profile runs strict Clippy and retains the
complete test executable and Cargo loader.

The native fixture executes all eight scalar tests in both build profiles,
including every i8 pair, signed 128-bit boundaries and carries, multiplication
saturation, floor and cap boundaries, deterministic full-width pairs and complete
u32 boundary checks. Actual call counters and complete machine-code placement are
checked in both retained executables.

The qualifier preserves all source, loader, profile and publication negative
controls, all original command budgets and complete command streams. Source,
compiler and Git intervals are checked before and after execution. Reports name
the actual source head and distinguish callable, ordinary consumer, downstream
Node/Worker and whole-chain qualification.
