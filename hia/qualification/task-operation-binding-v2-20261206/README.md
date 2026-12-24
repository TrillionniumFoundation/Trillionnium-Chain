# Task operation BindingV2: actual value differentials and preserved build failures

The [native value component](../../platform/service_settlement/TASK_OPERATION_BINDING_V2.md)
implements the original complete Borsh syntax, validity checks, canonical encoding
and SHA-256 binding ID. This checkpoint records successful finite native
differentials and a separate failed fresh Cargo unit gate. The aggregate
[report](report.json) keeps those outcomes distinct.

## Executed native and original comparisons

| Observation | Native execution | Original reference | Result |
| --- | --- | --- | --- |
| [Initial focused run](focused-report.json) | Direct and Selfhost, 3,314 calls each | Actual unchanged Rust methods through the retained, independently linked adapter | PASS, 11.883194855 seconds |
| [Canonical graph run](canonical-report.json) | Both backends freshly built through the installed main graph, 3,314 calls each | The same explicitly retained real Rust adapter | PASS, 13.295114465 seconds |
| Fresh persistent unittest, attempts 1–3 | No native test was reached | Fresh locked offline original Cargo build failed in bundled SQLite compilation | FAIL, zero tests executed |

Each native backend executes 2,697 decoding cases, 60 direct original value-method
comparisons and 557 output/workspace capacity or refusal-atomicity cases. Every
resource tag, the complete Contribution/Evaluation/Repair truncation sets,
512/513-byte extent boundary, all six hash fields, resource-word boundaries,
canonical bytes, actual original IDs and complete output tails are checked.

The new canonical artifacts have SHA-256
`f9e7905acfac734a3d33745268f3c0ab793d2f411ed99bb9791ea1441d926205`
(Direct) and
`120fea3b192b4d13094c988edce0e53f2d5ea92cbb556e2ce4359911255ae031`
(Selfhost). Their bytes match the corresponding earlier focused artifacts.
The canonical run rehashed 20 source/reference inputs before and after execution,
also held the Git head/tree unchanged, and retained its complete main-graph source
copies and fresh build receipts.

An independently invoked [wire reader](read_observations.py) verifies every
retained original command/result and decoded native result. Both the
[focused readback](focused-independent-readback.json) and
[canonical readback](canonical-independent-readback.json) passed: per backend,
109 complete records, 2,764 actual original commands and 3,314 native calls.
It checks real original error distinctions, complete canonical bytes and IDs,
unchanged input/refusal scratch, output capacity ordering and all output tails.
This reader executes no native code and does not substitute for the runtime runs.

## Fresh original build failures remain failures

The [first log](formal-attempt-01.log) records zero tests in 32.409 seconds;
the [second log](formal-attempt-02.log) records zero tests in 9.579 seconds.
Both failed while building the original `libsqlite3-sys`: `cc1` was terminated
with `Killed`, and Cargo returned 101. The underlying host cause was not established.
No automatic approval rejection was observed.

The third attempt changed only GCC's internal garbage-collector settings through
the explicitly recorded `CFLAGS`, retaining the original source, features,
code-generation settings, Cargo two-job setting, 160-second Cargo deadline and
all test assertions. GCC's [14.2 documentation](https://gcc.gnu.org/onlinedocs/gcc-14.2.0/gcc/Optimize-Options.html)
describes these two parameters as compiler memory-management controls without
an effect on code generation. This attempt also failed at `cc1`, executing zero
tests in 13.364 seconds. Its complete [stderr](formal-attempt-03.stderr),
[stdout](formal-attempt-03.stdout) and [invocation result](formal-attempt-03-result.json)
are retained. The source observations and all three emitted failure logs are
also inside the canonical archive. The unchanged unittest helper cleaned up its
private Cargo target directories; this checkpoint does not claim to retain those
failed target trees.

The canonical native run explicitly reused the existing real original adapter;
it did not patch `setUpClass`, substitute a host implementation, mark the fresh
Cargo gate successful or skip its three mandatory test methods. The original
adapter's earlier compiled-library provenance belongs to the separately retained
full Service failure archive, SHA-256
`c00ea28a2a45d590895467a03f8c8acb86e3de85af4ce669fb6337629d074865`.
That earlier full Service gate remains failed in its real original Unix socket
fixture, separately from these fresh compiler failures.

## Complete archives and independent readback

| Archive | Bytes | Contents | SHA-256 |
| --- | ---: | --- | --- |
| [focused.tar.xz](focused.tar.xz) | 4,477,396 | 55 data files plus the embedded member manifest; original adapter, both native artifacts, full raw streams, source snapshots and initial diagnostic failures | `8ae07a201461b42f5f088b923beb6741151add571a7a9de05bde0d2a5df3730d` |
| [canonical.tar.xz](canonical.tar.xz) | 508,908 | 50 data files plus the embedded member manifest; fresh main-graph builds, full raw streams, exact source copies, all formal failure observations and reader/driver sources | `40425bd5c78cebc87d79b89d7e009dfd90d1e6413641091284c677d4d9b219d7` |

The [focused member list](focused-members.json) and
[canonical member list](canonical-members.json) bind every regular member's
bytes, SHA-256 and mode. The independent archive reader checked all 56 and 51
members, including the embedded manifests, and read each complete XZ stream to
verify its integrity. The [focused](focused-archive-independent-readback.json)
and [canonical](canonical-archive-independent-readback.json) readbacks passed.
No files were extracted and no native execution occurred during archive readback.
[verify_archive.py](verify_archive.py) preserves this checker.

The original [focused receipt](focused-archive-receipt.json) and
[registration proposal](registration-proposal.json) are historical observations:
their then-pending main-graph status is preserved. The new
[canonical receipt](canonical-archive-receipt.json) records the subsequent archive
readback. The retained [runner](canonical-runner.py) records its actual environment
paths; it is an observation driver, not the mandatory CI entry.

For portable wire readback, restore `canonical.tar.xz` into a fresh directory and
`focused.tar.xz` into its `focused/` subdirectory. Run from the fresh directory:

```sh
python3 -B driver/read_observations.py --observations canonical --path-map restoration-map.json --output new-readback.json
```

The explicit [restoration map](restoration-map.json) relocates original absolute
paths to retained copies while preserving every required identity check.

## Integration and remaining scope

All [53 CI partition and inventory checks](ci-inventory.txt) passed in
46.495 seconds. The complete three-method BindingV2 module is assigned to the
existing `general-settlement` shard with its shared original Cargo owner. Future
similarly named modules keep their prior ownership; existing job budgets and
mandatory assertions remain. The [repository check](repository-check.json)
records the final local integration check.

The inventory contains 443 kernels, 120 native foundations and 776 HIA sources.
All 26 original packages remain, zero packages are retired and all nine whole-chain
gates remain open. Binding validity creates no one-time begin token, funding or
target authorization, durable Event state, payment authority or production Node
ownership. The separately developing six-event state owner is not qualified by
this value checkpoint.
