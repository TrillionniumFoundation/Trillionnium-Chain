# Worker decisions and task-state composition

`qualify_composition.py` exercises the actual ordinary `trnm-worker-agent`
with both explicit candidate features and both Selfhost profiles. It is a
separate qualification driver; `qualify.py`, `static_build.py`, the Rust
consumers, native publications, existing tests, and Cargo lock remain unchanged.

## Selected owners

The build selects these two profiles together:

```text
TRNM_WORKER_DECISIONS_PROFILE=selfhost
TRNM_WORKER_TASK_STATE_PROFILE=selfhost
```

The exact Cargo feature list is
`worker-decisions-candidate,worker-task-state-candidate`. The driver removes
unrelated inherited profile selectors, records the actual build environment,
and verifies Cargo's emitted build-script events for both the ordinary Worker
and its boundary crate. Both native cfgs must be present in both packages.
The boundary must link exactly the decisions archive and the task-state
archive, and its actual `OUT_DIR` copies must match the frozen publication.

This verifies the existing explicit selection. It does not activate a default
profile or establish whole-Worker native ownership, performance parity, or
original-package retirement.

## Complete code and execution evidence

The driver extracts existing published archives without recompiling or
replacing their contents. The complete original five object records must equal
the manifest from published commit
`67345bda1c653d9d706f137b56837b9d2df19cca`, whose 8,688-byte manifest has SHA256
`e744f8dfe70da44bdcb605d985c355e63923e2b68cfea9bdd4c734daa5394791`.

Task state retains the previously published identities:

| Input | Bytes | SHA256 |
| --- | ---: | --- |
| `libtrnm_worker_task_state_hia.a` | 5,006 | `35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786` |
| `task_state.o` | 4,840 | `e9f711abf2585175039f4f90fed593e591adbb8ffcc4889e725899d3317211da` |
| Complete task-state `.text` | Recorded by the inspector | `a36a57ea6f09a9bcec4dd5e25d4e41045f3b5b9ab55e547d0fca6cf14ab38578` |

For the ordinary development executable, the ordinary executable built by
`cargo test`, and the complete Worker unit-test executable, the driver compares
every native object's complete text, including internal helpers. Each public
entry must be unique and absent from dynamic exports. The complete code must
occupy a read-only executable load segment. The segment's actual file mapping
must contain the same bytes verified through the ELF section table; a symbol
name or a section-only comparison is insufficient. Complete native code ranges
must not overlap.

In-memory negative controls alter a task-state helper byte, make its load
segment writable, change only its segment file offset, and remove the actual
Worker state cfg from recorded Cargo selection evidence. No altered executable
is run. A separate static control verifies that the real fifth Worker, which
contains only the five decisions entries, cannot pass the composed inspector.

## Full tests and actual CLI behavior

The default reference is the actual fifth qualification PASS report:
138,382 bytes, SHA256
`c136cd738a8e23460549c67d8335f9715b1385064c05ec64e6af8b114c150190`.
Its complete selected roster is retained in
`composition_five_entry_roster.json`. Composition must discover exactly the
same 402 Worker unit tests, five `flush_bounded_runtime` integration tests,
and five `private_submit_stdio` integration tests. Every discovered test must
execute; ignored, filtered, missing, or additional tests require a separately
qualified baseline.

The three ordinary test executables run with the established external
`--test-threads=1` setting. The original internal concurrency and journal
deadlines remain intact. The driver also calls the unchanged normal task-state
CLI scenarios against the actual combined executable: pull-task and run-once
output, eight concurrent processes, cold reopening, exact capacity and error
precedence, exhaustion, inode and permission behavior, and held-lock refusal.
The 25-process transcript must equal the established frozen Rust transcript
SHA256 `f2bb47b3c70ffdbe31a46f115d168f04aee0929ebbee631d732342e2a2429120`.
No Rust source splice or default fallback supplies these observations.

Strict Clippy covers all ordinary Worker targets with both features and
`-D warnings`. Workspace rustfmt runs with `--all -- --check`. Cargo operations
remain offline and locked. The driver initializes the pinned toolchain and all
original-source readers before taking its first complete source snapshot, and
compares source and native-artifact snapshots after execution.

## Running the fifth baseline

Use a private checkout at the exact published fifth commit. Configure the
existing pinned HIA environment and Rust 1.95.0 as required by the ordinary
qualification. The evidence directory and short temporary directory must be
new, canonical, external paths. A private Cargo target may be reused; its
preexisting state is recorded.

```sh
python3 -B -m hia.platform.worker_decisions.qualify_composition \
  --output /absolute/external/composition-evidence \
  --target-dir /absolute/external/composition-cargo-target \
  --temporary-dir /tmp/trnm-composition-unique
```

The process uses umask `0077` for its own test fixtures and records the
inherited mask. A short temporary path avoids changing Unix-domain-socket
behavior through an excessively long evidence-directory prefix. Run the full
suite in an uncontended Worker qualification window: the existing lock
deadline is 500 ms and is not extended to accommodate unrelated compilation.

`--build-only` records `BUILT_NOT_EXECUTED`; it cannot report a full
qualification PASS.

## Repeating against a sixth or seventh published baseline

A later run must supply that baseline's actual complete single-profile
qualification directory, independently reviewed report SHA256, and exact
published Git commit:

```sh
python3 -B -m hia.platform.worker_decisions.qualify_composition \
  --reference-qualification /absolute/later-baseline-qualification \
  --reference-report-sha256 REVIEWED_REPORT_SHA256 \
  --reference-commit PUBLISHED_COMMIT \
  --output /absolute/new/composition-evidence \
  --target-dir /absolute/private/composition-cargo-target \
  --temporary-dir /tmp/trnm-composition-new
```

The reference must have completed all six original default/selected suites,
contain no unsuccessful command, and have identical source and native
snapshots. Its captured native source closure and installed publications must
match the current checkout. The later selected roster must retain every fifth
test. Composition then requires exact equality to the complete later roster,
including every newly added test, and verifies every current native object
alongside task state. A hand-edited test count does not satisfy this contract.

This parameterized reference path has a positive control using the real fifth
report and a negative control that removes a fifth test from an otherwise
consistent copied report. Accepting a reference does not substitute for
executing the later composed build and all of its tests.

## Evidence preservation

Each run writes a new directory with complete command streams, executable
identities, Cargo artifact events, exact rosters, per-suite results, native
inspection results, CLI transcript, and before/after snapshots. Failed
intervals remain failed. The first static attempt failed because reference
source assembly preceded pinned-toolchain initialization; the corrected
attempt initializes Hepta before assembling the source closure. That failure
is retained separately from subsequent successful static checks.
