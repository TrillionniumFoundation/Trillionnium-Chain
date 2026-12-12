# Private automatic-submission admission and retained replay

`automatic_submission_replay.hepta` owns the value semantics of the argument
guards and complete retained-record loop in the active
`commit_salt.rs::journal_automatic_submission`. HIA machine code admits the
arguments, validates the whole held history, decodes every row, verifies each
matching record, checks duplicate consistency, and publishes a private replay
decision after the final row. It never returns on the first matching record.

This component does not open a file or acquire an owner lock. The filesystem
middle and named-inode, clock, serialization, append, sync and cleanup tail
remain separate. A future automatic entry must call it while holding the same
process-local context and retained inode flock as the private manual owner.
A retained decision still requires that owner's named dev/ino check before
use. A no-prior decision continues original new-record construction with the
proposed input salt. The decision grants no chain, task, model, journal-origin
or file authority.

## Complete domain and ordering

The original arguments are Rust `&str`. The private transport first proves
exact framing and UTF-8 for those three spans, then preserves this order:

1. Worker UTF-8 byte length is 1 through 4096 inclusive.
2. Result digest is exactly 64 ASCII hexadecimal bytes.
3. Proposed salt is exactly 64 ASCII hexadecimal bytes.
4. Actual held history is at most 64 MiB.
5. Nonempty history ends in LF.
6. The complete history is UTF-8, before any row-specific decision.
7. Rust `str::lines` semantics separate LF rows and remove one preceding CR.
   Terminal LF adds no extra row. Empty resulting rows refuse; whitespace-only
   rows reach the decoder and fail as JSON.
8. Every row is fully decoded as the exact `SubmissionRecord`, including rows
   whose task ID differs. There is no record-count limit.
9. A matching row has exactly the supplied worker and result string.
10. Its complete commit template and then reveal template match, followed by
    `nonce == Some(task_id)`, a 64-byte ASCII-hex retained salt, and the exact
    original commitment over that salt. Result and salt case is preserved;
    commitment text is the original lowercase digest.
11. Later matching records have the same salt and commitment as the first
    fully validated matching record. Their timestamps may differ.

Whole-history UTF-8 failure precedes an earlier identity or JSON failure. A
matching first row cannot hide a later malformed unrelated row, identity
conflict, tampered record, empty row or conflicting duplicate. Full u64 task
and nonce values and decoded u128 timestamps remain available. Unicode, NUL,
delimiters, quotes and controls in valid workers retain their byte semantics.
Display command strings are compared as values and are never executed.

## Private entry and byte frames

The native entry uses the existing six-scalar borrowed profile:
`f0(readbuf, mutbuf, mutbuf) -> u32`. All spans are valid, ordinary, caller-owned
and disjoint. The third span is unused and remains unchanged on success and
refusal; its extent may be zero. Successful output requires 80 bytes.

Input is a 48-byte header followed by four exact contiguous spans. Numeric
words are little-endian u64; no padding or trailing transport data is allowed.

| Offset | Meaning |
| --- | --- |
| 0 | Eight literal bytes `WARPQ001` |
| 8 | Full unsigned task ID |
| 16 | Worker byte length |
| 24 | Result digest byte length |
| 32 | Proposed salt byte length |
| 40 | Actual history byte length |
| 48 | Worker, result, proposed salt, complete history in that order |

Extent checks subtract proved spans from the physical remainder, so large
declared lengths refuse before wrapped arithmetic or writes. History uses the
original 64 MiB limit. No extra frame, row, string, nesting or count cap is
added. A successful call publishes exactly this 80-byte result:

| Offset | Meaning |
| --- | --- |
| 0 | Eight literal bytes `WARPD001` |
| 8 | u64 decision: 0 means no prior; 1 means retained salt |
| 16 | Exactly 64 retained salt bytes, or all zero for no prior |

The proposed salt is not reported as retained. Output suffix bytes remain
unchanged. Every normal refusal leaves the complete output and caller scratch
unchanged; input is never written. No partially validated decision is exposed.

| Status | Meaning |
| --- | --- |
| 0 | Complete success, with no-prior or retained decision |
| 1 | Invalid worker identity |
| 2 | Invalid result digest |
| 3 | Invalid proposed salt |
| 4 | History exceeds 64 MiB |
| 5 | Nonempty history lacks terminal LF |
| 6 | Complete history is not UTF-8 |
| 7 | Empty row under Rust lines semantics |
| 8 | Complete `SubmissionRecord` decode refused |
| 9 | Matching task has conflicting worker/result identity |
| 10 | Matching retained commitment is tampered |
| 11 | Conflicting duplicate matching records |
| 100 | Private frame or typed-argument UTF-8 precondition refused |
| 102 | Output extent is below 80 bytes |
| 104 | A private HIA `buffer.try_new` allocation returned false |
| 105 | A composed entry refused an already-proved private precondition |

