# Worker transaction transition and audit reputation — 2026-12-22

This increment connects two existing genuine HIA kernels to the ordinary Worker:
the complete transaction attempt decision and all seven audit reputation fields.
The selected x86_64 Linux consumer uses the ten-object Selfhost archive and the
separately bound clock owner. The original Rust declarations and historical
whole-file identities remain the behavior reference.

## Executed acceptance

| Check | Observed result |
| --- | --- |
| Default Worker complete suite | 407 unit + 10 integration tests PASS |
| Selected Worker complete suite | 418 unit + 10 integration tests PASS |
| Full test execution total | 845, across six unfiltered suite executions |
| Original tests removed | 0 |
| Source recovery and mutation guards | 48 PASS |
| Strict Clippy | Both profiles PASS |
| Workspace rustfmt | PASS |
| Actual build-script profile cases | 10 PASS |
| Actual audit CLI | 12 invocations; complete JSONL, Markdown and both indexes identical |
| Migration inventory | PASS; all 26 original packages accounted for, zero retired |

The retry tests retain the previous 2,049 transaction and 1,380 LLM comparisons
and add 2,112 real transaction-loop comparisons covering receipt precedence,
terminal outcomes, exhaustion, signals, errors, zero delay and saturation.
The two audit tests compare 1,128 full records and JSON byte sequences.
The actual CLI fixtures contain 193 mixed records (184 selected), nine excluded
records, and an empty journal, each exported in both formats and both profiles.

The ordinary executable, test-profile executable and unit-test ELF contain the
complete generated HIA instruction regions in read-only executable segments.
The default artifacts contain none of the selected decision/clock symbols.
Qualification verifies source and native artifact identities before and after.

## Retained evidence

- report.json gives the scoped result and links the complete records.
- qualification.json is the original successful qualifier result.
- profiles.json records the ten actual build-script checks.
- evidence.tar.xz preserves all three complete qualification attempts, actual
  executables, all command streams, audit export files, native emissions,
  clock build and profile-check inputs. Only ephemeral test tmp directories
  are omitted. evidence-manifest.json records every retained file identity.
- setup-observations.json preserves six complete original runtime job streams.
- migration.json and its raw command streams retain the current inventory check.

The first full qualifier run is retained as FAIL: every behavioral suite and
Clippy gate passed, but workspace formatting could not resolve a tracked fuzz
test support file absent from the sparse checkout. Restoring that exact HEAD
blob and the other original top-level Rust test sources allowed the unchanged
format gate to run. The second qualifier reran the entire acceptance sequence
and passed. The staged publication gate then identified two stale current-source
Git object pins. Only the reviewed migration registration and audit source pins
were rebound, with every other corpus field unchanged. A third complete
qualifier run passed against that final source state; qualification.json records
this final run. Historical source hashes, tests and acceptance domains were not
weakened.

## Reproduction

Use the environment and commands in ../../platform/worker_decisions/README.md.
The compiler is the pinned Selfhost artifact identified by
87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54,
the toolchain commit is f33d8da316de8fdf27b504371f1a5310997ff548,
and Rust/Cargo 1.95.0 builds the ordinary original and selected Worker.
Run from a complete source checkout with process-local umask 077.
Use new external native/qualification directories, retain the Cargo lockfile,
and bind newly generated native publication to the current source before
qualification. The recorded Cargo command streams identify the actual selected
build script used by check_profiles.

## Remaining whole-chain work

The existing nine global migration gates remain OPEN. This increment accepts
no original Rust package retirement or production activation. Whole-worker,
whole-chain, cross-target and package-retirement requirements remain distinct.
The next ordinary audit consumer gap is the complete 18-column Markdown
renderer: the HIA table/cell/reputation fragments exist, while the active CLI
still assembles its final report in Rust. Its current complete-materialization
and file-write ordering must be preserved during that integration.
