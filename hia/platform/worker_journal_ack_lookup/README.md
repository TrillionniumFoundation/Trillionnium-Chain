# Complete journal-to-accepted-task ownership

This Linux x86-64 owner implements the complete filesystem operations behind
the original `load_acked` and `is_task_acked`. It first calls the complete typed
Ack journal reader. Every record must finish typed decoding before the genuine
HIA accepted-set kernel performs filtering, unsigned sorting and deduplication.
Membership calls the genuine HIA membership kernel. No matching early record
can hide a malformed later record.

Any occurrence whose status is exactly `accepted` contributes its full unsigned
64-bit task ID. Later rejected occurrences do not remove an accepted task. The
sorted internal representation makes no claim about Rust HashSet iteration
order. Missing files yield an empty set using the original reader behavior.

## Native ownership

The public header declares `load`, `view`, `contains`, `is_task_acked` and
`release`. The set owner is an independent anonymous read-only mapping, with a
64-byte private header followed by the existing `WJACKS01` set wire. Its header
records its allocation length, set length, input record count, accepted occurrence
count, unique ID count and original raw length. The final word is reserved zero.

The typed owner stays alive until the set is complete. The temporary workspace
and typed owner are then released before the immutable set is published. A view
borrows the set until exclusive successful release. It remains valid after the
source file changes or disappears. A refused `munmap` leaves a public owner live
for retry. Unrecoverable private cleanup failures abort instead of reporting a
successful operation with unaccounted ownership.

Every ordinary reader and typed decode error is returned unchanged, including
the complete 320-byte typed diagnostic. Private resource failures use the
existing resource category and phase 3. Refused load leaves the output owner
unchanged. Direct `is_task_acked` writes its Boolean result only after successful
full loading, lookup and cleanup. Callers provide live, disjoint spans and only
pass an owner returned by this API; these APIs are not arbitrary-pointer loaders.

## Source boundary and validation

Journal framing, JSON decoding, accepted filtering, sorting, deduplication and
membership are actual compiled HIA. The assembly adapter supplies Linux
allocation, protection, ABI sequencing and lifetime glue. Its HIA object
constructor emits the exact independently assembled platform object. That
constructor does not turn the platform ISA into HIA business control flow or
prove the syscall instructions' semantics.

The builder freshly builds the typed owner and both set kernels. Scoped symbol
renames preserve all instruction, data and relocation bytes. The linked product
is checked against actual HIA object text and the complete reader image, with
five explicit exports, no writable executable segment and a non-executable
stack. Build success alone is not semantic qualification.

The dedicated test module compares actual file-to-set and file-to-membership
calls against freshly compiled unchanged `load_ack_records`, `load_acked`,
`is_task_acked`, complete journal read/decode bodies and the locked Rust/Serde
graph. Source identities, raw original/native observations, public C11/C++17
calls, boundary fixtures and failures remain in the selected evidence directory.

Run `python -m unittest hia.tests.test_worker_journal_ack_lookup -v` with the
repository's pinned HIA and Rust environments. `TRNM_JOURNAL_ACK_LOOKUP_EVIDENCE`
selects a fresh retained directory. `TRNM_JOURNAL_ACK_LOOKUP_TYPED_BUILD` can point
to an already built typed owner only when its source identities exactly match
the current source; no stale-source fallback is accepted.

This is a complete native component operation. Worker service wiring, allocator
panic/unwind equivalence, historical independent loader gates, package retirement
and whole-chain activation remain separate obligations.
