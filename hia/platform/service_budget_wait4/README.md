# Finite native exact-child wait4 observation

This is a Linux x86-64 measurement prerequisite, not service acceptance. The
pinned self-hosted compiler emits two scalar HIA exports: classify the actual
raw outcome of a positive, exact child wait, then convert a valid signed
seconds/microseconds pair to checked integer microseconds. A non-terminal
return never supplies usage. Terminal ownership and usable usage are separate:
a bad usage word cannot undo a successful exact terminal wait or authorize a
new wait, additional credit or a refund.

The local qualifier compiles the **unchanged** pinned
[`trnm_controller_wait4`](../../../scripts/llm_runtime_kernel_spawn.c) in a
private test binary. A transparent linker observer always calls the real
`wait4` in the same process and passes exactly that kernel status and rusage to
HIA. The original alone controls its existing pidfd poll, deadline and reap.
The test starts dedicated real children held on a pipe until a true WNOHANG
pending result occurs. It checks exit 0, 7 and 255, SIGTERM and SIGKILL, exact
original-versus-HIA user/system microseconds for each same-event terminal
receipt, ECHILD after reap, and ECHILD on an actual non-child positive PID.
The private C link is qualification scaffolding; it is not a production HIA
process owner. No fixture fabricates a syscall result or a rusage field.

This observes per-child terminal rusage, not the cumulative
[`children_usage`](../../../trillionnium/crates/trnm-pon-node/tests/support/multiprocess_support.rs)
`RUSAGE_CHILDREN` sample, cgroup aggregate counters, live RSS, or paid thread
CPU. Those measurements are not interchangeable. Evidence here does not
exercise an independent ptrace trace, an unavailable/overflow kernel rusage
event, deadline or cleanup faults, the public ingress path, or production.

The original fixed-parent `/sys/fs/cgroup/trnmponpublic.slice` and acceptance
contract remain unchanged: 0.25 CPU, 2 GiB memory, zero swap, 256 PIDs, the
original four-second window and 16 pressure workers. The genuine hosted
[original reader](../../../scripts/ci/run_from_zero_native.py) and
[fresh reader](../../../scripts/ci/run_w1_fresh_service_v1.py) still require the
honest baseline and the pressure phase, actual signed independent client
confirmation inside the same window, exact native-state/accounting and the
original Host/placement evidence. The distinct 30-second original campaign is
not a substitute for those outcomes. This local pipe-only diagnostic neither
creates a fixed parent nor starts an AF_UNIX listener.

Run `python3 -B -m hia.platform.service_budget_wait4.test_observe <pinned-Hepta>
<pinned-native-compiler>` for three separate real process owners, or replace
`test_observe` with `qualify` and add a new outside-checkout output path to
retain the original-source pin, actual compiled object, raw observations and
explicit non-acceptance receipt.
