# Local owned native-head process v1

This candidate composes the existing fixed process collector and raw wait4 owner
with a fixed pre-exec program and the original native dense-head predictor.
It produces historical numerical output and bounded local resource observations.
It does not open Node/M12, a Hepta Evaluation-purpose owner, independent labels,
FinalUse, adoption or any payment path.

## Exact callable contract

The request schema is trnm-hepta-head-owned-request-v1. Its only fields are
schema, cpu_ceiling_seconds, wall_limit_ns, native_executable and inputs.
native_executable contains an absolute path and a retained SHA256. inputs has
exactly worker, pair, parent and candidate; each contains a path and SHA256.
The complete request must match the independently retained request byte hash
and canonical sorted JSON. Booleans/floats cannot alias integer limits.
No caller command, launcher code, label, authorization or success field is
accepted.

Admission reads bounded pinned source bytes and checks the closed no-label
shapes of the existing worker/pair/artifact family. It does not claim independent
mathematical verification or source permission. Those bytes are copied into a
fresh private job directory. Numerical/canonical artifact invariants still
run in the original Rust native codec and label-free predictor.

The entry is:

```text
python3 scripts/dev_hepta_head_owned.py run \
  --request REQUEST.json --request-sha256 SHA256 --out NEW_ABSOLUTE_JOB
```

The native executable is the exact built hepta_head_process example. It accepts
only CPU_SECONDS, WORKER_REQUEST, SHA256, PAIR, PARENT and CANDIDATE arguments.
It calls the shared kernel primitive before opening any workload file, computes
the original predictor once and serializes an opaque result as historical data.
There is no Deserialize-to-fresh-prediction transport.

## Owner-controlled pre-exec envelope

A caller-supplied executable hash is not evidence that the executable honestly
sets its own limit. The actual owned command therefore first runs a fixed
repository program under the pinned Python interpreter with -I -S -B. The
request cannot replace that program or its argv shape.

Before native exec, that program:

1. Refuses an effective/permitted/inheritable/ambient CAP_SYS_RESOURCE and
   installs/readbacks no_new_privs.
2. Installs equal absolute CPU soft/hard limits at the minimum of the requested
   and inherited values, disables core dumps, reads the limits back, and refuses
   a process whose cumulative CPU is already exhausted.
3. Opens the selected ordinary executable without following its final symlink,
   checks actual executable access and refuses a noexec source filesystem or
   setuid/setgid file, verifies bounded stable ELF bytes against the retained pin,
   and copies those bytes into a write/grow/shrink/seal-sealed memfd.
4. Checks the sealed bytes, records actual limits/CPU clock/PID, then fd-execs
   the native worker in the **same process**. It does not fork a new allowance.

The kernel policy must actually allow executable memfd creation and fd exec;
there is no path-exec, noexec-policy override or successful platform fallback.
The fixed Rust worker installs the same shared primitive again and cannot
renew the inherited hard ceiling. Its actual pre-input CPU clock and PID must
match the same-process order recorded by the fixed launcher.

This is local source-and-kernel execution, not a remote attestation. The ELF
bytes are sealed, but the Python startup/standard library, native dynamic
dependency closure, kernel and administrator are not cryptographically
authenticated. no_new_privs prevents privilege gains through exec; it is not
a filesystem/network sandbox or a proof against a hostile same-UID ptracer.

The underlying behavior is documented by the
[Linux resource-limit manual](https://man7.org/linux/man-pages/man2/getrlimit.2.html),
[no_new_privs kernel documentation](https://docs.kernel.org/userspace-api/no_new_privs.html)
and [memfd manual](https://man7.org/linux/man-pages/man2/memfd_create.2.html).

## Original measurement owner stays intact

The following reviewed files are unchanged:

| Owner component | Exact SHA256 |
| --- | --- |
| dev_owned_evaluation.py | 280e4d127f2168ca085e540ebc95f608fc35768d09df463f921303393c775d81 |
| w1_owned_process_collector_v1.py | 781dcb4a9c9807652a278f74464e521fc85546ed4c6c9549ceab54bbe414ddaf |
| dev_owned_wait4_timeval.py | 79996cac255461c3b51ccc07397b8cbf16259f250097a04f07c20e6f01d64998 |

The original collector owns its forked root and adopted wait domain, binds PID
birth identity with pidfds, retains its original wall deadline, and preserves
actual terminal status and unknown cleanup. The actual caller wait4 stores raw
integer timeval bytes for that owned collector. No process-global CPU delta is
used. Raw CPU may remain unknown; failure never becomes a fabricated zero cost.

[wait4](https://man7.org/linux/man-pages/man2/wait4.2.html) returns child resource
usage. In this exact owner profile the recorded CPU covers the collector and
descendants it reaped. It excludes adapter admission/copy preparation, caller
postprocessing, GPU and unrelated work. Shared cgroup counters are not added
to that measurement. The unchanged owner still reports its original authority,
cost completeness and CPU-budget qualifications as false.

The actual pre-exec hard ceiling covers the launcher and native code in one
process, in kernel RLIMIT_CPU seconds. It does not cap the collector's CPU, a
whole descendant tree, all retries or the original nanosecond TSC1 allowance.
A noncooperative program can fork separate processes; this profile does not
claim an aggregate CPU allowance for those processes. The fixed dense worker
has no child-process dispatch path. A future whole-task resource owner remains
necessary before chargeable service completion.

## Failures and cold history

An existing job path is never a new invocation. Once preparation creates that
private directory, later failure does not automatically retry. This ordinary
filesystem rule is not the Stage 4 durable target fence, global deduplication
or a defense against job-directory rollback or administrator replacement.

A known failed execution retains its measured terminal outcome, including a
SIGKILL. A termination alone is not attributed to CPU, OOM or an external actor.
The separate noncooperative busy-program negative control can test enforcement
under the known experimental conditions without inserting a successful stub.

A completed command with invalid output becomes OUTPUT_REFUSED. A completed
snapshot with a late live handoff becomes HANDOFF_REFUSED. Ambiguous launch,
owner loss or cleanup remains UNKNOWN. No failed or historical branch returns
an opaque fresh PanelPrediction.

```text
python3 scripts/dev_hepta_head_owned.py inspect \
  --request-sha256 SHA256 --out RETAINED_JOB
```

The inspect path takes no supplied terminal code or completion clock. It reruns
the original retained-byte checks and returns historical readback with
command_success false. Original current-call success fields are not reused
as a new execution, authorization or payment capability.

## Integration still required

The [Stage 4 local target](HEPTA_HEAD_LOCAL_TARGET_ONCE_V1.md) is unchanged and
still uses its in-process worker. This new owned component must not be spliced
into its fresh prediction result through JSON deserialization. A later typed
connection needs the target Intent/Running fence to precede actual owner launch,
a bound live owner result and fresh label-grader use before any completion.

The original current Hepta Evaluation-purpose lease, independent panel and
label owners, authenticated future arrival, complete exposure, physical
whole-task cost/limit, FinalUse, native delivery and once-only settlement are
still missing. Historical producer artifacts whose grants expired or ancestors
were withdrawn cannot supply those current permissions. Real numerical output
and a measured kernel-limited process are not a useful-work reward proof.
