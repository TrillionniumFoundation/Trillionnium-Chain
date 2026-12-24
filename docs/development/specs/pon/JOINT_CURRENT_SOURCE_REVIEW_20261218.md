# Joint consensus current-source V2 review — 2026-12-18

## Result and scope

The explicit V2 selector repairs one reproducible **source-binding maintenance
blocker**. Joint-consensus qualification remains `HOLD_NO_GO`: 13 open
obligations, 18 unknown environment parameters, 16 unknown cost points, and no
production activation, finality, execution authority, or calibrated failure
probability.

The review context is development commit
`523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b`. The previous current-source review
context was `38d70ae2c253fcc42db52f05d316fb16ab99b3b6`. These identifiers record
review context; the reader does not establish repository ancestry, complete
build identity, or native execution. The historical native review anchor
`2d9baf313e54e49a4507c5057578e89ddbe7a1b6` remains unchanged.

Relevant files:

- [V2 manifest](../../../../config/pon/joint-consensus-current-source-v2.json)
- [Preserved V1 manifest](../../../../config/pon/joint-consensus-current-source-v1.json)
- [Preserved original manifest](../../../../config/pon/joint-consensus-qualification-v1.json)
- [Reader](../../../../formal/pon-nakamoto-v1/joint_consensus_qualification.py)
- [Defensive controls](../../../../formal/pon-nakamoto-v1/test_joint_consensus_qualification.py)
- [Historical two-file test fixture](../../../../formal/pon-nakamoto-v1/vectors/joint-current-source-v1-inputs.json)

## Retained failure and exact source change

Before this patch, the configured current-source command failed on the inspected
development tree:

```text
python3 -B formal/pon-nakamoto-v1/joint_consensus_qualification.py --current-source --check
exit 2
contract_validation = FAIL
error = SOURCE_DIGEST_MISMATCH:trillionnium/Cargo.lock
qualification = HOLD_NO_GO
production_activation = false
```

This source-consistency refusal remains valid. The old selector must continue
to refuse the current bytes after V2 is added. It does not establish whether
joint-consensus security is mathematically sound.

All 23 listed source files were compared with the V1 map. Exactly two pins
differ:

| Source file | Prior SHA-256 | Reviewed current SHA-256 |
| --- | --- | --- |
| `trillionnium/Cargo.lock` | `6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f` | `994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87` |
| `trillionnium/crates/trnm-pon-node/Cargo.toml` | `784fc652e4cd1de047e0838872f5af55ade8e2f8feaeab7e27251dabd783d2be` | `21f31a2cfa5c2f4a3a17e1eb0a28818d4e834521096aaed9207abebf59c1a9b0` |

The other 21 listed files are byte-identical to their V1 pins. The V2 manifest
changes only those two digest values. Parameters, the 23-file roster, native
semantic declarations, open obligations, unknowns, properties, historical
anchor, and qualification and activation fields remain identical.

The changed files were reviewed as dependency context:

- The lockfile changes from 190 to 191 package entries. It adds the local
  `trnm-generation-prepare-boundary` package and adds that dependency to
  `trnm-service-settlement`. All 162 registry package entries, including
  versions, sources, checksums, and dependency records, are unchanged.
- The node manifest retains `default = []`, its existing dependency
  declarations, and every existing feature value. Four explicit, default-off
  feature families are added: `hia-generation-prepare-native`,
  `hia-generation-local-mutation-native`,
  `hia-generation-checked-bulk-fold-native`, and
  `hia-generation-verify-native`.
- The 23-file roster does not cover the entire new crate, all transitive sources,
  every feature combination, or a resulting binary. The review cannot establish
  the correctness of every newly reachable HIA path.

## Explicit selection and preserved history

The original no-selector behavior and `--current-source` retain their original
map identities. V2 is available only through `--current-source-v2`. The CLI and
Python API refuse simultaneous selectors. Missing selected files, relabelled
maps, changed sources, and caller-repinned maps produce errors. No reader
automatically selects a latest map or generates replacement pins.

The reader retains independent literal anchors:

| Binding | SHA-256 |
| --- | --- |
| Original manifest bytes | `abe5c09b3db2ef60ea6b23a7adfc92d492d41a15c83a71eb6c6c13c87567d3f5` |
| Current-source V1 manifest bytes | `49e2d00d8e3d5f53663dc4a08b4c58909fb8aa3208d141a6e2ca9b05208a4197` |
| Original canonical source map | `f923c702372be072b3016ed10edbc766b6f0e1969430848767eefff003ab716e` |
| V1 canonical source map | `96a09b2952e2b7a206916dc5e367aa1e678369ff401a89798fcdee64a11dee02` |
| V2 canonical source map | `e8369d948aaef36302c80ba3e556acbbc31301299901299b17c4393590d7c811` |

