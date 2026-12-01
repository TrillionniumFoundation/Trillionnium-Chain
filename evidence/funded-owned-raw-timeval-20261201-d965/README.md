# Raw caller wait4 integer COST epoch — controlled native consumer

This candidate captures the original caller's single terminal `wait4` rusage
structure and makes the controlled Rust funded consumer reconstruct its integer
CPU relation before `record_costs`. It follows the actual COST-v4 native result
at [6248884](../funded-owned-native-binding-20261201-d965/README.md), whose
complete original CI ZIP and all failures remain unchanged.

**Current status:** real primitive controls and the original Rust build plus
retained readers passed at the source hashes below. The new COST-v5 paid,
model-refusal, cost-refusal and coordinated raw-timeval-refusal cases are fixed
in the CI runner and await a new exact-source supported Ubuntu 22.04 execution.
An older paid result does not qualify these new bytes. No production or
consensus activation is authorized.

## What changes

`scripts/dev_owned_wait4_timeval.py` uses the original caller's libc
`wait4(owned_collector_pid, ..., WNOHANG, ...)`. Its accepted platform is
Linux, glibc, x86_64, little-endian LP64. It records the returned 144 rusage
bytes, original signed-integer timeval fields, requested and returned PIDs,
status, options and the caller's monotonic observation time. It does not start
or discover processes, and it never reconstructs integers from Python float
seconds. The current helper is checked against its fixed reviewed SHA-256
before import; an archived source file is not executed.

The existing single-caller wait, pidfd ownership, collector ECHILD completion,
handoff deadline, source stability, process/log limits and network isolation
remain in force. One caller wait includes CPU of descendants already waited by
the collector. Child rows are not added again. Actual waited-grandchild,
detached adopted-child, concurrent sibling and failure controls exercise the
same ownership path.

The original C compiler independently builds `rusage_layout.c` against the
host's headers and compares all sizes and offsets with the ctypes ABI before
the funded CI execution. This checks the local layout; it does not authenticate
the libc, kernel or operator.

| Binding | Previous active owned epoch | New active raw epoch |
| --- | --- | --- |
| Funded policy / intent / attempt | v1 | v2 |
| Owned profile / intent / measurement | v2 | v3 |
| Circuit and plain admission / delivery | v2 | v3 |
| Bound admission / delivery | v4 / v5 | v6 / v7 |
| COST | v4 | v5 |
| Native guard receipt | v1 | v2 |

Native claim/operation domains are now `dev-circuit-owned-timeval-v1`,
`dev-plain-paired-owned-timeval-v1` and
`dev-bound-paired-owned-timeval-v1`. Admission freezes the ABI and the
eleventh reviewed helper source before reservation. Live dispatch refuses
legacy funded admissions, and a new admission cannot accept COST v1–v4.
Retained old archives keep their explicit read-only readers and original
operation domains. Generic unfunded owned-v2 observations remain separately
readable; they acquire no funded or raw-timeval authority.

## Rust acceptance relation

The existing strict recursive JSON parser, exact member-byte commitments,
eleven compiled source pins, native signed terms and budgets, candidate/
request/source identity, clock/deadline, collector/events/streams and cold
Node/M12 binding checks remain before charging.

The new guard accepts exactly the fixed raw record and ABI fields, decodes four
little-endian signed 64-bit integers from the first 32 rusage bytes and matches
them to the JSON integers. It rejects booleans, floats, negative seconds,
non-normalized microseconds, malformed wire hex and arithmetic overflow. For
user and system time separately it computes

```text
nanoseconds = seconds * 1_000_000_000 + microseconds * 1_000
charged_cpu = user_nanoseconds + system_nanoseconds
```

Checked integer math must equal COST, measurement and funded-attempt counters.
The terminal status must be success, both PIDs must identify the owned
collector, and the original observation must be inside the admitted monotonic
window. The guard returns the reconstructed counter to the actual existing
`record_costs` path. Microsecond timeval resolution represented in nanoseconds
does not establish nanosecond measurement precision.

A native guard receipt can now set
`cpu_math_reconstructed_from_supplied_wait4_bytes=true` and
`charged_cpu_independently_reconstructed=true`. Its scope is exactly
`exact integer relation to supplied single caller wait4 rusage bytes`.
`raw_wait4_provenance_authenticated=false` and
`execution_authenticated=false` remain explicit. The guard still lives in
the controlled native integration consumer under `tests/`; it is not a new
public consensus rule or a general M12 acceptance policy.

## Fixed native cases

The unchanged original authored Circuit archive, producer
`e088eb8cded407557b7b22abbe4f7fabe72ef4a4`, tiny GPT-2/LoRA model,
frozen request, original package versions, Rust 1.95.0 test profile,
`/usr/bin/unshare -Urn`, reservation and all budgets are retained.

