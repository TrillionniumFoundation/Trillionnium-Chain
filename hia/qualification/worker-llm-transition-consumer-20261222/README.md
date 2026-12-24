# Complete Worker LLM attempt transition — 2026-12-22

The selected ordinary Worker calls the genuine HIA transition after every LLM
attempt, including success. It decides success, nonretriable failure, exhaustion,
continuation and the full-width saturating delay. The caller preserves original
response/error ownership, the inclusive attempt budget and operation/sleep order.
The typed request is 17 bytes; the result is nine bytes.

## Executed acceptance

| Check | Actual result |
| --- | --- |
| Default complete Worker | 407 unit + 10 integration tests PASS |
| Selected complete Worker | 418 unit + 10 integration tests PASS |
| Total actual test executions | 845 across six unfiltered suites |
| Retained tests removed | 0 |
| Source recovery and mutation guards | 53 PASS |
| Native kernel and ABI tests | 5 PASS, exercising Direct and pinned Selfhost |
| Strict Clippy and workspace rustfmt | Both Clippy profiles and formatting PASS |
| Actual build-script profile checks | 10 PASS |
| Actual audit CLI | 12 invocations; complete exports and indexes identical |
| ELF role and executable mapping refusals | 17 PASS |
| Migration inventory | 1,100 HIA files; 558 source units; 242 foundations; 26 original packages accounted for |

The archive retains eleven independently checked native objects. The ordinary
Worker requires ten production entries; the unit-test ELF also retains the
scalar retry policy. The optional retained-policy fixture receives the same
complete-byte and executable-mapping checks. Both clock entries remain under
their separate inspector. Default artifacts contain no selected entry.

The inspector compares complete native text against section bytes and the actual
R-X PT_LOAD mapping. Seventeen exact refusals cover ten missing production
entries, the missing unit-test policy, complete LLM text drift, optional-policy
text drift, aligned executable-mapping drift, two default-profile symbol
injections and an unknown artifact role. Sixteen cases mutate exact bytes in
memory; modified images are never executed. Original ELF files stay unchanged.

## Behavior and retained evidence

The original 1,380-case LLM test body is unchanged. Existing 2,049 transaction
cases, 2,112 receipt-priority comparisons and 1,128 full audit-record comparisons
continue to run. The strict inverse recovers the exact parent main, then the
historical 70,819-byte main with SHA-256
479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d.
The original eleven source-guard test bodies and historical pins remain unchanged.

- [report.json](report.json) records scoped results and evidence identities.
- [qualification.json](qualification.json) is the complete original PASS result.
- [profiles.json](profiles.json) retains ten actual build-script observations.
- [entry-role-controls.json](entry-role-controls.json) gives exact mutations,
  expected diagnostics and unchanged actual input identities.
- [evidence.tar.xz](evidence.tar.xz) retains emissions, actual executable files,
  complete commands, CLI outputs, guard tests and runtime job observations.
- [evidence-manifest.json](evidence-manifest.json) identifies every archived file.
- [prequalification-staging.json](prequalification-staging.json) records exactly
  two reviewed current-source Git object pin updates; other corpus fields stay
  unchanged. The staged source gates passed before the full qualifier began.

A post-qualification summary helper initially read an absent `clippy` field and
failed before profile/migration checks started. The actual qualifier had already
passed. Reading its `strict_clippy` field allowed those unchanged checks to finish;
both observations are retained. Parent-publication evidence also preserves the
transport timeouts and effect-unknown wrapper alongside independent GitHub ref
and commit confirmation of parent 861e1fe7.

## Reproduction and remaining work

Follow [the component commands](../../platform/worker_decisions/README.md) using
f33d8da316de8fdf27b504371f1a5310997ff548, the Selfhost compiler with SHA-256
87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54,
Rust/Cargo 1.95.0, the retained lockfile and process-local `umask 077`.
Cargo targets were reused; complete actual artifacts were re-inspected and all
six suites were executed. Only ephemeral test tmp directories are omitted from
the archived evidence trees.

All nine global gates remain OPEN, with no original package retirement accepted.
The next ordinary audit consumer task connects the existing HIA table-token,
cell and numeric fragments to the real 18-column Markdown export while preserving
complete materialization and the original file-write ordering.
