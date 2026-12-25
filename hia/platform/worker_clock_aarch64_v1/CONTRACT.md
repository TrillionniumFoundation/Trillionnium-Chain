# Worker full clock: explicit Linux AArch64 direct profile

This profile compiles the existing `hia/src/worker_agent/clock_millis.hepta`
with the pinned direct AArch64 compiler. It does not change that business program,
the original `worker_clock.h` frame, the existing Rust clock bridge, or the
original x86-64 selfhost producer. Direct emission is hosted, not selfhosted.

## Ordinary selection

Select `--features worker-clock-candidate` together with
`TRNM_WORKER_CLOCK_PROFILE=aarch64-direct` on a native
`aarch64-unknown-linux-gnu` host and target. The boundary feature is
`clock-candidate`. A feature without the environment selection uses the original
Rust clock. The new selection cannot be mixed with
`TRNM_WORKER_DECISIONS_PROFILE`; the old decisions/clock ownership stays separate.
Other Worker I/O features remain independently selected by their existing profiles.

The boundary validates the complete current source roster, manifest, archive and
binding before and after staging its two-member archive. All three generated
files must exist before compiling the build script, including unselected builds.
No target fallback or compiler substitution is available.

## Preserved clock contract

The target owner calls libc `clock_gettime(CLOCK_REALTIME)` exactly once. It
preserves libc/vDSO selection and calls `__errno_location` only after an
acquisition failure. There is no retry. The original HIA program owns signed
seconds, pre-epoch zero, nanosecond validity, full-width multiplication and
millisecond conversion; assembly only transfers the original ABI.

The unchanged 64-byte frame publishes magic, phase, returned status, raw seconds,
raw nanoseconds, low/high milliseconds and HIA status in the original order.
Only success publishes a timestamp. OS failures retain the signed low errno
bits and reach the original Rust `Result::unwrap` panic boundary. Null frame
refusal precedes any memory write or clock call. Invalid conversion status is
never converted to a successful zero timestamp.

## Evidence boundary

The producer separately records direct emission and native assembly/archive
construction. Original receipts remain in the evidence; only their output path
is projected to an archive-relative coordinate in installed metadata.
Only standard symbol-table renaming of `f0` to `wnow_millis_hia` is allowed.
Allocated sections, every symbol, relocation and instruction are checked.

Native component qualification must bind both entire objects to the executable
RX mappings and verify the three actual owner calls, including libc PLT/GOT
providers. Default executables must omit both native symbols. Actual full Worker
builds, retained clock and numeric tests, the original 52 paired clock vectors,
real Linux time, format, Clippy and selection refusals are reported separately.
This profile does not claim whole Worker 9/27/36 qualification or a new global
gate closure. Historical x86 profile metadata retains its original source
context and is not relabelled as current ARM evidence.
