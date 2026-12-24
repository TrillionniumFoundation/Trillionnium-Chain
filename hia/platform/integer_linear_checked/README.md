# Private native integer-linear comparison

This local Linux x86-64 consumer closes the original
`CheckedIntegerLinearUpdateV1::same_declared_update` relation over two newly
verified raw adapters. It constructs both checked values in anonymous private
process memory using the actual [native verifier](../../src/verification/INTEGER_LINEAR_VERIFY.md).
Only two successful native verifier calls can reach the comparison kernel.

The executable accepts two raw requests. It has no input field for a claimed
delta, checked-result buffer, fingerprint, validity flag or expected equality.
A failed left verification leaves the right verification unexecuted. A failed
right verification leaves equality unavailable. Complete context and all 771
coordinates determine equality; rank, factorization, artifact identity and
fingerprint are deliberately excluded, matching the original public method.

The final executable has no Python, Rust, C library, interpreter, dynamic
loader or runtime compiler dependency. Both verification and comparison are
compiled by the pinned HIA self-hosted compiler. A separately compiled HIA
emitter constructs the static executable around those exact code images.
Python and binutils are build/test tools only.

This is a finite local native consumer. It does not modify the ordinary Node
or `trnm-mvcc-fee` consumer, authenticate the independently supplied parent
identity, confer model equivalence beyond exact declared coordinates, grant
reward/adoption authority, or retire the original Rust package.

## Raw request and result

Standard input contains exactly one request, followed by EOF. All local
integers are little-endian. Command-line arguments other than the executable
name are refused.

| Offset | Length | Request |
| ---: | ---: | --- |
| 0 | 8 | `ILPAIR1\0` |
| 8 | 4 | Left raw ILV1 request length |
| 12 | 4 | Right raw ILV1 request length |
| 16 | Left length | Complete independently framed ILV1 request |
| 16 + left length | Right length | Complete independently framed ILV1 request |

Each raw request is at most 32,856 bytes; the complete transport is at most
65,728 bytes. Empty or malformed inner requests reach the real verifier and
produce its framing refusal. Invalid outer framing, inconsistent lengths,
truncated transport, excess bytes and extra arguments exit 64 without a result.
The reader handles fragmented input and retries interrupted reads; it consumes
the complete stream before any verification.

For admitted transport, stdout contains exactly 32 bytes and process exit is
zero. This means the observation was delivered, not that verification succeeded.

| Offset | Length | Observation |
| ---: | ---: | --- |
| 0 | 8 | `ILPC1\0\0\0` |
| 8 | 4 | Left native verifier status |
| 12 | 4 | Right status, or `0xffffffff` when unexecuted |
| 16 | 8 | Equality: `0` unequal, `1` equal, `2` unavailable |
| 24 | 8 | Number of complete successful native verifications: 0, 1 or 2 |

Only `(left=0,right=0,completed=2)` permits equality 0 or 1. Inner verifier
statuses retain the documented original error mapping. Unexpected internal
comparison refusal exits 70 without publishing an observation; operating-system
failure exits 71. Signals, timeout and incomplete output remain execution failures.

## Private memory and source boundary

The process creates one 131,072-byte anonymous `MAP_PRIVATE` read/write mapping.
It holds the complete raw input, two separate 9,000-byte verification outputs,
30,200 bytes of reused verifier scratch and the separate result record. The
mapping is not executable. A static read/execute ELF segment holds all code and
the ELF declares a non-executable stack. The process disables dumpability before
reading inputs. Completion or failure destroys this process-local state; no
checked handle, replay cache or externally supplied snapshot survives restart.

The private comparison kernel receives only the two outputs that the adapter
has just obtained through its two gated verifier calls. It compares bytes
32–103 of both outputs (family, parent and slot) and bytes 200–3283 (all signed
coordinates). Its standalone byte entry is an internal implementation boundary,
not an API for promoting caller-provided result bytes into checked authority.

