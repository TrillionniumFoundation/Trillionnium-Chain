# R6 observation v2: external trigger correction

The frozen v1 compatibility cohort failed its complete environment-evidence
gate. Native exit was zero, all three functional and phase observations passed,
and six rows/two final source records were retained. The fd probe made 30 scans
over 3,059,276,507 ns, with no errors. It observed source.sqlite and sidecars on
device 66306 (ext4 259:2), but never observed destination.sqlite. Fixture
preparation in the original first row was 5,912,479,261 ns. The observer creates
the destination only after fixture creation returns and the existing first
preregistration line is emitted. No exact native header-emission timestamp was
recorded. This is missing destination evidence, not an observed device mismatch.

The v1 status remains FAILED_NATIVE_COHORT_PRESERVED. No complete ABBA
invocation was started in v1. Its driver, registration, raw output, resources,
path-probe records and failures remain unchanged.

The separately preregistered v2 correction changes only the parent observation
driver. It waits for the existing first complete preregistered_limits stdout
line. It does not inject a child barrier, change child stdout, edit source,
rebuild the binaries or change any native work allowance. The original 1100 s
outer timer begins at the original native start and is checked during trigger
waiting, fd probing and final waiting; the trigger never restarts that timer.

The trigger polls at 100 ms and reads at most eight unbuffered 64 KiB stdout
prefixes, with an explicit total ceiling of 524,288 bytes. Only that original
control line determines the trigger. The stdout prefix contains the program's
existing diagnostic metadata; SQLite and model/weight payload contents are
never opened. The first-line digest/length, actual prefix reads/bytes, errors,
wait bookends and parent observation timestamp are retained. The parent timestamp
is not represented as the native send timestamp. A missing/invalid trigger
cannot acquire complete status.

After the trigger, the original cooperative 3 s fd sampling window permits at
most 31 scans, at most 128 descriptors per scan, at the original 100 ms interval.
The probe stops successfully only after observing both source and destination
with the preregistered device identity and own TMPDIR. The complete gate still
requires no probe/trigger errors and all observed devices matching. A failure is
retained; no false flag is rewritten to true. The additional bounded stdout
reads and changed probe timing are disclosed external overhead and apply equally
to every v2 invocation.

The source, source-manifest and both binary identities are identical to the
passed R6 gates. Owner lifetimes, 10 ms one-way delay, 10 s metered-owner CPU,
500 s payload deadline, 5 s request timeout, window, staging, validation and FULL
storage policies remain unchanged. Q remains fixed to 1/64, with the same new
counting entry in both arms. This repairs environment observation; it does not
tune performance or establish a throughput gain.

The v2 sequence is one necessary compatibility cohort followed by the same one
complete A1/B1/B2/A2 comparison. The older failed cohort is excluded from v2
denominators and remains available alongside v2 evidence. No source functional
gates or binaries need rerunning for this parent-driver-only correction.
