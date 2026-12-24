# Witness typed physical result V23

V23 supplies an independently executable HIA decision unit and a fresh physical
callback ABI declaration. It preserves a real transport failure's type, OS
error number, write/read progress and observed clock. The decision unit derives
the public error domain, the unavailable latch requirement and the ambiguous
CAS reconciliation requirement. It never returns authenticated request success.

This is an additive unit. The V17 owned constructor still uses its frozen
byte-count callback, and no V17/V16 source, signed domain, stored schema or
original Rust implementation is changed. A production owned adapter, the
actual syscall loop and complete owner integration remain open. Unit validation
does not retire an original Node component or qualify all custom transport
error domains.

## Concrete gap and original contract

The frozen V16 `wr16_transport` receives only a reply byte count. A zero-length
callback result maps to status114. A real Unix transport deadline consequently
loses its `PQ_WITNESS_DEADLINE` identity before reaching HIA. V23 gives a new
adapter a typed result instead of interpreting zero bytes as every error.

The independent frozen source inputs are listed in `source-inputs.json`:
`pq_rollback_witness.rs`, its `error.rs` conversion and the unchanged V16 unit.
They bind these concrete original connected Unix transport rules:

* An unavailable owner refuses before executing a new request effect. Local
  checkpoint validation and its precedence stay in the owner before V23.
* An expired deadline before transport returns the deadline error and does not
  poison availability. A transport error after entering `send_until` does.
* `write_until` reports zero-write and terminal OS errors immediately. It
  checks the deadline after every successful write, including the final write.
* `read_until` reports EOF and terminal OS errors immediately. A partial read
  is followed by the deadline check; a complete receipt bypasses that final
  check and proceeds to authentication.
* Linux EINTR and EAGAIN/EWOULDBLOCK retry or wait. They cannot be final
  `OS_ERROR` descriptors. OS ETIMEDOUT remains an OS error; its numeric value
  does not turn it into the Witness deadline domain.
* After authentication, the existing owner distinguishes an ordinary Current
  receipt from a matching late CAS receipt. V23 preserves the full late receipt
  for this later native decision, without treating it as already verified.

## Fresh physical callback ABI

`api.h` declares `trnm_witness_transport_v23`. A future owner passes a private
3554-byte signed request, the same immutable-epoch absolute deadline, a private
3481-byte reply capacity and a private descriptor initialized to NOT_CALLED.
The callback records physical facts only. It receives no authority to decide
availability, the CAS fence, receipt authentication or the Witness checkpoint.

The descriptor contains six u64 fields: `kind`, `phase`, `errno_value`,
`sent_bytes`, `received_bytes`, `observed_ns`. No pointer ownership is
transferred. Partial bytes remain private, and are never published as an
authenticated observation.

| Physical kind | Value | Required meaning |
| --- | ---: | --- |
| COMPLETE | 0 | All 3554 request bytes and all 3481 reply bytes transferred |
| DEADLINE | 1 | The actual clock reached the immutable deadline |
| EOF | 2 | An actual zero read before the reply buffer became complete |
| WRITE_ZERO | 3 | An actual zero write before the request became complete |
| OS_ERROR | 4 | A terminal positive Linux errno, retaining its exact value |
| NOT_CALLED | 255 | Canonical state before any transport call |

Phases are NONE=0, WRITE=1, READ=2 and FINISHED=3. Counts, phase, kind,
errno, payload extent and clock are checked together. An invalid descriptor
after transport cannot clear availability or ambiguous CAS risk.

## Native decision packet

The independently compiled HIA export is `f0(readbuf, mutbuf, mutbuf) -> u32`.
Its test ABI uses disjoint private spans; the third span is not modified.
The first span is the following header followed by at most 3481 reply bytes.
Every numeric field is little-endian u64.

