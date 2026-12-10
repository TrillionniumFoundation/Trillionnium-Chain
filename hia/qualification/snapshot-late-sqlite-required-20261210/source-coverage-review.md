# Snapshot late SQLite coverage review

**Status: source-bound read-only review; strict admission remains INCOMPLETE.**

The actual Snapshot shard passed 11 tests without failures, errors, or skips, followed by 28 project-boundary tests. Total execution was 664.479 seconds; the assigned shard was 628.576 seconds, within the unchanged 20-minute budget. The exact 4470 captured sources remained stable. Production build-provenance and raw-log readers accepted ten actual builds: two direct and eight self-hosted. This local run reused the fixed compiler and is not a hosted or cold-bootstrap claim.

The five frozen parent CI code fixes were present and the original Rust build was rerun under the copied toolchain declaration. The worktree remains based on Bench 8bd9d146; plan/PQ were not modified, and final sealing provenance is not yet admitted.

## Contract reading

> Actual permitted failure after hidden row seal, including FINALIZE/COMMIT/CLOSE boundaries, never publishes the candidate and preserves real cleanup evidence

The sentence names three boundaries but does not explicitly say each must independently return an injected error. It also does not say one COMMIT failure automatically discharges every reachable finalization, commit, and close obligation.

Identify the admitted post-seal failure domain, the reachable returns and cleanup paths at every named boundary, and evidence that a permitted failure cannot publish the checked hidden candidate.

No standard or strict state is changed by this review. A source argument that a particular error cannot occur is recorded separately from actual successful cleanup and cannot be relabeled as an observed error. The independent wording review from scope_audit reaches the same limited conclusion and grants no strict admission.

## FINALIZE after a terminal DONE

The bound SQLite source is version 3.54.1, 9,582,521 bytes, SHA256 0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52. Exact sections retain all three terminal DONE routes, the shared progress/return path, modern prepare flags, reset, finalization, and error-exit functions.

For the actual native full-row SELECT, a successful modern step has already halted the VM with stored rc=OK. The ordinary provider finalizer performs the retained-handle lookup, calls sqlite3_finalize, releases the node, and returns the actual code. There is no intervening database execution or allocating SQLite API in the selected sealed interval. SQL logging is compiled out. Under the ownership, callback, and closed-schema premises, Reset does not halt/commit the VM again and finalization returns OK.

Latest DONE alone is not an unconditional theorem after arbitrary later connection activity: sqlite3ApiExit can map a later database allocation error to NOMEM. Invalid handles, concurrently changed connection state, extension destructors, and other queries are outside the premises.

Original Rust has an additional source-derived route. Consuming Rows to DONE calls sqlite3_reset and propagates its Result; rewind makes the statement READY with rc=OK, before Statement destruction. The observer does not wrap sqlite3_reset. The additional row.rs identity was inspected after the run and is not asserted to have been captured by the existing producer before/after build.

| Finalizer entry condition | Actual source return behavior | Scope |
|---|---|---|
| pStmt is null | SQLITE_OK | Current-profile conditional source analysis. |
| Non-null Vdbe fails vdbeSafety | SQLITE_MISUSE | Invalid or finalized handles were not manufactured or dereferenced for a probe. |
| Valid statement is still VDBE_RUN_STATE | sqlite3VdbeHalt may perform transaction/statement cleanup and change p->rc; finalize returns that code through sqlite3ApiExit | A successfully completed DONE statement is already HALT, or READY after the original iterator reset. |
| Valid HALT/READY statement | sqlite3VdbeReset returns p->rc & db->errMask; sqlite3VdbeDelete destroys it; sqlite3ApiExit applies the database OOM/error mapping | Current-profile conditional source analysis. |
| db->mallocFailed is set, or the prior return is SQLITE_IOERR_NOMEM | SQLITE_NOMEM | Latest DONE alone is not a universal guarantee after arbitrary intervening connection work. The bounded no-intervening-allocation premise is required. |
| Selected prepare_v2/v3 statement last returned DONE, with no intervening database error-producing work | Stored rc is SQLITE_OK and state is HALT; the original Rows reset rewinds it to READY with rc SQLITE_OK. The applicable finalizer therefore returns SQLITE_OK. | This is source reasoning under the stated current-profile premises, corroborated by actual selected traces; it is not an observed independent finalizer failure. |
| Selected COMMIT step actually returned SQLITE_INTERRUPT | The captured ordinary finalizer returns the retained SQLITE_INTERRUPT code (9). | This propagated COMMIT error is different from a newly generated SELECT-finalization error after DONE. |

## Required premises

