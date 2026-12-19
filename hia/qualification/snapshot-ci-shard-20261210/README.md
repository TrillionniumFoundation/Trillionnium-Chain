# Mandatory Snapshot component shard

This increment moves the complete Snapshot and checked-scan regression closure
from general-state-import to the new mandatory
general-state-import-snapshot group. Every job retains the original 20 minute
limit. The source-selected plan is split-state-import-snapshot-margin-v1;
the partition schema is v25 and the CI readback schema is v26.

## Actual reason and dependency boundary

The retained [original hosted log](old-hosted-state-import.log.xz) is job
147637568119 in run 48056821223 at 7f164fa54e46e382f321f8dacced8857af1bbbbe.
Its job occupied 1128 of 1200 seconds; 63 tests took 965.353 seconds and the
snapshot failed its stale checked-entry binding before semantic execution.
That observed margin cannot safely be assumed sufficient for the forthcoming
mandatory held-WAL and complete stream controls. Local timing is not a hosted
performance claim.

The moved modules are exactly test_state_import_snapshot_owner,
test_state_import_sqlite_checked_digest, and
test_state_import_sqlite_commit_ack. Snapshot Build requires its checked entry
to equal the current checked_digest_scan.hepta operation after the exact
f0 to sp_checked_scan declaration rename. Checked digest exercises that
same entry with original Rust SQLite export comparisons. Commit ACK exercises
its receipt-reconciliation branch, actual writes, and shortened real commit
acknowledgments. These are existing complete dependency regressions; no
unrelated or synthetic native build was added to satisfy readback.

On the current 1828-test discovery, the old donor has 65 tests and the new
donor has 60. The new group has five. Their union is exactly the prior union,
each test occurs once, every other group is unchanged, and future methods in
the three named modules follow their complete module. All 37 groups remain
required; no existing 36-group evidence can certify the new source plan.

## Executed evidence

The final 70 partition controls and 27 workflow bootstrap controls all passed
in 95.565106898 seconds. The exact execution step read from the new workflow
ran all five selected original/native tests, without skips, in
75.797670270 seconds including its local preflight. Both executions observed
4455 source inputs unchanged before and after. The original policy and
locked-fetch preparation had already actually succeeded in the first CLI
attempt; the retry reuses those unchanged outputs and records their byte
identities. It does not claim a new cold original preparation.

The actual shared report contains six native builds: two direct and four
selfhost, plus eight returned calls through the shared runner. Every build's
actual provenance was accepted by the production validator, selfhost builds
used the pinned cold-qualified compiler, all five original Rust executable
fences held, and the production raw-log reader accepted the actual output.
See [the actual build receipt](actual-build-validation.json) and
[the dependency closure](native-build-closure.json).

The 97 controls include genuine complete test discovery plus explicit reader
and workflow fixtures. Fixture successes are not presented as execution of
the other 36 native jobs. The source-selected reader continues to reject
missing groups, old schemas, failed/cancelled/skipped outcomes, wrong
head/run/attempt, incomplete or duplicated methods, changed/resealed source
receipts and empty native-build records. Original Rust oracle requirements,
the locked-fetch stage, the compiler identity, source-fence ordering, the
490000-byte workflow cap, and all other existing job bodies are unchanged.
Worker file evidence and Relay fetch evidence retain their original bytes.

## Preserved first observations

The first actual CLI attempt failed because this isolated sparse checkout
did not materialize the two retained compiler-cold inputs. The raw exception,
failed tests and complete original build/fetch logs remain in the archive.
Both files were restored from their exact HEAD Git blobs, with identities
recorded; no test guard changed. The initial sparse-add command rejected an
unsupported option before changing the worktree; that stderr is also retained.

The three-method Snapshot-only CLI then passed its real semantics but emitted
zero shared native build records because it uses a private PinnedBuild
recorder. The unchanged collector's native-build condition would reject that
record. That actual result and its source snapshot remain separate from the
final five-method run. Moving the two related complete checked-scan modules
now yields actual shared native build evidence. The collector was not weakened.

[The raw archive](raw-evidence.tar.xz) retains the initial and final 97-test
logs/source maps, all three actual CLI outcomes, Snapshot native and original
observations, provider/source snapshots, command producers, source versions and
environment-recovery observations. Cargo target intermediates and the
unchanged shared policy build cache/binaries are omitted; the latter's actual
identities and original compile/fetch logs remain. Snapshot original/native
executables and raw custody traces are retained. The archive manifest records
each retained regular file's bytes and SHA-256 and the explicit excluded
subtrees. Nothing omitted is described as newly passing.
Repeated byte-identical files use internal tar hardlinks; every logical member
was independently read back against its original byte count and SHA-256.

The sole-plan narrative and its single required PQ plan pin were added after
the frozen-code runs. [The source transition](source-set-transition.json)
records the one resulting observed source-map change, the PQ config; the
separate plan-pin receipt binds both changed policy files. Every other observed
source and all six tested code files remain exact. Hosted exact-commit source qualification
must still run on the new commit.

## Scope still open

This is a required CI partition and real local execution repair. Full hosted
37-group execution and timing remain NOT_EXECUTED. The Snapshot runner here
still provides scoped SEMANTIC_PASS and strict FAIL. Its seven missing controls
are held-wal-interleave, native-arena-relocation,
native-allocation-failure, late-sqlite-failure,
guarded-carrier-lifetimes, negative-source-integrity, and
existing-stream-full-gate.

No whole Snapshot physical qualification, persistent Node integration,
production activation, or Rust retirement is inferred. Inventory remains
537 kernels, 170 foundations, and 946 HIA files. The 26 original packages and
the original Rust tree/Cargo lock remain unchanged, zero packages are retired,
and all nine whole-project gates remain OPEN.
