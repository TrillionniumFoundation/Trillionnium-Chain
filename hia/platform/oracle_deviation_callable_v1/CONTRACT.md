# Oracle signed deviation callable, v1

The Linux x86-64 System V entry `trnm_oracle_deviation_v1` accepts five unsigned 64-bit words: operation, a, b, c and d. It returns one unsigned 64-bit value. The entry has no pointers, imports, allocation, callbacks or retained state.

| Operation | a | b | c | d | Result |
| --- | --- | --- | --- | --- | --- |
| 0: deviation | value low word | value high word | baseline low word | baseline high word | deviation in basis points, from 0 through 10,000 |
| 1: boundary | deviation, u32 | maximum deviation, u32 | reserved zero | reserved zero | 1 if the boundary is reached; otherwise 0 |

For operation 0, each low/high pair is the complete two's-complement representation of one signed i128 value. Every bit participates in equality, signed ordering, absolute difference and the baseline's unsigned absolute value. A negative baseline is valid, including i128::MIN.

The operation preserves the original Rust evaluation order:

1. Equal value and baseline return zero, including the pair (0, 0).
2. A zero baseline with a different value returns the 10,000 cap.
3. The unsigned absolute difference is multiplied by 10,000 with saturation at u128::MAX.
4. That saturated numerator is divided by the nonzero unsigned absolute baseline, using integer floor division.
5. The quotient is capped at 10,000.

Saturation occurs before division. In particular, deviation(i128::MAX, i128::MIN) is 1 and deviation(i128::MIN, i128::MAX) is 2. Replacing the saturating multiplication with wrapping multiplication changes this contract and is rejected by the retained Rust declaration check.

For operation 1, the result is true when deviation exceeds the maximum, or when deviation equals a nonzero maximum. The pair (0, 0) is false. Maximum zero with positive deviation is true. Both arguments retain the complete u32 range; this operation does not impose the 10,000 arithmetic cap on its inputs.

Unknown operations, nonzero reserved words and arguments outside an operation-1 u32 field return 100,000. This value is outside both valid result domains. Operation 0 uses all four argument words and has no reserved bits.

The reference contract is exactly the two original Rust function declarations `deviation_reaches_boundary` and `deviation_bps`, plus `MAX_DEVIATION_BPS_CAP`: 670 bytes with SHA256 `fd9fb168b9c4270c703dbbe9e9166b37475f9b9f6010d564ceb526d493aa58d3`. Selection attributes preceding these functions are outside their bodies. The unselected original bodies remain byte-for-byte unchanged; the selected Rust aliases call the HIA entry.

The migration owner is `oracle/deviation-callable-v1`. Its native source is the single explicit `entry.hepta` leaf with no includes. Its Rust caller witnesses are exactly `Cargo.toml`, `build.rs`, `deviation_build.rs`, `src/deviation_hia.rs` and `src/lib.rs` under `trillionnium/crates/trnm-oracle/`. The builder records all five in its source interval.

A successful native archive build qualifies emission only. Ordinary Cargo qualification must separately verify the original Oracle test suite, explicit feature/profile selection, source-bound archive loading, parity against all eight retained callable tests in both debug and optimized modes, complete native instruction bytes in the actual executables, and unchanged source intervals. This leaf does not activate production, complete the Oracle migration, or accept retirement of the original Rust owner.
