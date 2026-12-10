# Require actual late SQLite return and cleanup evidence

The canonical Snapshot qualifier now requires six actual SQLite cases after
its five established controls. Both the native owner and the unchanged
original Rust adapter must execute ordinary completion, progress interruption
of COMMIT, and authorizer denial of COMMIT. A missing, failed, timed out, or
source-drifted late case makes the overall qualification FAIL even when its
prerequisites passed.

This increment passes **SCOPED_RETURN_CHAINS_PASS** for those real cases.
Strict Snapshot qualification remains **FAIL**: late-sqlite-failure is
INCOMPLETE, while guarded-carrier-lifetimes and negative-source-integrity
remain open. Successful CLOSE returns are recorded as zero. No independent
CLOSE failure is claimed.

## Final source and actual execution

The required workflow's actual Snapshot command completed all eleven methods
without failures, errors, or skips. The same producer then passed all 28
project boundary tests. Total local elapsed time was 622.193206352 seconds;
the positive owner qualification took 179.029583709 seconds.
The original 20-minute overall budget and individual control limits were
unchanged. Original reference policy preparation and exact locked dependency
fetch were executed afresh. The existing exact pinned compiler was reused,
so this is not a cold compiler bootstrap or a hosted 37-job acceptance.

All 4470 global inputs and the final 18 files were fixed before this run and
remained identical afterward. The tested source already contained the seven
frozen parent CI files, followed by this increment's sole-plan entry and
exactly one reviewed plan pin. Git HEAD during execution was Bench
8bd9d146e536c571defbb7252f342af9ac5322fd; afterward the actual CI parent
09fa3c211873bc1601ee09924f82bdad7a25be43 was fast-forwarded without changing the tested final bytes.
[Parent adoption](ci-parent-adoption.json) proves those two distinct facts.
The qualification directory and sole-plan document are outside the global
collector, while the corpus containing the sole-plan pin is included.

The [final execution](final-execution.json), [actual controls](actual-controls.json)
and [build validation](actual-build-validation.json) retain ten real builds:
two direct and eight selfhost. Every recorded provenance check, all five
unchanged original Rust executable fences, and the production raw-log reader
pass. The collector's eight returned native calls are its own instrumentation
count, not a count of all internal Snapshot calls. The exact final source
roster is [retained separately](final-source-map.json.xz).

## Real SQLite calls and the hidden candidate

The test observer wraps the real open_v2, prepare_v2, prepare_v3, step,
finalize, close, and close_v2 calls. It forwards original arguments, captures
the actual return and errno immediately, then restores errno after recording
or removing its documented callback fixture. It does not substitute a
provider response, SQLite error, syscall result, or success receipt. Production
HIA, Snapshot driver, provider implementation, original Rust, and Cargo.lock
are unchanged.

The observed native image links the exact three production Snapshot objects
and the three actual provider objects. The observed Rust image derives from
the captured original rustc command with the same adapter, dependencies, and
toolchain; the added observer linkage is explicitly recorded. Both use the
actual fixed SQLite dependency. The C fixture and close-source contract are
inside the existing test source capture; the global collector was not relaxed.

Each lane consumes all six fixture rows including the complete 16 MiB value.
The native hidden seal/info, complete retained payloads, and checked heap
prefix are compared to the actual original result. Exact raw trace byte
offsets associate post-seal provider operations with the real SQLite entry
and return pairs.

| Actual mode | Native post-seal behavior | Original Rust behavior |
|---|---|---|
| Ordinary completion | Row FINALIZE=0, COMMIT prepare=0, step=DONE, COMMIT FINALIZE=0, CLOSE=0; checked candidate is returned | Complete rows and metadata match; COMMIT and ordinary cleanup succeed |
| COMMIT progress interruption | Real step=9; reset invokes the real COMMIT FINALIZE, also returning 9; CLOSE_V2=0; two actual resources reclaimed | The same real COMMIT error is observed; real ROLLBACK and ordinary CLOSE=0 follow |
| COMMIT authorizer denial | Real prepare=23; CLOSE_V2=0; one actual resource reclaimed | The same real prepare denial is observed; real ROLLBACK and ordinary CLOSE=0 follow |

On native error, the candidate is not published, the real row heap is cleared,
and later operations remain refused. Native reset counts are actual resource
counts. They are not SQLite return codes. Every observed CLOSE entry has zero
live SQLite statements and zero externally owned statements.

The reader retains full observed entry/return pairing, including nested
SQLite calls, but reconstructs ownership only for external calls. An internal
PRAGMA can temporarily have an internal cursor; that is not proof of a
complete internal SQLite call graph. After a successful close, the observer
does not inspect the released connection; after finalize it does not inspect
the destroyed statement. Its live-open ledger covers successful opens, not
every possible failed-open nonnull handle.

## What the return-path review proves

[The actual close source proof](actual-close-source-proof.json) binds SQLite
3.54.1, its complete source, actual compile options, provider objects, and
the original rusqlite 0.41.1 dependency. SQLite source SHA256 is
0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52.
The [complete read-only review](source-coverage-review.md) and
[structured coverage summary](source-coverage-summary.json) retain all selected
finalizer callees, the three VDBE DONE routes, reset/rewind behavior, and all
seven cleanup/destructor call sites in the actual HIA provider object.
[Final binding](coverage-review-binding.json) confirms that the reviewed
SQLite source and complete production provider objects equal the final run.

The unchanged requirement is:

> Actual permitted failure after hidden row seal, including FINALIZE/COMMIT/CLOSE boundaries, never publishes the candidate and preserves real cleanup evidence

