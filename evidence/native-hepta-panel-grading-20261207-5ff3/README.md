# Native Hepta declared-panel grading: executed candidate

The tested code is Chain commit
[202d949405c0180ecede671231e5e6f8d9e0cd16](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/202d949405c0180ecede671231e5e6f8d9e0cd16),
stacked on the data-only replay candidate `3db98d56`.
The earlier [CANDIDATE.json](CANDIDATE.json) records the genuine pre-execution
checkpoint. [RESULT.json](RESULT.json) and the original receipts below record
the completed bounded verification. The production/test code did not change
after that checkpoint.

## Verified behavior

| Check | Observed result |
| --- | --- |
| Linux native example tests | 18 passed; 10 new grading tests plus 8 unchanged core replay tests |
| Scoped Clippy | `-D warnings`, exit 0; selected example and its dependency compilation |
| External-file CLI | All 5 expected outcomes: 3 successes and 2 deliberate refusals |
| Source controls | 18 negative controls passed; 2,650 declared paths checked, existing HOLD preserved |
| Source inventory, formatting and whitespace | Passed |
| Exact Cargo resolution | 135 packages/nodes with the Linux filter, 26 workspace packages; full resolve equals the parent after only repository-path normalization |
| Manifest, lockfile, toolchain and original core codec/tests | Byte-identical to the parent |

The first native build took 99.45 seconds including compilation; the tests
themselves completed in under the printed 0.01-second precision. Scoped Clippy
used the retained compilation cache. These are engineering timings, not
training speed or model-efficacy measurements.

The CLI input files are separate files, not `include_bytes!` fixtures. Label
plans were frozen before the prediction call. The synthetic positive control
has a paired count delta of +1 and preserved retention; it creates no useful,
eligible, adopted or reward field. Changing its label bytes while keeping the
original plan pin returns `DENSE_EVAL_RETAINED_BYTES`.

The latest native gen2/gen3 artifacts and original training inputs were read
byte-for-byte from Hepta
[0eeb9b34e476bca592b528e55aec21c9d3ce96e7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0eeb9b34e476bca592b528e55aec21c9d3ce96e7).
The gen3 artifact SHA256 is
`0ad7061e67085f0ae212ecd01f6bd832c1be08a3a5132fe39f733efadbdfdf63`.
Prediction succeeds on this exact family. Presenting its two known training
rows as future inputs then returns
`DENSE_EVAL_KNOWN_FUTURE_INPUT`. The original source/lineage withdrawal and
Memory lease revocation are not copied into a current permission.

## What remains open

This component checks declared data relationships. Its opaque prediction
comes only from the original codec; the worker receives no labels; the grader
checks retained bytes, pair generations, ordered actions, panel/row/input
identity and the declared known-input set. Zero, negative and
retention-regressing results remain observations.

No original evaluation-purpose lease, independent panel/label owner,
authenticated future arrival, complete ancestor exposure record, target
execution fence, physical meter, FinalUse, delivery/payment or useful-work
qualification is provided. Known-input equality applies only inside the
frozen source/encoder context. Typed label separation does not establish
independent administration or operating-system isolation.

The concrete existing owners, missing interfaces, required call order and
crash/revocation refusal points are documented in
[the boundary contract](../../docs/development/HEPTA_DENSE_EVALUATION_BOUNDARY_V1.md).
The original intake schemas, consensus gates and qualification flags remain
unchanged.

## Evidence and reproduction

- [Native test receipt](native-attempt-01/test.receipt.json) and
  [raw log](native-attempt-01/test.log).
- [Clippy receipt](native-attempt-01/clippy.receipt.json) and
  [raw log](native-attempt-01/clippy.log).
- [CLI outcomes](cli-attempt-01/SUMMARY.json), separate exact inputs, outputs,
  error streams and per-call receipts in that directory.
- [Linux resolve graph](graph-platform-attempt-01/exact-resolved-graph.json)
  and [comparison receipt](graph-platform-attempt-01/receipt.json).
- [Source-control receipts](source-check-attempt-01/receipts.json).
- [Execution harnesses](execution-harnesses.json) preserve the exact Python
  orchestration source; the Cargo command arrays and all file pins are in the
  original receipts. Harness paths refer to the isolated audit directory.
- [Transport observations](transport-observations.json) retain the initial
  launch-unknown results. Their original keys were reconciled; a read-only
  PTY established unchanged source before the guarded sync. They were not
  counted as source test failures or successful executions.

The unfiltered all-platform metadata has 183 packages, while the platform
filter used in the parent and this comparison has 135. Both original metadata
streams remain on the durable execution host with hashes in their receipts;
the complete Linux resolved graph is retained here. This difference is a
command-scope difference, not a dependency or lockfile change.
