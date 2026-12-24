# Complete Worker eighteen-field audit JSONL consumer — 2026-12-22

This checkpoint connects native JSON-only serialization to the actual ordinary
Worker's selected `export-audit` JSONL loop. It follows the published complete
audit-index consumer commit `b676afe8e4a108d99c149fee4a95776ca9b834eb`.

## Behavior and preserved ordering

The selected path borrows the eighteen original export fields into a typed
WJL1 frame. HIA validates and measures the complete row, then emits exactly
the original JSON object. It owns field order, optional nulls, empty strings,
full integer values and UTF-8 escaping. The Rust boundary checks native
return values and exact output shape; it does not serialize through serde
or impose a fixture-sized input/output limit.

The handler preserves this order:

1. Load and validate the complete original journal, then select and project rows.
2. Create the output parent and file through the original operations.
3. For each JSONL row, serialize that row, write its JSON bytes, then write the separate newline.
4. After primary JSONL or Markdown output completes, run the retained native index, first-task query, pretty serializer and index write.

The JSON-only native result deliberately excludes LF. No whole-export
materialization is inserted before the per-row writes. The selected tests
exercise both early output failures and a later FIFO write failure, preserving
the original failure order. The original serde expression remains in the
default branch, and the old contiguous JSON write/newline write pair remains
present. The strict inverse restores the exact final seventh consumer, then
every earlier verified layer and the complete original implementation.

## Executed evidence

| Check | Result |
|---|---:|
| Default Worker unit tests | 407 |
| Selected Worker unit tests | 436 |
| Integration tests per profile | 5 flush + 5 private submit |
| Complete formal Rust executions | 863 |
| Complete unfiltered formal suites | 6 |
| Strict Clippy and formatting | PASS in both profiles / PASS |
| Exact ELF integrity refusals | 44 |
| Existing actual audit CLI | 16 processes |
| Exact clock observations | 104 across both profiles |
| Additional actual JSONL/Markdown exports | 40 processes |
| Additional actual audit queries | 30 processes |
| Build profiles | 1 selected, 1 unselected, 8 exact refusals |
| Source guards | 90 |
| Native/CLI oracle tests | 16 |
| Independent Rust ABI tests | 11 |
| Separate large-input native calls | 18 |
| Complete source union | 634: 632 formal + profile helper + migration registration |
| Decision-native archive objects | 21 |
| Required ordinary / unit-test objects | 20 / 21 |

Independent ABI tests and large-input native calls are separate from the 863
formal Rust executions. Original native build receipts retain their
`EMITTED_NOT_EXECUTED` status. Later formal, CLI and ABI reports provide the
actual execution evidence.

The actual CLI uses byte-identical ordinary test-profile executables from the
final formal run. Its ten complete fixture families cover empty and excluded
journals, all eighteen fields, escaped control characters and Unicode,
1,025 and 100,000 rows, wide raw/escaped/UTF-8 request fields, and a
67,104,768-byte near-limit journal. Every `source.raw` and `ingress.jsonl`,
complete output and index, oracle, query receipt, raw stream and final
readback is retained. Original query limits are not widened to accommodate
large fixtures; each scenario records whether actual queries are expected.

The eleven standalone ABI tests execute all 32,768 optional-presence masks,
complete integer domains and every text-field position. They also exercise
typed frames and escaped JSON output above 64 MiB. Those are typed-boundary
tests, not a claim that oversized journal inputs are accepted. Malformed
framing, capacity and response checks retain atomic refusal behavior.
The separate Direct/Selfhost large-input observations preserve eighteen
actual native calls and their complete independent oracle bytes.

## Source and artifact identity

All 634 input files agree byte-for-byte with the final source snapshot,
the independent JSONL worktree and the main Git index. The reviewed migration
registration and profile helper are included in that union. The appended
component README is documentation outside the qualified union. The 28 reviewed
source changes remain frozen during packaging and are checked again against
the exact committed blobs after the original commit hook runs.

The selected archive adds `audit_jsonl_line_measure.o` and
`audit_jsonl_line.o`. All nineteen prior decision objects remain unchanged.
Both original clock objects and their separate archive remain unchanged.
The original eight-map index consumer, Markdown/display/selection paths,
historical tests and prior HIA helpers are retained. The fixed Selfhost
compiler and toolchain identities remain in the original build receipts.

## Complete archive and honest failures

- [report.json](report.json) records scope, counts, identities and preserved behavior.
- [qualification.json](qualification.json) is the unchanged final v9 report.
- [cli.json](cli.json) retains all 40 export and 30 query observations.
- [cli-formal-binding.json](cli-formal-binding.json) binds actual workers and source bytes to the formal run.
- [source-index-binding.json](source-index-binding.json) retains the original 634-source integration binding.
- [integrity-controls.json](integrity-controls.json) retains all 44 exact ELF refusals.
- [profiles.json](profiles.json) and [profiles-formal-binding.json](profiles-formal-binding.json) preserve the ten actual configurations.
- [migration.json](migration.json) preserves global migration scope.
- [prevalidation.json](prevalidation.json) preserves 90 guards and 16 native/CLI oracle tests.
- [evidence-manifest.json](evidence-manifest.json) lists every complete archive member and byte identity.
- [evidence.tar.xz](evidence.tar.xz) contains all original evidence trees, source snapshots, commands, receipts, metadata, actual native/ELF artifacts, full large inputs/outputs and the preceding publication history.

The fixed precommit history has 41 closed jobs: 36 succeeded and five failed.
The original SSA validation failure, nested inverse-suite failure, source
preparation field-order failure, duplicate migration registration failure,
and first selected Worker compile failure remain intact. The compile failure
was confined to the new FIFO fixture's unavailable locked rustix API.
The minimal correction uses `mkfifoat(CWD, ...)`; production code and the
historical prefix remain byte-identical. Source guards, native binding,
full Worker qualification, actual CLI and profiles subsequently passed.

The sealed runtime evidence contains 287 byte-exact original metadata files,
including actual request environments and exit witnesses, and 82 raw streams:
48,747 stdout bytes and 3,195 stderr bytes. Structured API views are explicitly
reserialized; native status/read response text is also retained, and every
stream is reconstructed from `bytes_hex` and compared to the original log.
Two transient read-only observation timeouts are preserved as observation
errors, not relabelled workload failures. Collection and seal operations are
excluded from the 41 qualification/diagnostic jobs.

The complete 198-file seventh publication evidence is included separately.
Its original hook, committed-source/link checks, bundle, successful ordinary
push and independent remote verification remain intact. All nested manifests
are covered by the outer archive. Cargo-created hard links in the original
oracle build are read-only sources; both names and their complete bytes are
copied into separate regular archive members. Their exact source topology is
recorded, and no source link is removed or changed.

Every file is copied, hashed, compressed, actually unpacked and read back.
No already-qualified full suite, ABI test, CLI scenario or build profile is
rerun during packaging. Commit, committed-link gate, bundle and remote-push
receipts are sealed separately after publication.

## Remaining scope

This checkpoint qualifies the actual selected JSONL serialization consumer.
Original journal limits remain 64 MiB and 100,000 rows; eight internal workers
and the 500 ms journal-lock deadline are unchanged. It introduces no service
budget or whole-process memory claim.

Migration records 1,104 HIA sources, 558 native source units, 246 native
foundations, 26 accounted legacy packages and zero retirements. All nine
global gates remain OPEN: system I/O, persistent node, cryptography, node
integration, service budget, cross target, model loop, consensus research
and retirement. Whole Worker completion, whole-chain completion, production
activation, retirement acceptance and removal of the old stack remain false.

