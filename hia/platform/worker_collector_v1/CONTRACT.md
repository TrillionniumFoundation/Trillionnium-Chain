# Live Worker collector continuation

This genuine HIA component selects the next action of the ordinary Worker
collector. Each continuation consumes only the result of the action just
performed. The Worker retains its `Instant`, `Duration`, `Vec`, pipe, child,
process-group and cleanup owners. HIA does not receive a prerecorded collection
round and does not invoke a substitute command executor.

## Borrowed entry

The source exports `f0(readbuf, mutbuf, mutbuf) -> u32`. The static archive renames
that entry to `trnm_worker_collector_step_hia_v1`; it contains one selfhost HIA
object, with no assembler policy or syscall object. Input and output are
disjoint caller-owned byte spans. Scratch is unused.

Input is exactly 88 bytes: eleven little-endian `u64` words in this order:

| Word | Field |
| --- | --- |
| 0 | Eight bytes `WCOLL01\0` |
| 1 | Phase, 0 through 5 |
| 2–3 | Timeout seconds and nanoseconds |
| 4–5 | Elapsed seconds and nanoseconds |
| 6–7 | Stdout and stderr made progress, each 0 or 1 |
| 8–9 | Stdout and stderr still open, each 0 or 1 |
| 10 | Latest wait result: 0, 1, or a negative Linux errno represented as `u64` |

Timeout is positive, nanoseconds are below one billion, and all four Boolean
fields are canonical. The wait result is validated only in phase 3, after the
actual NOWAIT operation; earlier phases cannot use a later wait outcome to
change error precedence. Negative errno values are limited to -4095 through -1.

The output needs at least 16 bytes. Its first two little-endian words are
`action` and `detail`. A longer output's suffix and all scratch bytes remain
unchanged. Invalid input length returns `u32::MAX`; then insufficient output
capacity returns `u32::MAX - 1`; invalid fields return `u32::MAX`. Refusals do
not write output or scratch. Success returns zero.

| Phase | Result just supplied | Next action |
| --- | --- | --- |
| 5 | Initial entry or completed sleep | Request a fresh deadline clock |
| 0 | Fresh deadline clock | Timeout if elapsed ≥ timeout, otherwise drain stdout |
| 1 | Successful stdout drain | Drain stderr |
| 2 | Successful stderr drain | Observe the leader with NOWAIT |
| 3 | Actual wait result | Apply the ordered decisions below |
| 4 | Fresh sleep clock | Sleep for `min(1 ms, timeout.saturating_sub(elapsed))` |

Actions are: 0=request deadline clock, 1=timeout, 2=drain stdout,
3=drain stderr, 4=observe leader, 5=complete, 6=wait error,
7=request sleep clock, 8=sleep. Only wait-error action 6 has a nonzero errno
detail. Sleep action 8 has a nanosecond detail from zero through 1,000,000.
Other actions have detail zero.

Phase 3 first restarts at the deadline clock on EINTR. Other wait errors return
their original positive errno. Successful leader termination completes only
after both pipe owners reached EOF. Otherwise, any stream progress restarts at
the deadline clock. When neither stream progressed, HIA requests a new sleep
clock before computing the bounded sleep duration. Seconds remain full-width
`u64`; the implementation never forms a possibly overflowing total-nanosecond
integer.

The selected `worker-collector-candidate` profile is
`TRNM_WORKER_COLLECTOR_PROFILE=selfhost`. It composes with the separately
selected pipe, waitid, pidfd and group-signal leaves. Drain errors still return
directly from their original host operation, so no later stream or wait action
runs after an error. Original stdout-before-stderr order, eight attempts per
stream, shared 8 MiB budget, append/drop order and post-collection cleanup/reap
are retained by those unchanged owners. The default unselected collector
remains available for original-path comparisons.

## Validation scope

The focused test suite checks the action protocol, refusal atomicity, full-width
duration boundaries, independent live C consumers and both available HIA
emitters. Its C consumer performs only the action requested by HIA and supplies
actual nonblocking pipe and NOWAIT results. These component observations do not
replace the ordinary Worker tests, exact Cargo graph, source-binding checks or
whole-chain acceptance. This component does not admit package retirement or
production activation.