- Exact SQLite 3.54.1 source, actual compiled provider options, exact production HIA provider object, and the original rusqlite 0.41.1 package are bound below.
- The selected connection and statement handles are live, exclusively owned, and serialized under the provider contract. No stale or fabricated handle is created.
- The selected full-row SELECT uses prepare_v3 (prepare_v2 has the same SAVESQL flag). Its last actual step completed with SQLITE_DONE. The original Rust Rows iterator may then invoke sqlite3_reset before Statement destruction.
- Between the selected terminal row step/reset and ordinary row FINALIZE, the observed native provider boundary does not execute another SQL statement or an allocating SQLite database API. The observer only reads existing SQL/handle metadata and emits the record.
- The selected closed-schema SQL uses no application virtual table, extension, backup, incremental blob, custom destructor, or custom profile callback. Generic library behaviors outside these premises are not ruled out.
- SQLITE_ENABLE_SQLLOG is absent from both the actual compile flags and the actual runtime option roster. Trace profiling has no remaining startTime after completed step.
- Actual CLOSE entry has zero SQLite statements and zero externally owned statements. Provider reset visits every retained statement before closing retained databases.

## Actual six cases

| Case | Actual COMMIT event / result sequence | Actual close | Native reset count |
|---|---|---|---|
| native-commit-authorization-denied | [[2, 23]] | sqlite3_close_v2=0 (0 statements) | 1 |
| native-commit-interrupt | [[2, 0], [3, 9], [4, 9]] | sqlite3_close_v2=0 (0 statements) | 2 |
| native-passive | [[2, 0], [3, 101], [4, 0]] | sqlite3_close=0 (0 statements) | 0 |
| original-commit-authorization-denied | [[2, 23]] | sqlite3_close=0 (0 statements) | n/a |
| original-commit-interrupt | [[2, 0], [3, 9], [4, 9]] | sqlite3_close=0 (0 statements) | n/a |
| original-passive | [[2, 0], [3, 101], [4, 0], [2, 0], [3, 101], [4, 0]] | sqlite3_close=0 (0 statements), sqlite3_close=0 (0 statements) | n/a |

Event 2 is prepare_v3, 3 is step, and 4 is finalize. All seven completed full-row SELECT cursors across these six executions actually returned DONE before their finalizer returned 0. The two original passive scans are preserved as two actual sequences.

Native post-seal calls are bound to exact raw SQLite offsets. The interruption case observes COMMIT step=9 and finalize=9; authorization denial observes prepare=23 without a COMMIT statement. Native failure frames withhold the checked hidden candidate, the row heap is erased, and the provider release counts are actual observations. Original error unwinding performs real ROLLBACK followed by ordinary CLOSE. No observed CLOSE error is claimed.

## Actual HIA provider cleanup inventory

The complete literal emission from provider_native.hepta matches the actual qualified 15,464-byte provider.o, SHA256 07022f3e9db25cec3667f4349b41200d476fbf7ebc5aca320e8ee6d9559516b6. This was read-only byte/disassembly analysis, not a substitute build or runtime test. Disassembly and ELF relocations account independently for six SQLite cleanup calls plus the destructor-to-reset call.

| Path | Actual object call offset | Cleanup behavior | This increment runtime coverage |
|---|---|---|---|
| reset-statement-pass | 0x220 | Finalize, remove and free the resource node, increment actual resource count, and continue regardless of the finalizer return. | Native COMMIT interruption; the retained COMMIT finalizer actually returns 9. |
| reset-database-pass | 0x2cd | Remove the node, call close_v2, free its node and increment the actual count; the reset API returns resource count rather than SQLite return codes. | Native interruption and authorization denial both actually close with code 0; reset counts are 2 and 1 respectively. |
| owner-destructor | 0x31d | Reset resources, destroy the mutex, and free the owner. | Ordinary owner teardown after every native case; no separate new destructor-failure claim. |
| open-retain-refusal | 0xa4e | Close the handle, then return the provider's allocation-refusal sentinel. | NOT_EXECUTED; this is a source-bound branch inventory, not successful-open late-case evidence. |
| ordinary-close-op3 | 0xabd | Return the real SQLite code; remove/free the retained node only on SQLITE_OK. A nonzero result leaves ownership for later reset. | Native passive close is 0; original Rust ordinary close is also observed as 0. An independent BUSY/error is not observed. |
| prepare-retain-refusal | 0xc80 | Finalize that statement and return the provider's allocation-refusal sentinel. | NOT_EXECUTED; no post-seal resource-node malloc-refusal case is claimed by V10. |
| ordinary-finalize-op9 | 0x127b | Save the actual return, always release/free the statement node because finalize destroys the statement, then return the saved code. | Post-seal completed row SELECT returns 0 in all three native modes; passive COMMIT finalizer returns 0. Interruption cleanup uses reset-statement-pass instead. |