| Offset | Field | Provenance |
| ---: | --- | --- |
| 0 | Eight bytes `WPR23V1\0` | V23 packet framing |
| 8 | operation: Current1, Advance2 | Native owner request |
| 16 | prior unavailable: 0/1 | Native owner state |
| 24 | actual transport entered: 0/1 | Native owner control flow |
| 32 | absolute deadline | Native owner immutable epoch |
| 40 | actual observed clock | Physical result / pretransport clock |
| 48 | physical result kind | Typed physical descriptor |
| 56 | phase | Typed physical descriptor |
| 64 | exact errno | Typed physical descriptor |
| 72 | sent bytes | Typed physical descriptor |
| 80 | received bytes | Typed physical descriptor |
| 88 | payload length | Private reply span extent |
| 96 | payload | Private received bytes |

The owning adapter must construct the owner fields itself. These fields are
not accepted as authentication from a remote party or from the transport
provider. A mechanically valid input is not a trusted receipt.

## HIA decisions and nonpublication

The second span receives ten little-endian u64 fields, followed only when
required by the complete untrusted reply. The fields are `code`,
`unavailable_after`, `requires_cas_reconciliation`, `next_native_action`,
`kind`, `errno_value`, `phase`, `sent_bytes`, `received_bytes` and
`complete_reply_bytes`. The native return value equals `code`.

| Decision | Code | Availability / next step |
| --- | ---: | --- |
| Bad packet framing | 100 | No output write |
| Insufficient output capacity | 102 | No output write |
| Inconsistent physical descriptor | 107 | Latch unavailable if transport entered |
| Owner already unavailable | 109 | Remains unavailable, no new effect |
| Witness deadline | 119 | Latch unavailable only after transport entered |
| Pending native action | 198 | Action4 means transport; action5 means authentication |
| Actual EOF | 2301 | Preserve type and partial progress, latch unavailable |
| Actual zero write | 2302 | Preserve type and partial progress, latch unavailable |
| Actual OS error | 2303 | Preserve exact errno and progress, latch unavailable |

An entered Advance error additionally requires CAS reconciliation. This is a
monotonic latch requirement, even when a provider reports zero sent bytes;
it never authorizes clearing a prior fence. An owner already unavailable
performs no new effect and exposes none of the supplied physical metadata.

Only a COMPLETE descriptor can publish the private 3481-byte reply for the
next native authentication action. It returns198 even after the deadline,
for both operations. Error outputs contain the 80-byte decision header only;
partial reply bytes and all trailing output canaries remain untouched. A
complete read combined with an error, inconsistent counts, impossible phase,
retry errno or a future-clock deadline assertion is refused as status107.

## Reproduction and scope

With the repository's pinned HIA compiler environment:

```sh
python3 -B hia/platform/generation_witness_physical_result_v23/authoring/generate.py --check
python3 -B -m unittest hia.tests.test_settlement_generation_witness_physical_result_v23 -v
python3 -B hia/platform/generation_witness_physical_result_v23/qualify.py --output /absolute/fresh/output
```

The test compiles actual selfhost and direct native images, executes each
inside the existing sealed-image isolated native runner, and inspects every
returned byte. Cases cover exact deadline boundaries, already-unavailable
precedence, complete late receipts, partial writes and reads, EOF, zero-write,
terminal errno identity, retry errno rejection, malformed descriptors,
overflow-sized counts, truncated frames and nonpublication on insufficient
capacity. Source hashes and exact authored HIA generation are checked too.

The qualification command runs the same real assertions and additionally
retains both actual images, build receipts, every input and returned byte, the
test log, frozen source copies and a checked before/after source interval. It
rejects missing, skipped, trapped, unequal-backend or changed-source execution.
Its success status is `TYPED_PHYSICAL_DECISION_UNIT_PASS`, with the remaining
integration and production flags explicitly false.

These tests validate this HIA unit. They do not execute an integrated V23
owned request, prove the original Rust differential corpus, change the 200 ms
inherited deadline / 250 ms cap, close the observed native timing failures,
or qualify a replacement transport. The next integration must retain the real
descriptor through the owner and demonstrate actual syscall outcomes and
owner latches against the unchanged original implementation.
