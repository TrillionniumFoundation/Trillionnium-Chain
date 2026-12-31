# Original confirmation process cost diagnostic V1

## Preregistered question and source

This diagnostic asks whether the existing opt-in process clocks reach the actual
original native confirmation process through the fixed hosted-CI controller, and
whether their complete phase envelopes can be read back with the exact source,
binary, report and child-environment bindings.

The preparation base is V17 metadata child
`dff42661ea5b12c2e3dc17c5418c1f2bec6e9e3e`. Execution must use the exact
`pull_request.head.sha` selected by the new workflow, with the existing source
verifier before and after execution. A development overlay or source-only
checkpoint is not an executed metadata child. This specification contains no
native result, prospective source SHA, speedup, statistical significance or
qualification assertion.

The three implementation paths are
[the existing Host controller](../../../../scripts/ci/run_from_zero_host.py),
[its refusal controls](../../../../scripts/ci/test_from_zero_host_ci.py), and
[the diagnostic workflow](../../../../.github/workflows/pon-confirmation-process-cost-diagnostic.yml).
The native Rust implementation and its existing cost reader are unchanged.

## Fixed experiment

Each workflow attempt contains exactly two Ubuntu 24.04 x64 jobs:

| Observation arm | Actual child environment | Campaign |
| --- | --- | --- |
| disabled | `TRNM_CONFIRMATION_PHASE_PROCESS_COST` absent | One complete original five-test campaign |
| enabled | `TRNM_CONFIRMATION_PHASE_PROCESS_COST=1` | One complete original five-test campaign |

Each arm receives its own fresh hosted runner. The original controller refuses a
previously provisioned parent for these campaigns; the diagnostic does not
unprovision, reuse or widen that parent to run another arm. Hardware can differ
between jobs, so these two jobs are not a paired performance experiment.

Both arms execute the existing ordered selector list in
`run_from_zero_native.TESTS`, without a skip flag or replacement executable.
Preparation builds the same source outside the service quota, and the existing
runner retains its original inside-parent build and byte binding. The original
build timeout remains 900 seconds and every original named native child keeps
its 90-second supervisor timeout. The diagnostic job has a finite 45-minute
limit, does not cancel another source's running attempt, and schedules no retry.

Every original confirmation phase retains its four-second traffic window,
seven honest packets, depth-six independent confirmation target, and original
zero-worker baseline or sixteen-worker pressure workload. No native deadline,
packet schedule, request eligibility, CPU reservation, fresh Host check, source
reader, acceptance predicate or failure precedence is relaxed.

The only eligible parent remains `/sys/fs/cgroup/trnmponpublic.slice`, with
the existing checked-in unit and actual kernel checks:

| Resource | Original required value |
| --- | --- |
| `cpu.max` | `25000 100000` |
| `cpu.max.burst` | `0` |
| `memory.max` | `2147483648` |
| `memory.swap.max` | `0` |
| `pids.max` | `256` |

The existing boot, directory identity, ownership, actual calling-thread
membership, privilege and before/after resource fences remain mandatory.
Workstation or ordinary user-service execution is not an equivalent observation.

## Opt-in contract

An absent variable retains the original default environment and receipt shape.
Only the exact string `1` enables the diagnostic. Empty, numeric, boolean,
whitespace, alternate or disabling values are refused rather than silently
recorded as a requested measurement.

The opt-in is limited to the existing original from-zero runner and the existing
fresh-service runner, both of which already invoke the same Rust phase collector.
It does not expand the generic environment allowlist or the exact command
registry. This finite workflow selects only the original five-test runner.

The controller records the requested diagnostic environment, the actual child
records the received environment, and a mismatch refuses the controller result.
The marker grants no Host eligibility or native acceptance. An actual Host
refusal prevents execution, and a nonzero native child exit remains nonzero.

## Frozen measurements and denominator

The existing Rust collector measures `CLOCK_PROCESS_CPUTIME_ID` at exactly these
four boundaries, yielding three adjacent intervals and one whole-phase envelope:

1. Before setup.
2. Before service spawn.
3. After all workers and the service join.
4. After native state and observation readback.

The envelope includes every thread of that test process, including setup,
unsuccessful and retried traffic, independent replay, joined shutdown and
readback. Nested actor, dispatch and Host CPU must not be added to it. The
envelope is not an exact four-second-window cost and is not apportioned among
successful transactions or learning units.

Child processes, cost-record serialization and the final report write are
outside that envelope. Logical retained-file growth is not physical disk I/O,
peak storage, network traffic or energy. All unavailable and reversed clock
observations remain explicit; none becomes a measured zero. This diagnostic
does not establish complete training cost or authorize a useful-work reward.

The readback binds preparation and execution source identities, the retained ELF,
the exact retained report digest, the original four-second phase values, and the
actual opt-in receipt. It reads existing process-cost fields through the existing
strict reader. The report is checked again after the original observation reader
returns, so a changing report cannot be labeled a stable readback.

## Outcomes and failure retention

The disabled arm must retain absence of phase-process-cost fields. The enabled
arm must retain both original phase records, the same native process identity,
and valid process counters at all four boundaries. Missing files, mismatched
source or ELF, dropped environment, changed reports, missing or reversed clocks
and incomplete execution produce an unavailable or failed diagnostic, while
retaining their original material.

Original native test terminals, the original business acceptance result and the
controller exit are retained independently of diagnostic readback. The workflow
does not use `continue-on-error` or replace a failed native gate with a successful
reader exit. Artifact retention and source reverification run after failure.
Skipped, cancelled or unexecuted work is never counted as passing.

Each attempt retains both arms by exact head and attempt identity, including
host context, build receipts, ELF, raw stdout/stderr, complete synthetic native
reports, controller and child receipts, and derived readback. A later attempt
cannot overwrite or substitute for an earlier failure. Existing private user
trajectory evidence is not an input to this synthetic native diagnostic.

All business-acceptance, production-activation, resource-fairness and independent
qualification authorities remain false. There is no predeclared effect-size
threshold, significance test, throughput extrapolation or reward decision.
The historical four-second confirmation and 1800-second history failures remain
unresolved until separately improved implementation satisfies the original
gates with complete new evidence.
