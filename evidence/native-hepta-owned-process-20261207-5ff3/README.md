# Owned native dense-head process: actual Linux observation

Exact source `d08a0621a43e21827c1318187256b970b4975525`
(tree `3e4ef57df476b38d4979a42d80dd81171eb67efa`) executed the original
historical Hepta gen2/gen3 payload pair in a real owned native process on Linux
x86_64, Rust 1.95.0. A fixed pre-exec program installed and read back the kernel
CPU ceiling before native execution. The original collector and raw wait4
owner supplied actual terminal and CPU observations.

This closes the candidate's local physical execution and measurement seam.
It does not connect Stage 4 Node/M12, authenticate current Evaluation permission,
establish independent utility or authorize any payment.

## Exact source and runnable interface

[Source identity](COMMIT_IDENTITY.json), [ELF identity](ELF_IDENTITY.json) and the
[production diff](production.diff) bind this observation to the frozen source
and actually built non-test executable. The three original owner files, native
codec, panel predictor, Stage 4 target and Cargo manifests/lock are unchanged.

The closed request contains only a retained native executable path/hash,
CPU seconds, wall nanoseconds and four pinned inputs: label-free worker request,
pair contract, parent artifact and candidate artifact. A fixed repository
pre-exec program runs under the pinned interpreter with isolated startup flags;
the request cannot provide a command, launcher code, labels or authorization
fields. Input preparation is bounded and precedes measurement; it is not billed
as measured child CPU.

The native example installs the shared kernel primitive before opening its
workload files, calls the existing exact Q24 predictor and emits historical
output. It never parses independent labels. Neither its JSON nor a cold archive
can construct the grader's private fresh PanelPrediction.

The [complete interface and trust boundary](../../docs/development/HEPTA_HEAD_OWNED_PROCESS_V1.md)
describe invocation, limits, local assumptions and remaining integration work.

## Actual native and negative-control execution

The [original harness](harnesses/owned_experiment.py),
[per-command receipts](owned-attempt-01/receipts.json),
[summary](owned-attempt-01/SUMMARY.json) and complete job files are retained.
All 13 commands produced their expected outcomes: 12 adapter CLI calls and
one actual standalone control-program compilation. Five adapter calls launched
owned workers: two successful native evaluations, one native invariant refusal,
and two noncooperative busy-program terminations.

| Observation | Actual outcome |
| --- | --- |
| Original historical gen2/gen3 pair | Native output matches the prior retained predictor output exactly |
| Normal owned CPU | 74,929,000 ns |
| Normal owned wall interval | 123,380,677 ns |
| Pre-exec and native PID | Same observed PID 2136614 |
| CPU clock before exec / before native input | 19,869,642 / 21,364,394 ns |
| Requested/installed normal CPU ceiling | 1 / 1 kernel seconds |
| Noncooperative control, 1-second ceiling | Root exit -9; owned CPU 1,053,212,000 ns; collector cause null |
| Noncooperative control, 2-second ceiling | Root exit -9; owned CPU 2,078,247,000 ns; collector cause null |
| Inherited hard ceiling 2, requested 30 | Pre-exec and native both retain 2 seconds |
| Properly rebound artifact with invalid head digest | Actual native HEAD_PARAMETER_DIGEST refusal, positive measured CPU, no native output |
| Reusing the same job directory | Refused, no new launch, original files unchanged |
| Added label field with recomputed request hash | Refused before job creation |
| Cold inspect and copied-history positive control | Historical command_success remains false |
| Integer CPU replaced by an equal float in history | Refused |
| Altered pre-exec kernel receipt | Refused |
| Historical final_use_authorized set true | Refused |

The noncooperative program is a real compiled bounded-memory busy loop. Its
source and executable identity are retained; its binary is retained only on
the execution host, not copied into this evidence tree. It does not install a
limit itself. The fixed pre-exec program installs the ceiling, then fd-execs
the sealed ELF in the same PID. This demonstrates the intended local kernel
envelope against that known control. A generic SIGKILL still does not identify
CPU, OOM or an external actor by itself. The collector did not issue a wall
cancellation in these two observed control runs.

