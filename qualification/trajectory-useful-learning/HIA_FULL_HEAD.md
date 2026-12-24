# HRV1: native HIA verification of a complete bounded head residual

This continuation removes the old QRR1 experiment's four-coordinate limit in a
separate research namespace. The new [HIA source](head_residual_q72_d65.hepta)
verifies complete, signed Q72 normal-residual vectors for **1 through 64 features
plus bias, and 1 through 16 actions**. It consumes every full-Gram entry, including
cross terms between different four-coordinate blocks. It is not installed as a
production or consensus verifier.

The [recorded native result](HIA_D65_RESULT.json) is `PASS`: 82 cases, comprising
68 accepted arithmetic records and 14 correctly refused controls. All **21,735
accepted signed-i128 coordinates** match an independent arbitrary-precision Python
oracle. This includes all 39 coordinates of the saved Rust seed-101 fit, with
12 features plus bias and three actions. That observation reuses the existing
20-seed experiment's actual input/output files; it does not rerun Rust training or
claim new HIA comparisons for the other 19 seeds.

## Scope of the statement

Status 0 establishes the bounded equation for the bytes supplied to this call.
The kernel does not establish that Gram/RHS came from authentic or authorized
observations, that their matrix is symmetric or positive semidefinite, that the
claimed residual is small, or that a model improves heldout tasks. No data owner,
publication owner, reward rule or work-weight rule is added here.

The residual-based objective-gap inequality still needs the separate assumption
`G = X^T X` for legitimate observations, or another established `G` PSD argument.
Symmetry alone does not suffice. Positive ridge and an arbitrary submitted matrix
do not establish the required spectral lower bound. The earlier
[four-coordinate bridge](HIA_BRIDGE.md) retains its original source and evidence.

## Exact source and compiler identities

| Item | Identity |
|---|---|
| New source namespace | `trnm_trajectory_head_residual_q72_d65_research_v1` |
| Wire namespace | `HRV1` |
| Source SHA256 | `396db997536ab629f1def8faa6f788df72bcf55c0146180f6bb28e0e6a4e28f1` |
| Harness SHA256 | `0fc2a4392dee254cc04303696f0c9ff34976a75884be677a89eb35e767351a12` |
| Hepta toolchain revision | `f33d8da316de8fdf27b504371f1a5310997ff548` |
| Native compiler SHA256 | `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54` |
| Executed shared-object SHA256 | `8e56334c91bfc7d5ae16d144c2186611d19cd841b11c9b3c93dea993a10d5763` |
| Shared-object bytes | 29,544 |

The existing compiler binding is read from candidate
`f11f84e83efb62e46dd8e1b23fc58fb041af00ec`; the new numerical source belongs to this
qualification directory. The toolchain was restored from the existing 2,245,220-byte
archive whose SHA256 is
`9e3f152c1b84af9cd0fd12ddd97d3ff7d792002581fdb84f726cc8d45d3c3918`.
Restoration copied 5,874,588 bytes and took approximately 0.42 seconds in this
invocation. Its exact detached revision and tracked-clean state were checked.
No download, Rust rebuild or compiler rebuild was required.

The build uses the pinned native compiler to emit the object and GNU ld to link
it. Python performs Core admission, canonical assembly rendering, orchestration
and the independent oracle. It does not emit the numerical machine code. The
native execution child has no loaded Hepta compiler/interpreter modules and loads
the exact sealed shared-object bytes. The record includes source, Core, compiler
wire, object, shared-object and linker hashes.

### Preserved native-profile refusal

The [build-attempt record](HIA_D65_BUILD_ATTEMPTS.json) retains the first refusal.
The initial source passed hosted Core admission, but the pinned native compiler
returned exit 2 without diagnostics. That version passed a `mutbuf` actual
argument to a `readbuf` formal when reading scratch. Replacing those two calls
with an explicit `mutbuf` reader, with an otherwise identical read algorithm,
made native compilation succeed. No compiler policy was loosened and no backend
fallback was introduced.

The initial source SHA256 was
`9f32e0c3594c8eec135c3f4575e802fa44f6042bb208548bb42e821be9171e2b`.
It can be reconstructed from the current source by removing the complete
`hr_read_mut` function and changing its two call targets back to `hr_read`; that
reconstruction was checked against the recorded hash. This observation identifies
a concrete representation difference between the hosted admission and selected
native profile. It is not a general compiler-correctness claim.

