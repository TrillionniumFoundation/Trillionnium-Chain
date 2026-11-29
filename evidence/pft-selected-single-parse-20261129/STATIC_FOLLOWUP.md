# Static follow-up: where a separately registered cost study would be useful

These are source-reading observations at Chain
`9c1d9e310caf7ce859b374965f4debcd83d78938`. No additional experiment was run after
the unfavorable complete-process result. None of these items closes a blocker.

## Feature decimal conversion is a larger candidate than another weight cache

The retained input contains 7,872 feature scalars (192 rows times 41 features),
compared with 123 weight scalars. Its JSON packet is 160,095 bytes, compared with
6,330 candidate bytes. In
`trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/json.rs`, numeric tokens
first pass through `serde_json::from_slice::<Number>`. Floating tokens then pass
through Rust's `str::parse::<f64>` and `Number::from_f64` to preserve the original
decimal token's exact binary64 rounding. This is two numeric conversions for
floating feature tokens before the later matrix-to-byte conversion.

Removing the second conversion without replacing its correctness guarantee would
reintroduce the retained historical decimal-rounding defect. A possible separate
study would validate JSON numeric grammar and integer classification without first
converting floating values, then perform the exact floating conversion once. It
must preserve duplicate fields, all original size/depth/node limits, invalid JSON
refusals, integer type/range behavior, signed zero, normal/subnormal handling and
the existing decimal tie cases. The actual selected-owner checkpoints and their
ordering would still run unchanged. This is a testable hypothesis, not a measured
time attribution or recommendation to change the parser now.

## Preserve the arithmetic profile and every live check

`pft_readout_f64_v1.rs` consumes the same 192-by-41 input and 41-by-3 weights,
performing 23,616 rounded products per call and an exact-sum reduction for each of
576 outputs. Replacing those reductions with ordinary BLAS would change the
registered numeric profile. The historical qualification already retains low-bit
differences between BLAS and the exact-sum reference. Moving or reducing live
resource/withdrawal checks would also change the owner's contract. Neither is an
acceptable way to make this result look faster.

The measured cold-child boundary includes executable-byte identity verification,
cache/manifest readback, SQLite owner reopening and output serialization in
addition to the repeated readout loop. Those fixed costs and the loop's costs must
remain separately visible. The present experiment does not apportion CPU time
among these components. A later study would need a declared measurement design
before attributing a whole-process result to any single component.

## Keep the independent service-pressure problem separate

The #1035 arm64 four-second confirmation failure occurs in the original public
service/confirmation path, not this PFT readout example. A readout-loop result
cannot discharge that gate. Any proposed service fix must retain the original
honest packets, six-depth confirmation requirement, four-second window, resource
limits and all live permission/withdrawal checkpoints, with original failed
observations kept alongside the candidate result.
