# Ordinary native retained-panel controller to V3 evidence ledger

Date: 2027-01-02. Scope: ordinary local ML evaluation, process ownership, input binding,
cost accounting and durable statistical bookkeeping.

## Observed result

The real `hepta_head_owned_target` example now reaches the existing
`StratifiedEvidenceLedger` through `NativePanelJoin`. The standalone qualification
completed eight functional scenarios with seven owned worker attempts. Its durable
job exited 0 after 383.489656687 seconds, with complete retained output and no stderr.
Both the tested Python source bytes and the pinned ELF remained unchanged.

This result establishes the tested local interoperability and refusal behavior.
It does not establish model improvement on independent user tasks. The four
source/category cells contain one completed cluster each, below the unchanged
minimum of 20. The ledger reports `all_strata_crossed=false`, no first crossing,
and no authority to adopt a model, settle payment or activate production.
See [the original result](qualification002.results.json),
[the process receipt](qualification002.process.json) and
[the compact summary](qualification-summary.json).

## Change and contract

The controller previously exposed the older fixed/mixture joins while the
source-by-category V3 ledger existed as a separate ordinary statistical component.
The new opt-in V3 path uses the original `StratifiedTerms` and
`StratifiedEvidenceLedger`; it adds no replacement statistical gate. V1 and V2
remain the defaults of their original entry points.

The V3 allocation is an explicit separate declaration bound to the exact backend
`trnm-conditional-source-category-net-usefulness-v3` and canonical local namespace.
It does not borrow V2 alpha. Owner-scope and allocation digests are local declarations,
not authenticated identities or a globally exclusive grant. The returned
allocation-authenticity and global-owner flags remain false.

Before dispatch, enrollment freezes the complete source/category Cartesian roster,
the selected cell, the current cluster's ordered member list, original source pins
and original cost terms. Reopen checks bind the enrollment, manifest and SQLite
stratum assignment. This contract permits prospective cluster-by-cluster admission;
it does not require knowledge of every future cluster at the start of a trial.
The four-cell experiment additionally writes all four member/cluster plans into
its campaign intent before exposing the first result. That is experiment discipline,
not an extra universal controller promise.

The controller retains the original native command/measurement path. Execution
intent is consumed before running work. A crash after execution, changed input,
missing cost information or a violated cost envelope leaves the original evidence
pending and the candidate allocation consumed. Historical reopen does not dispatch
again or refund that risk.

The statistics module changes only the handling of a rejected SQLite constructor:
the connection is closed before the original exception is raised. The existing
mixture test also closes its fixture connection. No threshold, wealth update,
namespace budget rule, cost definition or stopping rule was weakened.

## Actual execution matrix

| Scenario | Owned worker attempts | Observed result |
| --- | ---: | --- |
| `four-cells` | 4 | Same original trial and one candidate allocation; each cell receives one cluster; cold completion replay dispatches nothing |
| `wrong-cell` | 0 | Unregistered cell is refused before run creation or candidate allocation |
| `allocation-binding` | 0 | Wrong backend with the correct target namespace, and a declaration reused at another namespace, are separately refused |
| `retained-result-only` | 0 | A deliberately supplied success-looking record cannot advance evidence |
| `after-execute` | 1 | Original exit-77 boundary leaves pending evidence; cold reopen preserves the consumed intent |
| `changed-input` | 0 | Input drift after enrollment remains unresolved and consumed |
| `missing-cost` | 1 | Real native completion without the complete cost envelope cannot advance evidence |
| `cost-upper` | 1 | A prospective zero external upper bound is contradicted by positive observed CPU and remains unresolved |

“Owned worker attempts” counts the process-owner worker executions. Native
`prepare`, `panel-prepare` and `panel-status` are additional ELF invocations;
the table does not count every native subprocess.

Every executed worker is tied to the actual ELF through the dispatch binding,
live observation, owned request and kernel pre-exec observation. The qualification
also checks matching native PID, successful collector/root return codes, reaped
wait domain and positive measured owned CPU. The original evidence hashes appear
in the full result. These are observations under the existing trusted local-host
contract; they are not remote-host attestation.

The four-cell namespace budget is 1/40, and the first candidate consumes 1/80
under the unchanged allocation schedule. The JSON rational representation uses
signed hexadecimal numerators and denominators: `["1","28"]` means 1/40,
and `["1","50"]` means 1/80. The minimum is 20 clusters per cell, the trial
maximum is 128, cost weight is 1/1000, cost cap is 1000 and net margin is zero.
The ordinary positive control declares [0,100] CPU seconds for each arm's complete
cost envelope. That external upper bound is an assumption, not an authenticated
meter. The negative cost control alone deliberately declares a zero candidate
upper bound. Original native setup-call and controller-call limits remain 45 and
200 seconds respectively.

## Current inputs and preserved failed attempt