1. **Paid / NoGain:** execute the genuine restored evaluator, validate the raw
   integer relation, record costs, complete settlement and reopen Node/M12.
   Development payment remains 2,000 units; consumer-use, learning bonus and
   chainwork remain false/false/zero.
2. **Signed model mismatch:** genuinely reserve for the different signed model,
   refuse before owned dispatch and cold-reopen the unchanged reservation.
   All 2,000 units remain reserved; this is not a refund.
3. **Original cost mismatch:** after successful real evaluation, increase only
   COST CPU by 1 ns and rehash DELIVERY. Refuse before native costs.
4. **Coordinated raw-timeval mismatch:** after successful real evaluation,
   increase COST, measurement and funded-attempt CPU by 1,000 ns; rehash
   measurement into attempt, attempt into COST and COST into DELIVERY. Preserve
   the complete original caller wait4 value and bytes. All higher-level
   counters and hashes agree, but Rust must refuse
   `OWNED_COST_RAW_TIMEVAL_CPU` before charging. Cold Node/M12 must preserve
   all 2,000 reserved units without output, costs, payment or refund.

The declarations are in [FROZEN_CASES.json](FROZEN_CASES.json) and the original
native runner. They are not model-training efficacy experiments.

## Actual observations before new paid CI

| Observation | Actual result and source boundary |
| --- | --- |
| rog source controls | Job `1a22f7d122f-4d5a-3e8`: 27 owned controls pass, plus seven non-dispatch funded/admission/archive controls pass. Includes the complete original f311 COST-v4 ZIP readback and refusal of live reuse. |
| Initial native build | Job `1a22f8415cf-4d5a-403`: original Rust build succeeds in 218,010,070,363 ns; four new guard controls pass. Two retained Circuit/plain readers fail because the fresh operation domain was incorrectly reused for their old archived claims. Historical-A and schema controls pass. Overall exit 1 is preserved. |
| Corrected native build | Job `1a22f9a8f71-4d5a-43f`: only `reobserve` selects the explicitly matched old archive domain; live domains stay fresh. Original-profile incremental build succeeds in 3,880,388,706 ns. Four guard controls and all four retained-reader/schema controls pass. |
| C header ABI | Actual system GCC compilation and probe pass; 144-byte rusage, 16-byte timeval, LP64 offsets match. rog Python 3.14/glibc 2.43 are recorded, not substituted for the future CI runtime. |
| Python compatibility | Seven other development modules run 89 controls on Python 3.12.14. First run has two old epoch/error-message expectations; both failures are preserved. Update only those expectations to the explicit epoch rejection and new artifact-bound v7. Second run: 89/89 pass. Production sources do not change for this correction. |

The corrected native source hashes are:

- caller: `ceed2c45962ecb7d8b271cd778d2f9143eb31b0aac5fbf602048900fbd1a6069`;
- guard: `03788c88c86200f1dbb04594e44a74ce422060d208a45b75f98e8fc110b9580e`;
- raw helper: `79996cac255461c3b51ccc07397b8cbf16259f250097a04f07c20e6f01d64998`;
- corrected test ELF: 276,111,904 bytes,
  `506d0ceece45ade8d5707f1fed7cdaf8828de71306a9c7d053b6f54852e3356c`.

Before reusing this task's private target cache, the initial 276,108,024-byte
ELF, SHA-256
`b39c11ecd501e913fd8f019001c432edd43fcf2048ef2aacb4b560bf07e54f54`,
was copied and verified at the recorded private host path. The two large ELF
files are not embedded in this repository; their identities, original commands,
source pins, full test logs, failed caller source and retention record are.

The v2 launch initially had two MCP timeouts. The final same-key reconciliation
returns `reused=true`, `retried_launch=false`, succeeded/exit 0 and complete,
durable output. Earlier UNKNOWN observations and unsuccessful bounded inventory
lookups remain separate records. There was no new-key duplicate build.

## Source correspondence and remaining blockers

A full Git-object comparison of the map's declared 2,647 paths at base
14997643 found one stale existing replacement: the native test root still
mapped blob `3993823ae2632b3a5cbd654fd26ef7cbada29ce1`, while its real
guard-module-bearing root is
`69a00080746722f5e0b69149f3c2beddfb4c1a6d`.
This candidate corrects that existing entry and rebinds the updated sole plan.
The 2,613 frozen pins, 34 reviewed additions, 2,647 union paths and HOLD flags
are unchanged. Metadata comparison is not a full source or required-CI PASS.

Remaining boundaries include the new epoch's real supported paid/refusal CI;
malicious-host or kernel measurement provenance; executable/dependency startup
closure (payload `-I -B` still admits installed site/.pth startup);
authentication of actual model execution and external user identity; full
training/acquisition/verification/retention cost; independent consumer benefit;
and integration of any qualified family into production payment/consensus.
A structurally consistent CPU record proves none of these.