Output capacity is checked after argument/history extent, LF and UTF-8
admission, before allocation or row decoding. A short output can precede a
row-specific error; it never replaces an earlier argument, history-capacity,
LF or whole-history UTF-8 failure. This is private output admission, not a
failure case in the original Rust signature, which returns an owned value.

## Genuine HIA composition and ownership

Pinned Core has no checked offset/length subview opcode, and the component
manifest does not rename imported functions. The generator copies three pinned
entry bodies with only `fn f0` renamed to `war_decode`, `war_template` and
`war_commitment`. Every instruction, value, block, effect and call in these
bodies stays byte-identical. Original source SHA-256 values are checked before
authoring; tests undo only the name change and compare complete bodies. Original
helpers are explicit component imports and independently admitted by Core.
This is HIA source composition, not a hosted parser or hash implementation.

HIA owns a zeroed 144-byte private decision state. Each row has an exact-sized
owned line copy, decoder output of `line_bytes + 1024`, and workspace of
`max(line_bytes, 1229)`. Unchanged template entries receive exact HIA-built
requests. Output room is the retained command's actual length plus eight bytes;
a longer expected command therefore fails equality without an artificial cap.
A shorter result is checked using its emitted length and all retained bytes.
Commitment input uses the full supplied worker and exact result/salt bytes.

All allocation sizes follow from admitted real extents. A row is smaller than
the 64 MiB history bound and its decoded arena is no larger than the row.
Template extents use those lengths plus fixed headers; a matching worker is
already at most 4096 bytes. Those sums cannot overflow u64. Peak private live
memory is linear in the largest row, not the record count. All normal paths
end child loans and drop private owners; only a complete successful scan
copies its result to the caller.

Allocation uses the pinned compiler's explicit `calloc`/`free` platform
boundary. This scope does not close allocator, unwind, independent loader,
cross-target or whole-Worker gates. Qualification includes no allocation-fault
injection, invalid pointer or loader probe.

## Exact original prefix qualification

`worker_automatic_submission_replay_original.py` authenticates full active
`commit_salt.rs`, `main.rs` and `workflow_ops.rs`. It retains the whole original
function and inserts two unchanged ranges into an observational wrapper:
the three argument guards, and the history byte-capacity check through the
end of the complete replay loop. The wrapper receives an owned `Vec<u8>` and
reports `prior.map(|record| record.salt_hex)`.

The original `SubmissionRecord` declaration and Serde derives, commitment,
shell-token formatter, both templates and `MAX_LOG_BYTES` are unchanged.
A fresh real Rust 1.95 GNU build uses the exact projected Cargo lock, original
Serde feature profile, SHA2 assembly feature and hex library. Cached dependency
files are compared against authenticated locked crate archives before and after
the build. Missing or changed tools, sources, archives or environment guards
fail; no substituted oracle or successful skip exists.

This is **exact original prefix qualification**, not qualification of the
complete `journal_automatic_submission` function. File metadata, lock, reopen,
clock, append, named-inode, sync and recovery histories remain outside it.

The seven-method default suite checks complete ordinary outputs on both native
backends, generator/source refusals, typed domains, guard ordering, actual
64 MiB and 64 MiB+1 histories, and 100001 valid records with a separately checked
later invalid unrelated row. Large calls use actual owned Selfhost spans;
the stock Direct foreign wrapper's 1 MiB cap and common fixture limits remain
unchanged. Each large native observation has a fixed 60-second CPU budget and
65-second external deadline; original calls have a 60-second deadline.
Build receipts, complete original inputs/outputs, native observations and
before/after source identities are retained, including failed preparations.

```sh
python3 -B -m hia.tools.generate_worker_automatic_submission_replay --check
python3 -B -m unittest -v hia.tests.test_worker_automatic_submission_replay
```

`HIA_WORKER_AUTOMATIC_REPLAY_EVIDENCE` selects a fresh evidence directory.
Default full runs require actual pinned Rust and native HIA tools. Production
dispatch, shared private-owner integration, package retirement and all nine
project-wide gates remain separate obligations.