The first eight-case attempt failed during construction: the historical helper
expected an absent retired fixture directory. No native preparation or owned
worker was reached. The failure was retained as
[qualification001.failed.results.json](qualification001.failed.results.json) and
[qualification001.failed.process.json](qualification001.failed.process.json).

The repair is confined to the new driver. `OrdinaryNativePanel` does not inherit
from the historical `Campaign`; it explicitly borrows only `prepare`, `call`,
`record` and `attempts`. The old constructor, input builder and other historical
entry points are unchanged and uncalled. Retired files are not restored.

The input builder reads the three pinned current authored
`hepta-cell-head-fresh-current-v1/unsigned-*.json` inputs. Both head artifacts,
their generations, encoder, action order and ordered binding remain byte-for-byte
unchanged. Only the pair's two input rows are authored here:

- Future row: `[16777216, 0, 0, 0, 0]`.
- Retention row: `[0, 0, 0, 0, 0]`.

Under the unchanged Q24 arithmetic, the first row selects action A for the parent
and action B for the candidate; the second selects B for both. The declared
synthetic label is B for both rows. Exact values, unchanged auxiliary parameters,
canonical field order and cross-file input/context fingerprints are checked by
four new unit tests. No expected numerical result file is loaded or passed into
the native worker. Labels and source/category names are intentionally synthetic;
they prove neither authentic user provenance nor independent future usefulness.
See [the input review](current-input-review001.json),
[the four-test receipt](current-input-unit001.json) and
[its retained stderr](current-input-unit001.stderr.txt).

## Source and binary binding

The base source is commit `403c99e82d97fe160eaedcfb5a496bac3ca16605`,
tree `93a46799ec5e0af7a33edfa8e67cc1e8e941b0cf`, plus the six explicitly
pinned Python files listed in the compact summary. The full base checkout's
42,757 tracked files were checked against the transported Git index, blob OIDs
and per-file SHA256 before applying that overlay.

The exact ordinary build was:

```text
cargo build --locked --manifest-path trillionnium/Cargo.toml
  -p trnm-pon-node --example hepta_head_owned_target
  --profile dev --jobs 2 --message-format=json-render-diagnostics
```

The actual Cargo metadata/compiler artifact binds the package, example name,
source path and non-test dev profile. The build took 57.176717998 seconds.
Its fresh 227,109,616-byte ELF has SHA256
`4e0acf6e64d7a6e40ea48b6f542e16ffcfa241322f28f84f3c168c720869b463`.
The qualification used a private regular-file copy of those exact bytes.
No cached binary was guessed or substituted. The input-only repair did not
change Rust inputs or rebuild the ELF. The original build overlay and the later
qualification overlay are separately retained in
[native-build001.json](native-build001.json) and
[qualification002.precheck.json](qualification002.precheck.json).

The original precheck copied two descriptive build-era fields:
`source.git_status` and `source.overlay_manifest_sha256`. They refer to the
five-source build overlay, not a fresh six-source qualification status/manifest.
The six explicit `overlay_sources` hashes were correctly updated and checked
before dispatch. The [metadata correction](qualification002.precheck-correction003.json)
preserves the original receipt and records the actual six-source Git status,
SHA256 and blob OIDs after qualification. It does not reconstruct an unrecorded
pre-run status. No source, ELF, scenario result or statistical term changed, and
no test was rerun for this correction.

The 57 ordinary controller/ledger tests passed in one ROG run (4.118 seconds),
with ResourceWarning treated as an error and zero such warnings. The four
current-input tests passed in a separate AI395 run (0.002 seconds). These are
two source-pinned observations covering 61 distinct tests; they are not a single
fabricated native test run. See [controller-unit004.json](controller-unit004.json)
and [its full retained output](controller-unit004.stderr.txt).
The separate root source reviews are also retained.

The native qualification is run by
`scripts/qualify_retained_panel_stratified.py`, with explicit absolute repository,
source-commit, binary, independently retained binary-SHA256 and fresh-output
arguments. A new build or attempt needs its own recorded identities and output
directory. The eight scenarios execute sequentially with the original bounds.
The full repository research lane was not used.

## Remaining limits

The observed cold reopen is a local SQLite/manifest check. It does not establish
an exclusive risk owner across machines, database copies, snapshots or namespaces.
Reusing an allocation token at a different local binding is refused, but a new
declaration can still be made by an unauthenticated external party. A digest
matching itself is not an operator credential.

Complete external training, acquisition, routing and evaluation costs are not
authenticated by this experiment. The controller retains the broader measured
pipeline CPU accounting rather than equating a small worker CPU measurement with
the entire pipeline, but the external envelope remains declared.

The work contains no training efficacy experiment, large-model replacement result,
distributed operator independence result, long-duration availability result,
neural-circuit formation result or proof of superiority to backpropagation.
No flag authorizing Evaluation, useful work, model adoption, settlement or
production is issued. This source delivery is a local functional result and
does not claim complete repository release qualification.
