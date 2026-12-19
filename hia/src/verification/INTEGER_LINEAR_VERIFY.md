# Complete bounded integer-linear verifier

`integer_linear_verify.hepta` executes the original
[`verify_integer_linear_v1`](../../../trillionnium/crates/trnm-verification-profiles/src/exact_integer_linear_v1.rs)
over the complete original canonical adapter JSON. It decodes every factor,
checks the independently supplied context, recomputes all 771 coordinates of
`B × A`, and constructs the original artifact hash, normalized report and
function fingerprint. The native entry receives raw factors; a caller cannot
substitute a claimed delta, hash, validity flag or operation count.

The existing [context implementation](INTEGER_LINEAR_CONTEXT.md) supplies the
unchanged context serialization and contract identifier. SHA-256 uses the shared
streaming implementation. Decimal presentation reuses the existing normal
report's divisor helper; the verifier emits its report from its own newly
computed coordinates. All dependencies are explicit in `hia/components.json`.
No Python or Rust implementation executes inside the emitted native artifact.

This is the complete bounded verification relation from that original function,
with a value result. It is not a live Node owner, an authenticated parent-model
loader, a general model-equivalence proof or a replacement for the original
private Rust capability in existing consumers. The original package, its tests
and the open migration gates remain.

## Original behavior retained

The adapter is the original ordered JSON document with `A`, `B`, `contract` and
`schema` fields. It has the original 660–32,768-byte admission interval. `A`
contains 1–8 rows of 257 signed integers. `B` contains exactly three rows with
one coefficient per declared rank. Every coefficient lies in `[-32767,32767]`.
Whitespace, leading zeros, negative zero, uppercase digest digits, reordered
fields, trailing bytes and noncanonical integer spelling are refused.

The original work budget lies in `771..6168`. The declared rank requires exactly
`771 × rank` multiplications, including products with zero coefficients. This
count is an arithmetic work bound; it does not measure execution time, energy,
paid work or model usefulness.

The native parser preserves the original rejection order: adapter length,
budget interval, complete `A` parsing, empty rank, rank-specific budget, complete
`B` parsing and shape, exact contract digest, schema and complete input
consumption. Only then does it calculate `B × A` and check each resulting
coordinate against `[-32767,32767]` in row-major order. Integer magnitude
overflow is checked while parsing, before the leading-zero check, as in the
original code.

Every partial sum has absolute value at most
`8 × 32767² = 8,589,410,312`, which is below the signed 64-bit bound and may
exceed the signed 32-bit bound. The native implementation uses two's-complement
64-bit products and sums and checks the final coordinate before narrowing.
This preserves cancellation across large intermediate values. The original
defensive `ArithmeticOverflow` result is unreachable after the same factor
and rank bounds; no additional input restriction is introduced to remove it.

Hashes retain the exact original framing:

```text
"TRNM-PON1\0" || u16le(domain length) || domain || u32le(part length) || part
```

The domains are `integer-linear-insertion-contract-v1`,
`integer-linear-adapter-v1` and `normalized-linear-update-v1`. The artifact hash
uses the complete original adapter bytes. The fingerprint uses the complete
newly computed canonical normal report. Different factorizations of identical
coordinates therefore keep their separate artifact identities while agreeing
on the normal report and fingerprint under the same context.

## Local entry and input

The entry is `f0(readbuf input, mutbuf output, mutbuf scratch) -> u32`. All local
integers are little-endian. This wrapper is a migration ABI, not a new blockchain
wire grammar or signed domain.

| Offset | Length | Input |
| ---: | ---: | --- |
| 0 | 4 | `ILV1` |
| 4 | 4 | Zero reserved bytes |
| 8 | 32 | Independently supplied original family |
| 40 | 32 | Independently supplied parent artifact identity |
| 72 | 1 | Original slot, 0–2 |
| 73 | 7 | Zero reserved bytes |
| 80 | 8 | Maximum multiplication count |
| 88 | Remainder | Complete original adapter JSON |

The family and slot constructor retains its original family-before-slot order.
An arbitrary parent digest remains an opaque caller pin; the native entry does
not establish its provenance. Constructor admission occurs before adapter
verification, matching the independently constructed original Rust context.

Scratch requires 30,200 bytes. Its first 1,208 bytes belong to the shared SHA
engine; the remaining working ranges hold the canonical context, private parser
state, full factors, computed coordinates, digests and normalized report.
Scratch may change during semantic refusal. Its suffix beyond 30,200 bytes and
all input bytes remain unchanged. Structural wrapper and insufficient-scratch
refusals occur before scratch mutation.

## Publication and error results

Only full success writes output. Every refusal preserves every output byte.
Output capacity is checked after semantic verification and report construction,
so an invalid adapter cannot become a mere output-capacity error. At least
`3288 + normal_length` output bytes are required; the maximum is 8,823 bytes.
Every output byte beyond the published result remains unchanged.

| Offset | Length | Successful output |
| ---: | ---: | --- |
| 0 | 8 | `ILV1OUT\0` |
| 8 | 8 | Rank |
| 16 | 8 | Factor coefficient count, `260 × rank` |
| 24 | 8 | Multiplication count, `771 × rank` |
| 32 | 32 | Family |
| 64 | 32 | Parent artifact identity |
| 96 | 8 | Slot |
| 104 | 32 | Contract identifier |
| 136 | 32 | Original raw adapter artifact hash |
| 168 | 32 | Complete normalized update fingerprint |
| 200 | 3,084 | All 771 row-major signed `i32` coordinates |
| 3284 | 4 | Normal report length |
| 3288 | Normal report length | Exact original canonical report |

| Status | Original or local meaning |
| ---: | --- |
| 0 | Complete successful verification and publication |
| 1 | `Length` |
| 2 | `CanonicalEncoding` |
| 3 | `Context` |
| 4 | `Family` |
| 5 | `Slot` |
| 6 | `Rank` |
| 7 | `Shape` |
| 8 | `FactorBound` |
| 9 | `DeltaBound` |
| 10 | `IntegerRange` |
| 11 | Original defensive `ArithmeticOverflow`, unreachable under admitted bounds |
| 12 | `WorkBudget` |
| 100 | Local wrapper framing or reserved-byte refusal |
| 102 | Local scratch/output capacity refusal |
| 103 | Shared SHA contract refusal |

The returned bytes are observations. Copying them into an untrusted caller does
not recreate the original private checked-update capability, authorize model
adoption or grant payment authority.

## Native and original comparison

[`test_integer_linear_verify.py`](../../tests/test_integer_linear_verify.py)
builds the complete unchanged `trnm-verification-profiles` Cargo package with
the repository's locked graph and pinned Rust compiler. Its
[Rust adapter](../../tests/rust_integer_linear_verify_reference.rs) calls the
real original public API and original `sha2` dependency. It does not replace
the original parser, arithmetic, hash function or report implementation.

All six local methods passed through both the direct machine emitter and the
pinned self-hosted native compiler. They cover every rank and slot, independent
Python integer/hash comparisons, the full original error order, malformed and
truncated JSON, integer overflow, positive and negative numeric limits, the
last coordinate, large intermediate cancellation, factorization identity,
exact and short output, unchanged input and scratch/output suffixes. Native
failure does not select a host-language fallback. These local development
observations do not substitute for committed-source CI or whole-project gates.

With the exact compiler environment from `hia/toolchain.lock.json` and
`hia/qualification/compiler-binding.json`, run:

```bash
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_integer_linear_verify -v
```

The complete original package remains subject to its retained Cargo tests,
Clippy and formatting gates. Live parent authentication, consumer ownership,
Node integration and package retirement are separate obligations.