## HRV1 binary layout

All integers are little-endian; signed values use two's complement. Let `N` be the
augmented dimension, `A` the action count, and `C = N*A` the coordinate count.
Require `2 <= N <= 65` and `1 <= A <= 16`.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 4 | `HRV1` magic |
| 4 | 4 | Unsigned `N`, including bias |
| 8 | 4 | Unsigned `A` |
| 12 | 4 | Reserved zero |
| 16 | 8 | Unsigned `L_q24`, from 1 through `2^40` |
| 24 | 8 | Reserved zero |
| 32 | `16*N*N` | Signed i128 Q48 Gram, full row-major matrix |
| `32+16*N*N` | `16*C` | Signed i128 Q48 RHS, action-major |
| `32+16*N*N+16*C` | `4*C` | Signed i32 Q24 coefficients, action-major |
| `32+16*N*N+20*C` | `4*C` | Signed i32 Q24 prior coefficients, action-major |
| `32+16*N*N+24*C` | `16*C` | Claimed signed i128 Q72 residuals, action-major |

The exact input length is `32 + 16*N*N + 40*C`, at most **109,232 bytes**.
Output and scratch must each provide at least `16*C` bytes, at most **16,640
required bytes**. Every action row includes its final bias coordinate. Each
Gram/RHS entry must have absolute value at most `2^70`; each coefficient/prior
must have absolute value at most `2^27`.

Unlike QRR1, the new format carries the complete matrix and uses signed-i128
moments. Supplying an i64-only moment stream, omitting blocks, changing dimensions
without changing the complete byte layout or changing action order without
changing all corresponding arrays is not a valid HRV1 input.

## Borrowed-buffer ABI and output behavior

The entry remains `f0(readbuf, mutbuf, mutbuf) -> u32` under the pinned Linux x86-64
borrowed-buffer profile. The caller must supply **live, correctly sized,
pairwise nonoverlapping input, output and scratch spans**. The input may not be
modified concurrently. The caller retains their lifetimes for the whole call.
This is an explicit requirement for a host adapter, not an identity that can be
inferred merely from the names `input`, `output` and `scratch`.

The actual [probe](hia_full_residual_probe.py) gives each span a separate
`ctypes.create_string_buffer` allocation and keeps all three allocations alive
through the call. Guarded allocations are private to the child. The observed
output-preservation results apply under these separated-buffer conditions. No
arbitrary alias, pointer-validity or concurrent-memory guarantee is claimed.

The kernel validates the entire frame, all moment/parameter bounds, and both
mutable capacities before arithmetic. It computes complete coordinates into
scratch and compares each against its declaration. **Scratch may change on a
refusal.** Only after every coordinate matches does it copy the complete residual
vector to output. On ordinary returned refusal statuses, under the ABI conditions
above, output remains unchanged. Its suffix beyond `16*C` remains unchanged on
success. Scratch's suffix also remains unchanged.

A trap, process interruption or hardware failure is an incomplete execution,
not a successful receipt. The final memory copy is not a durable transaction;
this design makes no crash-atomic publication claim. A real owner must consume a
complete successful observation and retain its own publication/currentness rules.

| Status | Meaning |
|---:|---|
| 0 | Every declared residual equals the bounded full equation; vector copied |
| 100 | Header, shape, reserved fields or exact input length differs |
| 101 | Ridge, moment or coefficient/prior outside the numeric contract |
| 102 | Output or scratch capacity insufficient |
| 103 | A complete-coordinate residual declaration differs |
| 104 | Signed-add overflow or final magnitude check fails |

## Equation and arithmetic bound

For every action `a` and coordinate `i`, the kernel computes

\[
R_{a,i}^{72}=\sum_{j=0}^{N-1}G_{ij}^{48}w_{a,j}^{24}
+2^{24}\left[L^{24}(w_{a,i}^{24}-p_{a,i}^{24})-b_{a,i}^{48}\right].
\]

There is no four-coordinate reduction in this loop. Full Gram row traversal
includes every bias cross term and every term crossing a former four-coordinate
boundary. Every action and coordinate is traversed before publication.

Within the admitted domain:

\[
\sum_j|G_{ij}^{48}w_{a,j}^{24}|\le65\,2^{97},\qquad
2^{24}|L^{24}(w_{a,i}^{24}-p_{a,i}^{24})|\le2^{92},\qquad
2^{24}|b_{a,i}^{48}|\le2^{94}.
\]

Consequently

\[
|R_{a,i}^{72}|\le(65+1/32+1/8)2^{97}<2^{104}.
\]

The same absolute-sum bound applies to every accumulation prefix. Before the
24-bit shift, the offset obeys
`|L*(w-prior)-b| <= 2^68 + 2^70 < 2^71`; after the shift its magnitude is below
`2^95`. Thus the shift preserves the admitted signed-i128 value. The HIA shift
instruction's checked shift count is not itself a proof of this numerical bound.

The source represents signed i128 as two u64 limbs. `hr_mul_hi` handles a bounded
signed-i128 multiplicand and a signed multiplier of absolute value at most `2^28`
(the maximum prior difference). It splits the low limb into two 32-bit pieces;
each piece times the multiplier magnitude fits below `2^60`. It forms the exact
two-limb product and applies two's-complement sign correction. Limb wrap operations
are intentional. This is **not** a general overflow-safe arbitrary-i128 by
arbitrary-i64 multiplication routine; its correctness here relies on the validated
domain. `hr_add_ok` separately checks the signed signs after each full-width sum,
and the final magnitude check provides an additional bound guard.

These bounds establish arithmetic range, independently of whether `G` is PSD.
They do not establish optimization quality or the origin of the supplied numbers.

## Actual execution coverage

| Cases | Count | Evidence |
|---|---:|---|
| Dense bounded rows for each feature width 1 through 64 | 64 | Action counts cycle through 1 through 16; every coordinate and matrix cross term is used |
| Maximum 65-dimensional, 16-action shape with exact moment bounds | 1 | 5,120 entries attain an absolute moment bound; 1,040 signed residuals match |
| Near-bound signed high-limb/carry arithmetic | 1 | Moments near `2^70`, mixed signs and low-limb carries; 1,040 residuals match |
| Exact zero-residual solution across 16 actions | 1 | All 32 residuals are zero |
| Saved Rust seed 101 | 1 | 432 rows, 12 features plus bias, three actions; all 39 Rust/Python/HIA residues agree |
| Numeric, shape, capacity and claim refusals | 14 | All expected statuses occur; separated output remains wholly unchanged |

All 64 feature widths and all 16 action counts were executed, including their
joint maximum. This is a finite selection of shape combinations, not an exhaustive
Cartesian test of all 1,024 combinations or all possible numeric inputs.

The saved Rust case contains 120 nonzero entries crossing four-coordinate block
boundaries. The maximum-shape cases contain 3,968 such entries. A controlled change
to `G[0,64]` without changing the residual declaration is refused. Changing only
the final residual is also refused, with no partial output publication. These
controls directly exercise complete matrix/coordinate consumption.

The result preserves every observed accepted residual as an action-major decimal
string, including 104-bit-magnitude values in the range controls. It also pins
each input frame, saved Rust input/output, output vector and artifact. The complete
probe took approximately 2.81 seconds in this invocation, including orchestration
and compilation. This is a verification observation, not a training-time, hardware
speedup or network-scaling benchmark.

## Reproduction

From the Chain root, with the same compiler inputs used by the original bridge:

```sh
bash scripts/project-preflight.sh
PYTHONDONTWRITEBYTECODE=1 python3 qualification/trajectory-useful-learning/hia_full_residual_probe.py \
  --candidate-repository "$CANDIDATE_CHECKOUT" \
  --toolchain-root "$HIA_TOOLCHAIN_ROOT" \
  --compiler "$HIA_NATIVE_COMPILER" \
  --rust-pair 101 "$SAVED_RUST_INPUT" "$SAVED_RUST_OUTPUT" \
  --output /tmp/hrv1-new-observation.json
```

`SAVED_RUST_INPUT` and `SAVED_RUST_OUTPUT` in this invocation were the Hepta
experiment's `evidence/native_input.json` and `evidence/native_101.json`.
Additional authentic input/output pairs can be supplied with repeated `--rust-pair`.
Each must match every saved exact residual before it is sent to HIA. The script
refuses to overwrite an existing observation and retains a failed run as failure.
