# Native path admission for the SQLite delta writer

`checked_write.hepta` joins the existing path predicate and the existing delta
writer in one private HIA continuation. Its exported entry keeps the pinned
`f0(readbuf, mutbuf, mutbuf) -> u32` ABI. It accepts the writer's unchanged empty,
single DELETE/INSERT/UPDATE, fixed-three mixed and one-to-eight ordered-vector
fixture formats. Both private mutable spans remain exactly 1 MiB.

The existing writer's complete state machine is named `ew_write`; its original
`f0` is a one-call wrapper. Apart from the function declaration, the state-machine
body is unchanged. The new entry imports that implementation and its named
helpers, avoiding a separate copy of the SQL and transaction logic.

## Admission and retained bytes

On its first call, the new entry runs the original native proposal admission and
staging. When that operation requests its first SQLite OPEN, the checked entry
intercepts the request before the mechanical provider receives it. Failures in
the inherited pre-I/O admission checks still refuse without any filesystem or
SQLite operation. Later predecessor, typed-row and successor checks keep their
original transaction stages.

The native path predicate then retains the same trailing path bytes and checks
the final regular file, lexical ancestors from nearest parent to root, and
`-wal`, `-shm`, `-journal` in that order. Paths must be normalized, NUL-free,
absolute Linux paths of 2–512 bytes. As in the original predicate, a sidecar
observation rejects a successfully observed symlink; an ordinary file,
directory, or failed sidecar lookup does not itself fail this path check.
SQLite remains responsible for its own later use of those sidecars.

After the final path response succeeds, HIA builds READWRITE/NOFOLLOW OPEN from
the retained path bytes and resumes `ew_write`. The proposal, typed row records,
expected metadata and hash context staged by the writer remain private across
all path callbacks. The two temporary path-length slots are cleared before the
writer's metadata and row scan use them. A private stage slot at byte 224 routes
responses between the path check and the writer and latches terminal results.
This slot is internal state; it is not a caller-supplied admission capability.

Status 198 requests one actual mechanical operation; 100 refuses publication
before the COMMIT step is requested (or on terminal reuse). Status 106 marks
an unconfirmed outcome after issuance of the physical SQLite COMMIT step.
Status 0 publishes only the existing result after acknowledged COMMIT,
finalization and connection close. The provider host checks request scope and transports
actual operation results. It does not decide path types or grant admission.

## Transaction behavior

Every admitted write still executes the existing BEGIN IMMEDIATE, complete
predecessor and native row-commitment checks, exact typed row operations,
single metadata update, complete successor comparison, COMMIT and CLOSE.
Empty exact replay still performs no row or metadata mutation and preserves
the committed generation. A stale nonempty proposal still refuses. A wrong
physical successor rolls back even when its supplied canonical commitment is
self-consistent.

Post-OPEN refusals can retain a transaction or statement until the mechanical
provider owner resets. Qualification records the actual number reclaimed and
checks a second reset is empty. A successful close or pre-OPEN refusal has no
retained SQLite resource to reclaim. Actual process termination before commit
must leave the complete original predecessor on cold reopen.

The existing path predicate and later OPEN have the original pathname race
window. This composition does not establish a descriptor-relative hostile
directory boundary. It keeps the prior writer's bounded fixture sizes and
authority-free proposal boundary; finality, application-root recomputation,
full-size snapshot custody and production Node transaction integration remain
separate requirements.

The native wrapper latches dispatch when it emits the COMMIT STEP request
(phase 16, provider operation 7), not when it prepares COMMIT. From that point
a short, unsuccessful or absent continuation acknowledgement cannot safely
classify a write as rolled back. The 106 result contains no publication and
does not authorize retry. A caller that never receives a continuation result
must likewise not assume rollback. The original path or transaction semantics
and native write algorithm are not changed. No production caller is switched.

## Qualification

Run the complete original/native differential with the pinned toolchain and
locked offline Rust dependencies:

```sh
python3 -B -m unittest hia.tests.test_state_import_sqlite_checked_write -v
```

The test builds the unchanged original StateImport crate and the exact bundled
SQLite 3.54.1 native provider. It compares complete original cold exports for
all six write profiles, all vector lengths 1–8, empty replay, stale refusal,
and real early/late row and metadata process-termination cuts. It retains a
real SQLite reader across a native commit and separately checks the new cold
generation. Canonically framed but incorrect physical rows must roll back.

Actual path controls cover missing files, directories, FIFOs, final symlinks,
dangling symlinks, linked ancestors and each linked sidecar. Original Rust must
also reject these fixtures, and the native transcript must contain the exact
expected lstat prefix with no SQLite OPEN. An ordinary sidecar directory must
pass the pathname observation and fail at SQLite itself. Malformed path frames
and terminal continuation reuse are checked against the actual native image.
Actual 504-byte paths complete original and native writes. The pinned SQLite
VFS reserves eight bytes for its journal suffix, so 505- and 512-byte paths
pass pathname observation and refuse at the actual SQLite OPEN. The latter
case preserves the complete 520-byte journal-sidecar observation. Undersized
private mutable spans refuse without modifying any input or output byte.

Set `HIA_CHECKED_WRITE_EVIDENCE` to a new absolute directory to retain original
calls, complete native observations, artifact identities, provider provenance
and the final count/elapsed report. A failed test never writes a PASS report.
Retained development evidence does not substitute for the candidate's own CI.

The original cold-observer test additionally runs
`python3 -B -m unittest hia.tests.test_state_import_sqlite_commit_ack -v`.
Both native backends apply a real three-row mixed delta on separate disposable
journals. The host delivers a one-byte-short response after a real COMMIT
prepare, step, finalization or CLOSE. Only the prepare cut leaves the original
predecessor. The later cuts publish nothing while the independent original
Rust cold reopen observes the same complete successor as an ordinary success.
Each terminal continuation refuses reuse without publishing again.

### Independent current-point readback

A new invocation of the read-only checked digest image accepts
`expected_plan_schema[128] || "M13RCN01" || proposed_receipt[489] || absolute_path`.
The receipt is the exact uppercase canonical header line already expected from
the private write, with all six 32-byte claims, row count, generation, and last
delta digest. The image retains the proposed line before path callbacks, reads
the actual header and the entire typed ordered rowset on one SQLite snapshot,
and checks the row commitment. Only after acknowledged read COMMIT and CLOSE
does HIA compare all 489 bytes and publish a verified exact current match (0).
A verified but unequal current point is 105 with no result. An invalid journal,
path, provider response, or incomplete close is 100 with no result. Neither
refusal means an earlier commit rolled back; no result authorizes retry. In
particular, after a later update the current rowset cannot establish historical
inclusion. Application-root authentication and production integration remain
out of scope. The pre-existing digest-scan request profile remains unchanged.
