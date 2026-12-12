# Original SQLite fixture dependency closure

The history oracle now projects the authenticated original Cargo.lock. Fresh
offline resolution had selected 31 registry packages, of which 16 package
identities were outside the original workspace lock. The retained resolution
probe records that observation and the exact manifest, generated lock and logs.
The existing original-graph guard would reject those identities before compiling.

The repaired projection preserves all 32 original registry packages and adds
only the inert fixture root. It keeps both hashbrown 0.16.1 and 0.17.1, resolves
each edge in the full authenticated graph, and retains a version suffix whenever
the selected graph still contains multiple revisions of that name. All original
versions, registry identities and checksums remain unchanged. The projected
history lock SHA256 is
68d41feb993fd310ed491994acb032929adf4f4210876f30a79a8fe81b26b940.
Actual offline, locked Cargo builds preserve its exact bytes. Original Rust
bodies, bundled SQLite, feature selection, build deadlines and comparison checks
are unchanged. There are no remaining generate-lockfile calls in hia/tests.

The complete affected test families ran as three independent passing cohorts:
21 integer-training/Cell tests, 11 History tests and one full-original Node/model
forward test. This covers the three integer training modules, all eight actual
Cell callers and all eight History callers. Logs, output proofs and complete
compressed before/after source manifests are retained for every cohort.

| Cohort | Tests run | Result | Unittest / producer seconds | Watched source files |
| --- | ---: | --- | ---: | ---: |
| regression | 21 | PASS | 77.540 / 77.803 | 6618 |
| history-before-input-recovery | 11 | 8 PASS / 3 ERROR | 88.729 / 88.856 | 6618 |
| history | 11 | PASS | 119.523 / 119.657 | 6620 |
| forward | 1 | PASS | 84.485 / 84.595 | 6618 |

The first History run had eight passing tests and three errors. Each error was
a missing compiler-cold qualification input in the sparse checkout, after the
original locked SQLite projection had already compiled. Its complete failed
report and streams remain under history-before-input-recovery. The two missing
tracked compiler-cold files were restored from the exact HEAD Git blobs; all
provider source paths, including compiler-binding.json, were checked against
HEAD. The unchanged eleven-test History suite then passed completely. The extra
two watched source entries explain 6,620 versus 6,618 files; every individual
cohort's before/after manifests are byte-identical. No provider check was relaxed.

The separate projection experiment first passed actual Cargo metadata with
offline and locked flags. Its later unlocked diagnostic invocation changed only
formatting; no package or dependency edge changed. That diagnostic is retained
as an experiment, and is not the fixture build path or a waiver of locked mode.
The current fixture's final lock remains byte-identical after its actual build.

Original Rust tree 738781c06b435f19267409b39bbda6eefcc90ca3 and original Cargo.lock
SHA256 6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f
are unchanged. These runtime observations bind tested base
7ec76b45e214432e257071fdf86f6c3c1904b776 plus the seven exact candidate file hashes.
Publication adopts the already-published Cell parent
01b2c6d53153d930898109c69c3ef55a80b0edb3 while preserving those seven code files.
The [sole plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
and its single reviewed PQ Git-blob pin are publication metadata added after the
source-stable runs. The independent read-only helper review is retained separately.

All nine whole-project gates remain open, all 26 original packages remain, and
none is retired. This historical oracle repair does not approve its dependencies
for current production use, waive supply-chain failures, establish hosted CI
acceptance, activate a runtime or establish whole-chain native replacement.
