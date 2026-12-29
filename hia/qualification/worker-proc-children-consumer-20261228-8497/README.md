# Ordinary Worker native child-list selection

The ordinary Linux x86-64 Worker now selects the retained HIA child-list parser
with `worker-proc-children-candidate` and
`TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost`. Native parsing performs UTF-8
validation, integer parsing, ordering and deduplication. The ordinary bounded
reader, task union, NotFound handling, whole-scan numeric retry, deadlines and
pidfd ownership remain at their original call sites. Concrete `Utf8Error` and
`ParseIntError` values remain available through the existing anyhow chain.

## Actual ordinary execution

The unchanged [baseline report](ordinary-qualification.json) is 87,483 bytes,
SHA-256 `5366647449aff04546acb3e9840e803d09da6970c55d60f8b92e34f57d0ec706`.
Its 32 source inputs and two generated outputs retain their original bytes.

| Check | Observed result |
| --- | --- |
| Default Worker complete all-target tests | 447 passed; zero failed, ignored or filtered |
| HIA-selected Worker complete all-target tests | 448 passed; zero failed, ignored or filtered |
| Strict Clippy, default and selected | Both pass with -D warnings |
| Actual live, zombie, reaped and cross-task children | Pass through the ordinary scan |
| Original callable suite | All nine methods re-executed on pocket4 |
| Compiled loader | One acceptance and thirteen expected refusals |
| Cargo feature/profile controls | Four expected refusals |

The archive has 55,030 bytes and SHA-256
`6ac2935e5cd07495d191b5299415db355dc1ca2c754c15a731da3ec067be04a5`.
The selected ordinary executable contains its complete 54,168-byte native text;
the default executable does not. Original Cargo optimization, debug information,
overflow checks and debug assertions are recorded in the actual report.

## Extended compositions and complete combined run

The [rog continuation](extended/session-report.json) retains the original
extended qualifier and an additional complete combined run. Its 87 source
inputs, nineteen publication files and three original Git/Cargo inputs remain
unchanged across execution. All 109 byte/mode identities were independently
compared with the recovered integration checkout.

The [original extended report](extended/official-extended/report.json) records
37 passed command expectations. Default and selected complete suites pass
447 and 448 tests again, with both strict Clippy runs. Child-list selection
composes with identity (34 tests), collector (33), pipe (37), pidfd (40), waitid
(39), group signal (39), and all six existing features (57). Each of those
focused process-module runs retains its 405 filtered tests. Combined strict
Clippy also passes.

The additional [complete combined all-target run](extended/complete-combined-all-targets.stdout.raw)
uses all seven features and no test-name filter: **472 passed, zero failed,
ignored or filtered**, across three Rust summaries in 13.802 seconds. Its
473 named lines include the retained nested fault-child output. Full arguments,
environment, exact anyhow artifacts and tool/source intervals remain in the
session report. The extended session lasts 127.606 seconds.

The rog run explicitly uses `--skip-standalone` and references the unchanged
nine-method original callable execution on pocket4. It does not report another
standalone native execution on rog.

## Original producers, formatting and recovery

The [six-profile refresh](profile-refresh/report.json) preserves all original
producer entrypoints and native archive bytes. Eleven binding/manifest files
change; all six retained archive hex files remain unchanged. Original producer
streams are retained under `profile-refresh-original-producers/`. Initial mode
and Cargo discovery/include refusals remain in the evidence.

The [complete workspace formatting receipt](format/chain-proc-children-consumer-format-849732b02e3e-r3/report.json)
records `cargo fmt --all -- --check`, exit zero, empty stdout/stderr, no automatic
formatting and unchanged sources/tools. Nineteen exact original Git Rust files
complete the workspace's path-module formatting closure; both earlier failed
preparation attempts remain alongside the successful report.

The executor disconnected before staging. [Recovery](recovery-installation.json)
uses the original remote archives with matching complete SHA-256 identities.
All 109 qualified objects and nineteen additional formatting inputs match.
Migration caller registration and its six controls were reconstructed from the
retained finite identity-witness implementation and re-executed independently.
The [27 migration controls](migration-controls.stderr.txt) include both original
identity authority and the exact seven-path child-list caller authority.
The inventory remains 558 kernels, 328 foundations and 1,193 HIA sources.

The new task checkout inherited an owner-only umask. Its tracked files were
restored to exact Git 100644/100755 modes before comparison. The full mode
ledger, 134-path Git hydration manifest and formatting inputs are retained in
`recovery/`. Original execution snapshots remain unchanged.

## Remaining scope

The eighteen-carrier x64 and nine-carrier ARM publishers still require an
explicit provenance successor for the three changed ordinary Worker files.
Their historical contracts remain intact. Physical ARM64, complete Worker
retirement, original package retirement, whole-chain native execution and
production activation remain open. These retained executions bind their actual
source snapshots; public-CI and exact committed-source gates remain separate.