Reset also closes retained descriptor nodes. The selected Snapshot SQLite path has no such descriptor node, and this review makes no new descriptor-failure claim.

## Remaining scope and evidence gaps

- **independent-close-error — NOT_OBSERVED**: The completed actual close-source proof and current zero-statement ownership premise lead to OK for the selected close_v2 cleanup; ordinary sqlite3_close additionally has BUSY for outstanding statements, absent at the selected close entries. No invalid handle or synthetic close return is introduced.
- **independent-select-finalize-error — NOT_OBSERVED**: Current source reasoning explains successful finalization after terminal DONE under the explicit premises. It does not manufacture an error or treat the propagated COMMIT finalizer error as a new SELECT-finalizer fault.
- **other-post-seal-error-families — NOT_EXHAUSTIVELY_EXECUTED**: This increment actually observes COMMIT authorization denial and progress interruption. It has no new claim that every allocator, I/O, extension, or concurrent-connection error family was independently executed.
- **original-reset-observation — SOURCE_DERIVED_ONLY**: The unchanged Rust Rows reset route is reviewed, but sqlite3_reset is not among the seven wrapped SQLite calls in this increment. The additional row.rs hash was inspected after the full eleven-test run; the existing close-proof producer did not add it to its before/after source roster.
- **all-provider-allocation-refusals — SOURCE_INVENTORY_ONLY_FOR_UNEXECUTED_BRANCHES**: The two resource-retention refusal cleanup sites are in the actual HIA object, but neither is independently exercised by the six current late SQLite cases.
- **full-strict-admission — INCOMPLETE**: late-sqlite-failure remains INCOMPLETE; guarded-carrier-lifetimes and negative-source-integrity remain unexecuted. The full Snapshot/Node/retirement flags stay false.

These limits describe the observed coverage; they do not impose a new requirement that every SQLite error family must be injected. Any later strict decision must use the unchanged full-pass rule and complete reachable path coverage.

The additional original iterator source is `/home/qq/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/rusqlite-0.41.1/src/row.rs`, 21,556 bytes, SHA256 `8ecaf7550df88a2786c427170ac0e28232f112b64a3880945351fccf27a976e7`. Its current bytes and copied source are fenced by this review. The existing runtime close-proof roster does not include it. If its reset semantics become a mandatory producer claim, its exact identity should be added to that roster before the final runtime rerun; this review did not change the roster.

## Reviewable source records

- actual_close_source: `/home/qq/trnm-hia-continuation-81b89/snapshot-late-sql-v10-full-eleven-ci-parent-v1/hia-state-import-snapshot/late-sqlite/close-source-proof.json`; SHA256 `6c6fa866e0e8d64e63610b44361e4a612b9b1fbe48c7c9c2edfd9d5242015bef`.
- actual_hia_provider: `/home/qq/trnm-hia-continuation-81b89/snapshot-late-sql-v10-provider-static-review/report.json`; SHA256 `bdc86f1ffd84ce720af254b042d2543e73327a10550a7e19ae98827acf92672d`.
- core_finalize: `/home/qq/trnm-hia-continuation-81b89/snapshot-late-sql-v10-finalize-readonly-source-v2/source-sections.json`; SHA256 `3f2d4cdd5f75e0834ae7fea53febe21bfac6896c429a7038066e2f982bd42693`.
- done_and_actual_profile: `/home/qq/trnm-hia-continuation-81b89/snapshot-late-sql-v10-finalize-readonly-source-v5/source-sections.json`; SHA256 `fa77ba4487c68c98acc99320e94b5f7991b702b409a1682d8f43691107934062`.
- done_routes: `/home/qq/trnm-hia-continuation-81b89/snapshot-late-sql-v10-finalize-readonly-source-v5/done-routing-supplement.json`; SHA256 `e96ec25c3ab02f19f30000c4ba7f231afafb978697743b2bb14110ca50c25c7a`.
- finalize_callees: `/home/qq/trnm-hia-continuation-81b89/snapshot-late-sql-v10-finalize-readonly-source-v4/source-sections.json`; SHA256 `3334c98b55eed9d80d9408241d87a95cdf228662e4eaad7a6de568d45e18ac90`.
- original_row_reset: `/home/qq/trnm-hia-continuation-81b89/snapshot-late-sql-v10-finalize-readonly-source-v6/source-sections.json`; SHA256 `f6ac2432b77abd2aca69113caa50441225d2194c1d4968ac261181ac2893d3fe`.

The full JSON report retains exact function-section hashes, original package identities, actual compile flags/runtime options, all six raw-trace identities, completed row-finalizer sequences, and the stable 66-input review fence. No production code, strict requirement, plan, or PQ pin was changed.
