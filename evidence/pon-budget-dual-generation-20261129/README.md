# Preserve historical and current-input native budget controls

This change repairs a concrete comparison failure without changing the production
budget implementation or weakening its assertions. It keeps two independently
identified generations of native controls. A historical result cannot qualify
the current dependency graph; a current counterfactual cannot be presented as an
execution of the historical source.

## Original failure

The original hosted jobs on driver
`244aa2d764b18e895d21bffceea033dcd2cde248` passed the full committed-source
inspection but refused all three historical negative subjects at
`IDENTICAL_GROUP_TESTS_LOCK_AND_PROFILE_REQUIRED`. Each stopped before compiling
or starting a native control. Their 43 Python reader controls passed; that is not
native evidence. The original ZIPs and their exact hashes are retained in
[the original observation register](OBSERVED_BLOCKERS.json) and
`original-failures/`.

The first differing shared path was `trillionnium/Cargo.toml`. Its four new test
profile overrides alone do not explain a release-build mismatch: the lockfile
and node manifest also moved from ed25519-dalek 2 to 3, curve25519-dalek 4 to 5,
and other dependency versions. History's retained test names now exercise a real
committed first packet and an unstarted second packet, while the historical V2
test uses the earlier observation generation. Neither ignoring hashes nor
copying a lockfile alone makes these comparisons equivalent. Exact observed
old/current identities are in [the shared input matrix](SHARED_INPUTS_MATRIX.json).

## Two separate comparisons

| Comparison | Subject | Driver inputs | Meaning |
| --- | --- | --- | --- |
| Historical budget V2 | `89fb2269b0dd306fbd32c36f464842c3d7daee2b` | Exact historical graph and original V2 tests | Execute the retained historical defect under its original shared inputs |
| Historical pool V2 | `84e68b4f7a9b2f48f9c47ed05c9a44229d186e30` | Exact historical graph and original pool tests | Execute the retained historical wrapper defect |
| Historical scan | `ae657e262278ae4a058220f66a6a0495721eb9ad` | Exact historical graph and original scan tests | Execute the retained historical row-read fence defect |
| Current-input V3 | Three explicit counterfactual snapshots based on `7b84a9b008bd8f2237b8b1edb086b88cbb14e050` | Current frozen graph and unchanged current tests | Verify current controls detect the reviewed production fault reintroductions |
| Current fixed | Actual workflow event head | Same event head | Preserve the original 21 component controls and 10 integration tests |

All exact commits, trees, changed paths, shared bytes and create-only reference
names are recorded in [the source contracts](SOURCE_CONTRACTS.json). The three
counterfactual snapshots and the historical comparison driver are explicitly
nondeployable. They have no merge pull request. Their references must be created
only after the actual GitHub object bytes and trees match the reviewed contract.

The historical comparison driver starts from the complete original scan tree.
It changes only four paths: the unchanged strict V2 reader from the current
source, its unchanged 43-method suite, the original workflow fixture required by
that suite, and the exact retained pool fixture cleanup from the original pool
subject. Its full historical Cargo graph stays intact. All 16 historical
common/test input pairs match their assigned subjects. The original three
subject commits, trees, tests and V2 outcome validators remain unchanged.

The original four-lane workflow retains those three subjects and its current
fixed lane. Only the three historical lanes select the frozen historical driver.
The real event head, real workflow `GITHUB_SHA`, actual driver and actual subject
are recorded separately together with the raw event. `GITHUB_SHA` is never
replaced. Full source inspection still runs on both independent checkouts before
and after execution.

The new V3 workflow uses the actual event head as its driver and exact
counterfactual commits as subjects. Both generations retain Rust 1.95.0, locked
release builds, fresh external targets, one build worker, the original artifact
and compiler-profile checks, binary identity before and after execution, exact
test names and counts, real process records, original budgets, and the original
cryptographic configuration. A build failure, timeout, arbitrary panic or
unexpected successful counterfactual remains a failure.

## Production fault correspondence

The [historical mapping and review](HISTORICAL_FAULT_MAPPING.md) links every
counterfactual fault to its original production control flow. The complete
minimal patches are retained byte-for-byte in
[the production patch archive](PRODUCTION_PATCHES.tar.xz), with every original
patch digest in [its manifest](PRODUCTION_PATCHES.json). Raw unified-diff blank
context lines contain required space prefixes. The first original whitespace
check treated two such evidence lines as trailing whitespace; that failure is
[retained separately](PREPUBLICATION_FORMAT_OBSERVATION.json). Compressing these
unmodified artifacts preserves the exact patches and the original format guard.

Pool restores the real public wrappers at the original four call sites. Scan
restores the original no-op read-control wrapper and subsequent status read.
History restores the original mistaken assumption that a shared owner means the
node mutex remains held, propagated through the actual Work and execution
continuations. It is explicitly an adaptation to the current held/detached API.
It does not manufacture a held state, a completion marker, CPU time or an error.
All current observation hooks and native completion qualification remain active.

The V3 History reader requires real replay CPU above the original credit bound,
`NativeCommitted`, complete first-packet Work/Execution/Commit, completed CPU
settlement, exact closed-ledger arithmetic, no live reservations, zero refill
checks, an explicit absent refill credit, a distinct second packet whose phases
never started, and the original terminal budget result. It also checks the exact
current assertion at line 259 and the actual named failing process. The original
epoch-close outcome must agree with the final balance. The three original
Continue/Cancel/Expire modes are all required. The old V2 parser is not broadened
to accept this new observation generation.

## Evidence and limits

