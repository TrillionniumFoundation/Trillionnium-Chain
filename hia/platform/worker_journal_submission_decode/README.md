# Genuine HIA complete SubmissionRecord decoder

The component replaces the complete derived SubmissionRecord parsing operation
used by commit_salt.rs::journal_automatic_submission. It accepts one JSON record
and publishes WJLOGR01 kind 3, the exact input wire of the genuine worker log
serializer. A successful output can therefore enter that serializer directly.

The original private function first checks journal bytes with std::str::from_utf8,
then calls serde_json::from_str(line) for an existing SubmissionRecord. It later
calls serde_json::to_vec(&record). Qualification binds the complete original
main.rs declaration, the complete commit_salt.rs file, and the complete active
function by immutable byte hashes. It compiles the unchanged declaration with
the exact locked original Serde graph, calls actual from_str and to_vec, and
compares their results with actual Direct and Selfhost native products.

## Build and verification

Run the repository preflight, configure the exact pinned HIA toolchain and
native compiler, then run:

    python3 -B -m unittest -v hia.tests.test_worker_journal_submission_decode

Set HIA_WORKER_JOURNAL_SUBMISSION_DECODE_EVIDENCE to an empty output directory
to retain the complete qualification. The class performs one fresh qualification
for its six assertions. It builds the original dependency graph with locked,
offline Cargo, builds both decoder backends, and freshly builds the genuine
worker log serializer for composition. No original result or native product
from a prior run is accepted as the fresh qualification.

The fixed source contract is:

| Input or artifact | SHA-256 |
| --- | --- |
| Original main.rs | 479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d |
| Exact SubmissionRecord declaration | 9172b80d63fe8edb9c2b0e856f31aa4f653138e843f736eabf501b34fc614f5a |
| Complete commit_salt.rs | 843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08 |
| Exact journal_automatic_submission function | 8b9bdcb4224c67035af45dea7e8473a18e42d4386515c779a1704b2d902871b0 |
| Genuine authored decoder | b1c64e7dd21eb16626680384843ee697d03d58c99e15d517c94a69f83fc97cad |
| Composed genuine HIA | e2b438ed86071a2e48e29bf0d4c51b8448f80279ebec944e743be647662460b1 |
| Core | 4e573f47e78bbed53d8921c18b1ad6deb6be9a93561b17d569a1e46dd878cc33 |
| Fixed native compiler wire | 40c0937825f460bb978b91c690879857fe4d38ea8a0b1ff0df7129337800f773 |
| Actual Selfhost object | d1c1a4366bc6dda0ea76c8832d11eca98c56854903af36453f5323a95e67b7ab |
| Fixed native compiler | 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54 |

The fixed Hepta revision remains f33d8da316de8fdf27b504371f1a5310997ff548.
No compiler limit or runtime compiler setting is changed.

## Complete ordinary domain

The corpus contains 24,377 distinct original/Selfhost inputs. Direct receives
24,369 inputs within its existing 1 MiB foreign-span limit. Cases cover all nine
derived fields, full-width u128/u64 values, Option missing/null/Some behavior,
maps and sequences, field permutations and escapes, duplicate and missing
fields, strict known strings, original unknown-value IgnoredAny behavior,
depth 127/128/129/3000/10000, repeated unknown fields, byte mutations,
truncations, exact line/column diagnostics and floating-point unexpected bits.

The Selfhost cases include a complete known-string record of exactly 64 MiB
and a valid record with leading whitespace of 64 MiB + 1. They exercise actual
caller buffers and demonstrate that the parser introduces no journal-sized
refusal. The private journal's independent size and I/O ordering remain outside
this one-record component.

The corpus also contains 137 varied valid records for actual native composition.
The observer retains each native decoder output allocation, passes that same
live pointer and its published length directly to the freshly built genuine
log serializer, and compares the produced bytes to actual original
from_str followed by to_vec. No host parser, DTO reconstruction or arena
repacking bridges these native calls.

Thirty additional calls use ordinary valid backing memory with deliberately
short declared output/scratch capacities or invalid UTF-8 str admissions.
They verify the declared preservation and admission order. Ten offline receipt
controls change only copied JSON evidence and must be refused; modified
executable code is never run. All observers run in isolated Python processes
without importing the HIA compiler at call time.

## Retained evidence and boundary

Qualification retains every source input, the exact corpus and observations,
original complete locked package archives and compiled dependencies, actual
compiler and linker bytes, raw commands and streams, both native objects and
shared libraries, the fresh serializer product, and complete hash manifests.
Readback reassembles the captured genuine source/Core relationship, verifies
the fixed compiler's actual stdout object, verifies original complete-package
source equality, checks actual observer stdin requests, and replays every
semantic comparison from retained data.

See abi.md and worker_journal_submission_decode.h for the exact private ABI.
Capacity status 100 and invalid-str status 101 preserve output and scratch.
All other parser results publish either a complete WJLOGR01 kind-3 record or
a WJSUBD01 diagnostic. Success word 5 is nonce presence, not a status.

The implemented scope is one complete original derived record and native
serialization composition. Line iteration, private locks and filesystem I/O,
journal integrity/replay/commitment checks, clock/template construction,
outer anyhow context, full-worker activation and Rust retirement remain
separate owners. Historical held-loader flags stay false and open.
