# Bounded signed Q24 residual

`q24_ridge_residual.hepta` implements the `QRR1` single-coordinate numerical
contract from [the earlier implementation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/ddd93bd390caed42952809ef09cba975a0ba95b9).
The source is retained byte-for-byte. Its integration adds actual execution
through both the pinned direct emitter and the pinned self-hosted compiler,
automatic component-test discovery, and a fresh independent Rust comparison.

## Exact integer computation

With `Q = 2^24`, four raw candidate coefficients `w_j`, one prior coefficient
`p_i`, a Q48 Gram column `S_ji`, a Q48 right-hand side `T_i`, and raw ridge
parameter `L`, the returned signed integer is

\[
r_i=\sum_{j=0}^{3}w_jS_{ji}+Q\bigl(L(w_i-p_i)-T_i\bigr).
\]

The input restrictions are `0 <= i < 4`, `|w_j|, |p_i| <= 2^27`,
`|S_ji|, |T_i| <= 2^62`, and `1 <= L <= 1,000,000 Q`. The exact magnitude bound is

\[
|r_i|\le 2^{91}+1{,}000{,}000\,2^{76}+2^{86}
        =1{,}033{,}792\,2^{76}<2^{96}.
\]

Both signs of that bound are exercised by the integrated native tests. Partial
sums and intermediate products fit signed 128-bit arithmetic under these same
restrictions. The implementation stores the complete result as two `u64` limbs
and propagates carries, borrows and the 24-bit shift across their boundary.

`qr_mul_hi_b28` is a bounded helper. Its operands satisfy `|a| <= 2^62` and
`|b| <= 2^28` before use. Splitting `a` into 32-bit limbs gives two products that
fit `u64`, followed by one carry and a signed complement. The helper is not a
general unchecked multiplication interface. The supported entry is `f0`.

## QRR1 wire and publication

Every integer is little-endian; signed fields use two's complement.

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 4 | `QRR1` magic |
| 4 | 4 | Coordinate `i` |
| 8 | 16 | Four signed 32-bit candidate coefficients |
| 24 | 32 | Four signed 64-bit Gram-column entries |
| 56 | 8 | Unsigned ridge parameter `L` |
| 64 | 4 | Signed 32-bit prior coefficient |
| 68 | 4 | Zero reserved bytes |
| 72 | 8 | Signed 64-bit right-hand side |
| 80 | 16 | Claimed signed 128-bit residual |

The source requires exactly 96 input bytes. It validates the header and numeric
ranges, recomputes all signed residual bits, checks the claim, then checks the
output capacity. Only success writes the first 16 output bytes. The remaining
output, all input and all scratch bytes remain unchanged.

| Core status | Meaning and precedence |
|---:|---|
| 100 | Input framing, magic, coordinate or reserved bytes |
| 101 | Numeric bounds |
| 103 | Recomputed residual differs from the claim |
| 102 | Output capacity is below 16 bytes |
| 0 | Complete signed residual published |

The standalone replay retains the earlier direct borrowed-buffer ABI with a
96-byte maximum foreign extent and pointer-range/alias checks. The standard
component tests use `NativeModule`'s private spans, which admit larger output
and scratch buffers. Those are different caller profiles: the Core contract
permits a larger output/scratch span and preserves its tail. Selfhost execution
uses private disjoint allocations and does not claim the direct wrapper's
foreign-pointer validation. The integrated tests cover 97- and 4,096-byte private
output/scratch spans as well as exact, short and empty output spans.

## Independent comparison and retained observations

The [original arithmetic provenance](../../qualification/q24_residual_48de/RUST_ORACLE_SOURCE.json)
records the exact checked-arithmetic block from the published Hepta source.
The [Rust adapter](../../tests/q24_ridge_residual_reference.rs) keeps that block
unchanged. The new test verifies both its full source digest and extracted block
digest before compiling it with the repository's pinned Rust compiler. Python's
arbitrary-precision integer formula supplies the signed-byte comparison; the
original Rust block independently supplies the absolute residual. Comparing all
signed HIA bytes to Python keeps a sign error visible.

On the combined development source, the five integrated methods passed through
the direct and selfhost native backends, including 971 valid numeric vectors,
215 Core refusals, an overlong input, combined-error precedence, both exact
extremal residuals, large private spans and the actual Rust process. The
standalone direct replay separately passed its original 1,189 cases plus eight
pointer/alias controls. Its emitted ELF SHA-256 remained
`b016020195dd0d1f9279c1f7b32d8dd50e1790e3fb7ce49c669d5c4fe97e7205`.
These are local development observations. Commit-bound CI evaluates the
integrated source independently.

The earlier branch retains its original admission failures, build failures and
direct-only observations. They are not reclassified as selfhost passes. This
integration selects the active source and replay inputs; historical `.hepta`
snapshots remain in Git history and are not extra executable components.

## Reproduction

Set `HIA_TOOLCHAIN_ROOT`, `HIA_NATIVE_COMPILER` and
`HIA_NATIVE_COMPILER_SHA256` to the pinned checkout and freshly bootstrapped
native compiler. Put the pinned Rust toolchain on `PATH`, then run:

```bash
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_q24_ridge_residual -v
```

The standalone direct replay remains available:

```bash
python3 -B hia/tests/qualify_q24_ridge_residual.py \
  --compiler-root "$HIA_TOOLCHAIN_ROOT" --output-dir /tmp/qrr1-replay
rustc --edition=2024 -Dwarnings -C opt-level=0 \
  hia/tests/q24_ridge_residual_reference.rs -o /tmp/qrr1-original
/tmp/qrr1-original < /tmp/qrr1-replay/RUST_INPUT.bin > /tmp/qrr1-original-output.bin
python3 -B hia/tests/compare_q24_ridge_oracle.py \
  --native-dir /tmp/qrr1-replay --rust-output /tmp/qrr1-original-output.bin
```

The output directory must be new. The source computes one coordinate of a
four-coefficient numerical profile. Complete original Cell heads, authenticated
statistics, model training, candidate selection, durable owner custody and Node
integration remain separate implementation requirements.
