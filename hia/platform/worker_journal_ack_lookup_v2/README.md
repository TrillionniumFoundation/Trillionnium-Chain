# Complete Ack lookup with same-read failure ownership

This additive Linux x86-64 owner preserves the complete original filesystem
reader, all-record typed decoding, genuine HIA accepted projection and genuine
HIA membership. An early accepted record never hides a malformed later row.
The direct is_task_acked entry always performs a new complete read.

The five successful operations retain their original signatures apart from
the explicit failure-owner output on load and direct lookup. The successful
WJTRD01, WJACKR01 and WJACKS01 wires stay unchanged. Status is exactly accepted,
not a normalized spelling. Sorting is unsigned; repeated accepted task IDs are
deduplicated; later rejected records do not revoke an accepted occurrence.

## Authentic failure ownership

The unchanged ingress-snapshot-v3 raw reader is freshly constructed and checked
byte for byte. It has already closed the actual source File when it returns.
UTF-8 and typed Ack JSON failures transfer that same independent raw mapping
after the old planner, scratch, typed-output and unpublished-result cleanup.
No failure path is reopened, and no example witness replaces the failed input.

The original raw header[0..128) and raw bytes at +4096 stay unchanged.
Only previously unused header[128..256) receives the exact 16-word context
declared in worker_journal_ack_lookup_v2.h. UTF-8 views cover the full raw input;
JSON views cover the original untrimmed str::lines row, with CR removed only as
in the original Rust line iterator. A view remains borrowed until exclusive
successful release. Context/header resealing failure is phase 3, never an
original typed/UTF-8 error without a real loan. Checked diagnostic release is
the unchanged one-munmap reader release: its errno category is 1, and a failed
release preserves the live token. Successful set release retains category 5
for its munmap errno and also preserves its token on refusal.

The successful set's private 64-byte header remains eight u64 words:
TWJALK2-NUL, allocation bytes, wire bytes, input record count, accepted
occurrences, unique IDs, original raw bytes, reserved zero. The wire begins at
owner+64. Allocation is align4096(80+8*input_records), wire is
16+8*unique_ids, and unique<=accepted<=input<=100000. This layout permits the
trusted Rust boundary to check a newly returned live owner and view extent.
It does not authenticate arbitrary pointers or prove OS permissions by reading
a header. The native successful mprotect supplies the immutable mapping.

## Construction and scope

The new ownership assembly is a checked splice from the exact frozen complete
lookup and typed-reader sources. Both genuine HIA object constructors execute;
their emitted objects must equal independently assembled reviewed objects.
The fresh original builder supplies the unchanged planner, Ack decoder,
Ingress decoder, accepted-set and membership kernels. Scoped private renames
compare all other instructions, data and relocations.

A fresh reader/File namespace and explicit 49152-byte RX / 4096-byte RW span
allow coexistence with the selected Worker owners. A single matching Rust
call gate protects this image; it is not the Ack/Log append image or gate.
Returned immutable set/error owners retain no File lock. No process mutex
belongs over an entire TaskExecutionLock lifetime.

Native construction alone does not qualify ordinary Worker selection, concrete
Rust error reconstruction, allocator/panic/unwind behavior, arbitrary protection
or release failures, service budgets, cross-target behavior, node integration,
production activation or retirement. The static capsule and actual ordinary
Worker source pair have separate gates. Object-emitter literals remain an
explicit platform ISA construction boundary; all existing set/typed business
kernels remain genuine unchanged HIA.
