# Shared disposable-process CPU ceiling v1

This small extraction makes the original packet observer's kernel primitive
available to another explicit native child. It does not activate a new worker,
change an existing packet budget, create a cost meter or settle a task.

The source parent is the local target candidate
e40ea8da9fd1ee83d8c886fdbbd2ad6f4433e16d.
The original implementation is
`trillionnium/crates/trnm-pon-node/src/packet_observer_cli.rs`
at blob 4ee03e9a0be1e008d46d1073349b9803e4c89ffd.

## Actual kernel boundary

`process_cpu_ceiling::install_absolute_process_cpu_ceiling` must be
called inside a disposable process before reading or computing workload inputs.
It accepts the original 1..=30-second domain, retains the minimum of the requested
value and inherited soft/hard values, disables core dumps, sets both CPU limits
to the same absolute value, reads them back and refuses an already exhausted
process CPU clock. It never adds an allowance to current usage.

The returned InstalledProcessCpuCeiling has a private constructor and reports
only the observed second count. It is not a deserializable owner token or a
current permission. A failure after a kernel mutation does not undo that
mutation or prove that no input was previously consumed.

The packet CLI remains the caller of this shared primitive. Its original
PACKET_OBSERVATION_CPU_BUDGET, UNAVAILABLE and UNSUPPORTED error meanings are
preserved through a typed mapping. Its maximum, wall/output supervisor,
inherited-limit semantics, ordinary behavior and real process-kill tests remain
unchanged. No production path invokes the primitive merely by importing it.

## Scope and limits

Linux documents RLIMIT_CPU in seconds, with SIGKILL at its hard limit. Resource
limits are shared by threads in one process; fork/exec inheritance does not
create a cumulative multi-process task allowance. See the
[Linux resource-limit manual](https://man7.org/linux/man-pages/man2/getrlimit.2.html).

The primitive is therefore a kernel process envelope. It is not a nanosecond
precision contract limit, cgroup-wide consumption budget, retry quota, full
physical-cost meter, GPU meter or remote execution attestation. A caller must
still own and reap the child, retain actual failure/unknown outcomes, and
supply its own wall/output boundaries. An observed SIGKILL alone does not prove
whether a CPU limit, OOM or another actor caused termination.

The retained packet tests exercise actual four-thread CPU exhaustion, wall
cancellation and output refusal. The new narrow regression checks invalid
public-domain values without changing the harness limits, plus an explicitly
invoked child that inherits a one-second hard limit and cannot renew it with
two 30-second requests. Those checks do not establish current data authority,
independent utility or payment.

[The prior target boundary](HEPTA_HEAD_LOCAL_TARGET_ONCE_V1.md) remains unchanged:
that target's original in-process worker still has only a declared CPU term
until a separate owned worker is actually connected.