The 43 original Python controls are byte-identical. Fourteen additional parser
controls check the current observation contract, malformed or missing records,
real completion requirements, ledger and phase consistency, exact failure
location, source generation, and separate event/driver identities. These parser
fixtures are synthetic reader tests and do not count as native executions.

The independent ROG engineering execution uses four fresh native targets and
the exact 1,721 materialized native source files with eight frozen common inputs.
Its original binaries, commands, real PIDs, outputs, hashes and retained failures
are recorded separately. This capsule does not execute the full Git repository
identity gate and does not execute historical V2 subjects. The full hosted
workflows remain necessary for those claims. Native groups still in progress or
failing are not counted as successful.

The three completed current-input negative groups have now executed 16 real
native processes: 13 exact expected failures and three original positive
controls. Pool completed at 01:59:49 UTC, scan at 02:20:19 UTC, and budget at
02:31:53 UTC on 2026-11-29. The fixed group then completed at 02:46:21 UTC:
21 original component controls and all ten original integration tests passed.
The four-group runner exited zero. This is 13 expected failing outcomes and
34 positive tests, rather than 47 natively passing tests.
[The full negative-group archive](NATIVE_NEGATIVE_OBSERVATIONS.tar.xz) contains
113 original command, report and stream files; its
[manifest](NATIVE_NEGATIVE_OBSERVATIONS.json) binds every member. The proposed
strict V3 reader directly re-read all 16 retained processes and accepted each
under its assigned current mode. This added no native execution and used no
synthetic trajectory. [The re-read result](STRICT_ACTUAL_NEGATIVE_READBACK.json)
includes the complete three original History records.
This re-read calls `validate_control` on the retained process and stream bytes;
it does not call the full `run` wrapper or `verify_source`. The actual hosted CI
entry still requires both full Git checkouts and its original before/after source
inspection before reporting a complete assigned comparison.

The [complete four-group archive](NATIVE_ENGINEERING_OBSERVATIONS.tar.xz) and
[its member manifest](NATIVE_ENGINEERING_OBSERVATIONS.json) retain 203 original
files, including all 113 earlier negative-group members unchanged.
[The completed observation receipt](OBSERVED_NATIVE_RESULTS.json) preserves the
separate engineering scope and every binary identity. The fixed integration
process is PID 4055247; its original ten names all passed with zero ignored or
filtered tests, in 5.12 seconds. Its stdout SHA-256 is
`674484af58c4634ba9216eb2c06f5a98b35de9708907a6e85b06109c371b1a12`.

[The final strict re-read](STRICT_ACTUAL_ALL_READBACK.json) checks all 37 actual
library-test processes and the one integration process, compares each group's
1,721 source identities against the current frozen bytes plus only its declared
fault patch, and verifies the unchanged eight shared inputs and before/after
binary records. It reuses the original integration parser. The fixed libtest,
integration and actual CLI hashes are respectively
`d40c42390c4ad22c1eae0a7bf689168911a2cc4c65fc8bcd3925dff7446f7185`,
`79303cd7369269fa8d29defb12bdcae25c249e8086a1cbbdf3dc66557610952d`, and
`7a7f5ec3eb853244c381718d36fc2815eb5f03c3e8c0d328f81c847d121e23c1`.
Historical V2 native execution and the full repository Git gate remain false in
these local records; only their actual hosted jobs can supply those observations.

Those records explicitly contain `first_refill_credited_ns: null`. Their real
Continue/Cancel/Expire processes are 3787580, 3787584 and 3787592. They completed
557, 558 and 557 native replays, consuming 164,539,077; 165,478,016; and
165,526,445 ns of thread CPU against 139,332,405; 140,271,561; and 140,303,110 ns
of projected paid credit. Each exceeds the original 25 ms deficit threshold,
completes the first native Commit, records no refill, and leaves every second
packet phase unstarted. The original test fails at its specified assertion.

[The local validation register](LOCAL_VALIDATION.json) keeps the original 205
source/boundary controls separate from native evidence. All 205 passed. The
2,656-path reader returned `HOLD`; the original 1,767-path inventory check also
passed. A first invocation used the wrong generator directory and exited 2;
that failed command is retained, and only its path was corrected.
[An independent read-only source-map review](INDEPENDENT_SOURCE_MAP_REVIEW.json)
confirmed that only the exact roster and its derived identities changed, while
the existing frozen pins and all qualification fields stayed intact.

The first engineering preparation failure is also retained: one copied source
inventory had an earlier digest. Exactly that file was replaced in the new owned
capsules with the independently verified `7b84` bytes; the original source/cache
was left unchanged. All 1,721 native source files were rechecked before any build.

The current source map binds nine exact CI reader/helper/workflow paths, preserves
all 2,613 frozen pins and 53 replacement paths, and has 43 explicit additions
(2,656 current declared paths). Its status remains `HOLD`. The native source
inventory remains 1,767 paths. Neither the map nor component controls authorize
production activation, FinalUse, rewards, whole-chain security, service deadlines,
useful-work claims or model efficacy.

## Existing CodeQL scheduling prerequisite

[The completed configuration receipt](CODEQL_TASK_BASE_CONFIGURATION.json)
records the separately reviewed scheduling repair at
`2026-11-29T01:45:49.464732+00:00`: only the two exact task base branches received
protection against force pushes and deletion, with administrator enforcement.
The original rules, main reference, task source references and default CodeQL
configuration stayed unchanged. No required check or analysis condition was
relaxed. This receipt explicitly says that a new CodeQL scan was not yet observed
and the CodeQL gate was not closed. Subsequent scan results still need their real
head and pull-request identity checked.