Normal historical inputs are the exact previously published native payloads:
parent SHA256 10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50,
candidate SHA256 0ad7061e67085f0ae212ecd01f6bd832c1be08a3a5132fe39f733efadbdfdf63.
The original grants have expired and ancestors were withdrawn. Their known
authored training/retention rows are not independent future data. This experiment
does not reopen or replace those owners.

## Kernel ceiling and observed costs are distinct

The fixed program refuses CAP_SYS_RESOURCE in effective, permitted, inheritable
and ambient sets, installs/readbacks no_new_privs, disables core dumps and sets
equal absolute soft/hard RLIMIT_CPU at the minimum requested/inherited value.
It verifies ordinary executable permissions and refuses a noexec source mount,
then hashes stable ELF bytes, copies them into a sealed executable memfd,
verifies the seals and fd-execs without forking a new CPU allowance.

The original kernel limit is in seconds and is per process. Its behavior is
documented by the [Linux resource-limit manual](https://man7.org/linux/man-pages/man2/getrlimit.2.html).
The same-process native clock follows the launcher's cumulative clock.
The native worker's second guard cannot renew a tighter inherited hard limit.

The raw wait4 observation includes the collector and descendants it actually
reaped. It excludes adapter preparation, caller postprocessing, GPU and unrelated
work. The [wait4 manual](https://man7.org/linux/man-pages/man2/wait4.2.html)
describes the underlying child-resource interface. The observed 1.053/2.078
billion ns owner totals include collector overhead and are not a claim that the
whole task stayed below a 1/2-billion ns contract limit.

There is no aggregate task-tree, retry or nanosecond TSC1 cap. A generic hostile
ELF could fork other processes; this local profile does not claim a combined
CPU allowance for them. The fixed dense worker does not dispatch children.
Original owner cpu_budget_enforced and all cost completeness/authority flags
remain false. A future whole-task resource owner is still required for billing.

The pre-exec ELF bytes are sealed. The Python standard library, native dynamic
dependencies, kernel and administrator are outside cryptographic attestation.
[no_new_privs](https://docs.kernel.org/userspace-api/no_new_privs.html) prevents
privilege gains through exec; it is not a filesystem/network sandbox.
The [memfd manual](https://man7.org/linux/man-pages/man2/memfd_create.2.html)
describes the sealing mechanism. No unavailable-policy fallback is accepted.

## Verification and remaining boundaries

The [Python admission log](native-attempt-01/python-admission.log) records
7 passing tests. The [native example log](native-attempt-01/native-tests.log)
records 20 passing tests, including 18 retained codec/grading tests and two
new argument/path-I/O controls. [Scoped strict Clippy](native-attempt-01/strict-clippy.log)
passed with warnings denied. The actual non-test ELF was built separately and
its compiler-artifact record is retained.

Source inventory, 2,650-path source correspondence, 18 negative source controls,
formatting, diff and complete locked Cargo graph checks passed. The full
135-node resolve and 26 workspace members equal the retained parent graph
exactly; no dependency or lockfile changed. Source correspondence still reports
HOLD and source_revision_bound false. These checks are not release qualification.

No compiler/test/experiment failure occurred in this candidate. A later
read-only directory listing returned an SSH connection error after the actual
experiment had completed; the original observation is retained separately.
It is not rewritten as an execution or source failure. The initial candidate
file remains the original execution-pending checkpoint; this RESULT and its
raw evidence record the subsequently observed outcomes.

The filesystem's existing-job refusal is not the Stage 4 durable target and
does not withstand job-directory rollback. The next connection must preserve
Intent/Running before owner launch and must not deserialize historical output
into a fresh prediction. Current Hepta Evaluation purpose, an independent
panel/label owner, authenticated future arrival and exposure, complete physical
cost, FinalUse, adoption, native delivery, once-only settlement and useful-work
rewards remain open. Every invocation here kept those authority flags false.