The builder requires the fixed compiler qualification, verifies that each
compiled object exports only its zero-offset `f0`, has no undefined imports and
no relocations, and extracts the exact generated machine text. The HIA emitter
preserves both code images. The builder verifies the static ELF profile, all
three call targets, the reviewed adapter prefix and the complete composed HIA
source closure after construction. It also captures and rechecks the local
Python builder, native test worker, shared build helpers, toolchain lock and
compiler binding. Its receipt retains all compiler/source identities,
machine-code hashes, emitter refusals and an adapter disassembly.

The syscall adapter is a finite trusted Linux boundary encoded by
`emitter.hepta`; it does not add a general HIA syscall instruction or portable
filesystem/process capability API. Its syscalls are `prctl`, `mmap`, `read`,
`write` and `exit`. Native source validation and this finite owner do not prove
general operating-system isolation against a privileged process owner.

## Verification-profile API audit

The audit of the complete original package found three source modules:
`lib.rs`, `closed_round.rs` and `exact_integer_linear_v1.rs`. Its named algorithm
surfaces currently map as follows. These rows describe implemented scopes,
not whole-package retirement evidence.

| Original public surface | HIA implementation | Remaining boundary |
| --- | --- | --- |
| Profile validation and closed registry construction, exact resolution, length and emptiness | `profile_registry.hepta` | Bounded local value representation and live owner integration |
| Statement construction and `verify_statement_v1` validation before backend invocation | `statement_preflight.hepta` | Real backend execution/ownership and callback dispatch |
| Decision bytes for a typed backend observation | `statement_preflight.hepta` operation 2 | A caller label is only an observation; it is not verified evidence |
| Challenge-record transitions and digest | `challenge_record.hepta` | Durable owner, authenticated caller and live mutation ownership |
| Challenge-book opening and selected lookup/transition | `challenge_book.hepta` | Bounded immutable representation and original mutable owner integration |
| `closed_round::complete_score` | `closed_round.hepta` | Bounded container representation and authentic eligible roster/votes |
| Integer-linear context construction, canonical decode/encode, identity and field getters | `integer_linear_context.hepta` | Independent parent provenance |
| Complete raw adapter verification, coordinates, rank/work counts, artifact, fingerprint and normal bytes | `integer_linear_verify.hepta` | Original consumer integration and trusted type ownership |
| `CheckedIntegerLinearUpdateV1::same_declared_update` | This private native consumer | No live Node or model-adoption authority |
| Language-level `Display`, `Debug`, `Clone`, equality and borrowed-reference APIs | Codes/value outputs cover selected uses | Full Rust-compatible presentation, ownership/consumer ABI and original test disposition remain separate |

`VerificationBackendV1` is an abstract original trait. This package does not
contain six concrete verification engines that can simply be renamed as native
implementations. The existing operation-2 observation codec must not be treated
as completion of `verify_statement_v1`'s real backend call.

The actual arithmetic consumers are the original
[`integer_linear_normal_form` example](../../../trillionnium/crates/trnm-verification-profiles/examples/integer_linear_normal_form.rs)
and `trnm-mvcc-fee/src/integer_factor_candidate_v2.rs::derive`. The latter also
loads/authenticates its parent, enforces the outer family, rejects no-op changes,
checks final model coefficient bounds and derives its update identity. This
local comparison consumer does not silently replace those obligations or that
unchanged caller.

## Reproduction

With the repository's exact HIA compiler environment and pinned Rust toolchain:

```bash
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_integer_linear_checked -v
python3 -B -m hia.platform.integer_linear_checked.build --output /tmp/new-integer-linear-checked
```

The tests execute the sealed static ELF with an empty `PATH`. The independent
Rust adapter builds the complete unchanged original Cargo library, creates both
private checked objects through the original verifier, and calls the original
`same_declared_update` method. Tests cover all ranks and slots, equal coordinates
from different factorizations, distinct contexts, final-coordinate differences,
failed left/right verification, forged result bytes, restarts, maximum transport,
fragmentation and refused extra arguments. Exact committed-source observations
and broader project acceptance remain separate qualification steps.