V2 verifies both historical manifests before inspection and rereads them after
the cost-contract composition check, in addition to the existing selected-map
and listed-source rereads. These bounded reads detect the tested interval
changes; they do not promise an atomic snapshot against a privileged concurrent
writer.

V2 reports `source_selection = explicit-current-source-v2`, the selected
manifest, the new review context, and the prior current-source manifest digest.
The semantic schema remains V1: no consensus rule, stored runtime format,
signed domain, theorem, or authorization contract changes. Repository-truth CI
and its exact-command controls explicitly select V2; preservation tests still
require old selectors to refuse the actual current Cargo files.

## Executed defensive verification

These checks were actually executed on the initial working candidate:

| Check | Observation |
| --- | --- |
| `bash scripts/project-preflight.sh --dev` | PASS, 29 packages, correct development branch |
| `python3 -B formal/pon-nakamoto-v1/test_joint_consensus_qualification.py --current-source-v2 -v` | 54 tests passed |
| `python3 -B scripts/ci/test_ci_contract.py MergedQualificationLaneTests.test_joint_consensus_qualification_commands_cannot_be_omitted_moved_or_skipped -v` | 1 test passed |
| AST comparison of existing test methods against the review-context checkout | All 40 original method bodies unchanged; 14 new methods |
| Parsed historical/current Cargo comparison | 162 registry entries unchanged; one new local package; node default features and dependencies preserved |

The suite retains the original 35 semantic/claim-boundary methods, the original
five source-selection methods, and adds 14 V2 methods. The 35 semantic methods
select the real current V2 files. The five original source-selection methods use
exact historical two-file fixture bytes in a disposable temporary scope. The
fixture has independent digest anchors and the prior review context; it never
replaces working-tree Cargo files or changes the reader. Separate V2 controls
prove that historical fixture bytes do not satisfy V2 and that old selectors
refuse the real current bytes.

The new controls cover independent anchors, only-two-pin changes, explicit
selection, missing-map refusal, preservation of both historical manifests, exact
dependency bytes, caller-repin refusal, retained qualification boundaries, and
selected/prior/base manifest changes during inspection. These local
source-integrity and declarative-claim tests do not run a live network or an
exploitation workflow.

The command semantics verified by the suite are:

| Mode on the reviewed current tree | Exit status | Meaning |
| --- | --- | --- |
| `--current-source-v2 --check` | 0 | Listed-source consistency only; `HOLD_NO_GO` |
| `--current-source-v2 --require-qualified` | 3 | `REFUSED_UNPROVED_JOINT_CONSENSUS` |
| `--current-source --check` | 2 | V1 refuses the current lockfile |
| `--check` | 2 | Original map refuses the current lockfile |

After these tests, the local workspace filled and its executor restarted.
Ephemeral checkouts and standalone log files were lost; the executed tool
observations and complete patch content were retained in the audit session.
This infrastructure failure is not evidence of a protocol result. The patch was
restored to a fresh checkout of the same review-context commit. On that restored
working candidate, the 54-method suite passed again (0.868 seconds), the CI
selector control passed again (4.602 seconds), and all four standalone reader
modes returned the exit statuses shown above. Fresh stdout/stderr logs and their
SHA-256 digests were retained in the audit evidence bundle. The 40-method AST
preservation check, parsed dependency comparison, six local documentation links,
and scoped whitespace check also passed on the restored candidate. These are
working-tree results. Commit-wide graph/build and source-corpus gates still need
separate integration evidence.

## Research blockers remain open

No result here proves all-algorithm useful-work cost hardness, quantum cost
calibration, qualified honest progress under churn, bounded complete delivery
including verification and storage queues, a joint native reduction for common
prefix/growth/quality, or lifetime composition across adaptive starts and
reorganizations.

The native work primitive and fully checked chainwork are implemented
components. They do not alone prove that repeated work improves a Hepta
Neuron/Cell, that a model evaluation is independent and robust, or that every
node can safely adopt updates. A source-contract pass cannot turn the configured
six-successor and six-times-inclusion-work policy into deterministic finality or
a numerical security guarantee.

The closed item is making the reviewed development dependency context explicit
to the selected consistency reader while preserving historical refusals. The 13
obligations, 18 unknown environment inputs, and 16 unknown cost points remain
unresolved and machine-visible. Each later closure needs its own mathematical
argument or attributable execution evidence and a separately reviewed contract
change.
