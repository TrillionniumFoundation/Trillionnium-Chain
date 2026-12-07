# Shared disposable-process CPU ceiling: observed result

Exact source `bf263da2b34578fa15e99de1ec7c18427caf3e13`
(tree `19ef13c6ccd36b70eebd51c3dcff2f0cfe9122bd`) passed the
new integration tests and retained packet process controls on Linux x86_64,
Rust 1.95.0. This is an extracted kernel primitive, not a completed dense
execution or payment integration.

## What changed and what was retained

The original private packet observer limit setter became the shared
process_cpu_ceiling module. The packet entry maps the typed error back to its
original BUDGET, UNAVAILABLE and UNSUPPORTED errors. Its original supervisor,
worker/probe code and tests are byte-for-byte unchanged. lib.rs only adds the
module declaration and its scope comment. The public primitive retains the
original 1..=30-second input domain, including refusal of zero, 31 and u64::MAX
before any mutation.

The exact [production diff](production.diff) and [source identity](COMMIT_IDENTITY.json)
are retained. A new reviewed source replacement pins packet_observer_cli.rs;
the original frozen blob, source roster scope and HOLD qualification remain
intact. No dependency, lockfile, packet policy or consensus rule changed.

## Actual execution

[The new integration log](native-attempt-01/new-native.log) records 2 passed,
0 failed, 1 ignored helper. Its parent explicitly launches that helper in a
fresh process. The child starts with a one-second hard limit and confirms that
both 30-second installation requests keep the actual kernel limit at one
second; core dumps remain disabled. Invalid public values leave the parent
test process's original CPU and core limits unchanged.

[The retained packet log](native-attempt-01/retained-packet-native.log) records
4 passed, 0 failed. These include the existing actual four-thread workload
without cooperative checkpoints, original wall cancellation and output-bound
refusal. The shared primitive is executed in those children. A killed child is
still reported as a termination, not automatically attributed to CPU or
converted into a safe-retry/completion statement.

[Scoped strict Clippy](native-attempt-01/strict-clippy.log) passed with warnings
denied for the original binary and new integration target. The source inventory,
strict 2,650-path correspondence, 18 negative source tests, formatting, diff and
complete locked Linux Cargo graph checks also passed. The correspondence status
is still HOLD and source_revision_bound is false. The complete 135-node resolve
and 26 workspace members match the retained parent graph exactly.

No Rust compiler/test failure occurred. The first transport launch returned an
unknown terminal identity. Reading that original identity and the task-owned
directory established that no native-attempt directory had been created before
the guarded replacement launch. Those original transport observations are
retained; the event is not rewritten as a source failure.

## Admitted physical boundary

The primitive uses the kernel's absolute cumulative per-process RLIMIT_CPU,
not current usage plus a new allowance. It reads the installed limit and process
CPU clock back and returns an opaque, non-deserializable descriptive value.
The actual setter can only tighten an inherited smaller limit. It is intended
for an explicitly disposable child, before workload inputs are read.

Linux defines this limit in seconds and shares a process's resource limits
across its threads; fork/exec inheritance does not create a task-tree total.
The [Linux manual](https://man7.org/linux/man-pages/man2/getrlimit.2.html)
documents the underlying behavior. This primitive is not a nanosecond-precision
contract cap, cumulative retry allowance, cgroup consumption budget or physical
billing meter.

The existing Stage 4 target still dispatches its original in-process worker.
This extraction alone does not connect it to the kernel limit or an actual
wait4 meter. The next candidate must connect a fixed owned launcher, install
the limit before native exec and input processing, retain actual terminal
observations and keep the original cost/authority scopes separate.

## Boundaries still open

Current Hepta Evaluation-purpose permission, an independent panel/label owner,
future arrival, complete exposure, total task-tree cost, current FinalUse,
adoption, native delivery/payment and useful-work rewards remain open.
A CPU-envelope test establishes none of those properties.

The [shared primitive contract](../../docs/development/LOCAL_PROCESS_CPU_CEILING_V1.md)
and [prior target boundary](../../docs/development/HEPTA_HEAD_LOCAL_TARGET_ONCE_V1.md)
specify the exact scope. A later root-agent review of Stage 4 is also retained
as a separately dated document; that reviewer read the original sources and
logs but did not independently rerun them.