It does not explicitly quantify an independent injected error at every named
boundary. It also does not establish that one COMMIT error exhausts every
reachable boundary or error family. This increment keeps the requirement and
full-pass rule unchanged and records its finite actual coverage.

For a modern prepared statement whose actual API step returned DONE, the
selected VM is halted with successful stored rc. The original Rows iterator
may reset it to READY before destruction. Under the stated exclusive-owner,
closed-schema, no-intervening-error-producing-work premises, finalization
returns success. The API's OOM mapping, unfinished RUN state, extension
behavior, and arbitrary intervening connection work remain explicit limits
of that reasoning. A progress callback that replaces a would-be DONE with
INTERRUPT does not satisfy the premise that the API actually returned DONE.

The observed COMMIT step=9 followed by finalizer=9 is a real retained error
propagation path. It is different from an independently failing row SELECT
finalizer after DONE. Likewise, under a valid exclusively owned connection
with all statements finalized and no backup or extension ownership,
close_v2 reaches OK; lower VFS close errors are not propagated through this
return channel. Original Rust Drop ignores the close Result. Those source
facts explain selected successful cleanup. They are not observations of an
independent CLOSE failure.

The additional row.rs hash and Rows reset route were examined after the first
complete run. sqlite3_reset is not wrapped, and row.rs was not added to the
producer's existing before/after close-source fence. The repeated final run
does not change that scope. The provider's open-retention and
prepare-retention allocation-refusal cleanup sites are inventoried from the
actual object but were not separately executed by these six cases.

## Mandatory propagation and preserved failures

Five denied-control tests first execute their real prerequisites, then refuse
the held-WAL, stream, arena, allocation, or late-SQLite entry respectively.
Every overall result is FAIL, prior actual successes remain accurately
recorded, and later controls are not claimed as executed. The new late-entry
test therefore cannot pass by retaining an earlier custody success. Three
negative copies of real trace evidence are also rejected: a missing finalizer,
an edited INTERRUPT result, and an invented CLOSE error. These are reader
regressions, not execution evidence or strict negative-source-integrity
qualification.

The archive retains the original implementation and qualification failures:

- The first C fixture location was rejected by the owner source inventory;
  the fixture was moved into the existing test capture.
- The actual protected C build exposed the missing __stack_chk_fail import;
  that exact import was declared and stack protection was retained.
- The initial heap-limit attempt did not cause the proposed COMMIT prepare
  failure and correctly failed. The retained successful cases use real
  documented progress and authorizer callbacks.
- A flat internal ownership assumption failed on actual nested PRAGMA calls.
  The corrected reader preserves pairing and the bounded external owner graph.
- A fresh six-case run passed its real calls but failed source capture because
  its JSON contract was outside the collector. Moving it into hia/tests
  closed that actual capture failure.
- The first complete eleven-method plus 28-boundary run passed in
  664.479423756 seconds, with the parent CI code but the earlier corpus.
  [That receipt](initial-eleven-execution.json) remains distinct from the final
  source-pinned execution above.
- A documentation request with unknown launch history was explicitly retired;
  the runtime's retirement receipt and its limitations remain intact.
  Read-only extractor errors and the rejected packaging syntax are retained
  as preparation failures, not rewritten as runtime failures or passes.

## Evidence and remaining obligations

The [raw evidence archive set](archive.json) contains the complete earlier and final executions,
original/native artifacts, raw SQLite and provider traces, build commands,
source proofs, negative controls, preserved failed attempts, parent adoption,
and exact operator scripts. Cargo target and Python cache subtrees are the
only excluded intermediate directories and are explicitly inventoried.
Every stored payload is decoded and hashed. Each internal deduplicating link
resolves to an earlier verified payload and matches the logical member's
independent original-file identity. Full xz integrity and complete forward
readback are required before the archive can be sealed.

The owner schema is trnm.snapshot-private-custody-qualification.v5.
Its five prior controls stay PASS and late SQLite is only
SCOPED_RETURN_CHAINS_PASS. Strict still has these three missing obligations:

| Strict control | Current status |
|---|---|
| late-sqlite-failure | INCOMPLETE |
| guarded-carrier-lifetimes | NOT_EXECUTED |
| negative-source-integrity | NOT_EXECUTED |

All full Snapshot, full physical, Node, activation, and Rust-retirement flags
remain false. Third-party SQLite C is not described as pure HIA. RowStream
physical evidence remains evidence for that owner. This run does not certify
hosted lineage, the other 36 mandatory groups, or cold runner timing.
The original Rust tree and Cargo.lock, all 37 groups, 537 kernels / 170
foundations / 946 HIA files, 26 retained original packages, zero retired
packages, and all nine OPEN whole-project gates are unchanged.

## Archive files

- execution: [execution-evidence.tar.xz.part-00](execution-evidence.tar.xz.part-00), [execution-evidence.tar.xz.part-01](execution-evidence.tar.xz.part-01), [execution-evidence.tar.xz.part-02](execution-evidence.tar.xz.part-02), [execution-evidence.tar.xz.part-03](execution-evidence.tar.xz.part-03). Ordered stream SHA256: 1ef4329dce3ff1a45e3cbb9384a490b17e58def67a73f53eed361ca17d706cf0.
- supplement: [supplementary-evidence.tar.xz](supplementary-evidence.tar.xz). Ordered stream SHA256: 0adf3fca66d6df93db20b4fea618df772bfa8974047b264597f409cd9620695c.

For a split archive, concatenate its numbered parts in the listed order before decoding the xz/tar stream. Each part is at most 64 MiB; all parts and each complete stream were independently reread. The [combined manifest](raw-evidence-manifest.json.xz) preserves every logical path and its original identity. Compression does not discard any retained runtime or review member.
