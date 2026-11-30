# Explicit operator boundary with isolated supervisor startup

Parent source: #1044, `8f96d96f9269476ebd47d6bdcf294eaef82295d1`, tree
`6c4a7a643210e2584d1f32875dc4efb857d817c9`.

## Three observed execution gaps

The historical development measurement covers one child and descendants it
reaps. New bounded real-process observations after recovery confirm that a
successful leader and a timed-out leader each leave a detached `setsid` child
alive. The probe's isolated subreaper then kills only its adopted child through
a birth-checked pidfd, waits for it and confirms ECHILD. Historical COST/DELIVERY
semantics are preserved; these receipts are not upgraded to full-tree evidence.

The original collector also contradicted its first terminal cause when its
deadline preceded a later SIGTERM. Its unchanged strict reader rejected
`cause=original-deadline` with overwritten return code 143. The retained new
before run reproduces that error against the exact #1044 collector. One guard
preserves 124. Real tests exercise both event orders: deadline then TERM gives
124, while TERM then cleanup crossing the unchanged deadline gives 143. Both
confirm ECHILD and refuse command/deadline success.

Independent review of the initial operator draft found inherited Python startup
code and a missing wait after post-launch identity lookup failed. Two new real
controls fail before the repair: an actual `sitecustomize` marker is created,
and the launched collector remains an unwaited child. The identity failure is
injected immediately after real Popen; the test itself reaps the child before
teardown. The repaired controls pass without hiding the original exception.

## Fresh v2 local API and scope

`scripts/dev_owned_evaluation.py` exposes `measure_owned(output, command, cwd,
profile, expected_profile_sha256)` and `verify_owned_readback(...)`. Its CLI
requires `--profile`, `--profile-sha256`, `--out`, `--cwd` and the command.

The independently retained v2 profile explicitly binds request/command/source/
ELF identities, working directory, original absolute monotonic deadline, wall
allowance, cleanup grace, log/process bounds, target environment and supervisor
startup. Supervisor environment is fixed to PATH/LANG/LC_ALL and bytecode-off;
`-I -S -B` is mandatory. The validated supervisor environment and flags are passed
to the actual Popen call. The target environment is a separate bounded field.
Missing fields, ambient Python injection and an operator-v1 namespace refuse.

The caller never becomes a subreaper. It launches the standalone collector via
held source/ELF descriptors and waits only for that collector PID. Surviving
terminal records, original boot/clock, matching PID birth identity, ECHILD and
timely actual caller handoff are required for command success. Reading evidence
before return consumes the same original wall allowance. When birth identity
cannot be obtained, the caller still waits for its already owned direct PID
within the original deadline/cleanup bound, without signalling a guessed PID.
It may retain that actual wait4 CPU; descendant completeness remains UNKNOWN.

This is `local-operator-execution-only`. It never writes legacy COST/DELIVERY,
retries an unknown invocation or grants payment, FinalUse, a funded commitment,
hard total-CPU enforcement, execution authentication or production. CPU covers
the collector and descendants it reaped, excluding caller preparation and GPU.
It is not a same-user hostile-process sandbox or a complete dependency closure.
Archived statements without actual caller status/boot/completion cannot alone
qualify a successful handoff. The unqualified operator-v1 draft is not silently
upgraded; v2 profile, intent and result have fresh namespaces.

## New verification evidence

| Check | New observed result |
| --- | --- |
| Original collector, deadline→TERM regression | 1 strict-reader error before repair |
| Initial operator, ambient startup and lost identity | 2 failures before repair |
| Repaired operator controls | 21/21 |
| Complete development controls | 110/110, including all 89 parent controls |
| Collector controls | 18/18, including all 16 original methods |
| Required named metadata controls | 131/131: 18 current + 113 frozen |
| Full current source / CPQ readers | 2,647 declared paths; HOLD |
| Project preflight | 26 packages; PASS |

Final suites have zero failures, errors, skips or expected failures. The full
development discovery initially failed in the partial recovery tree because
unmapped original fixtures/support modules were absent. All 64 original fixture
blobs and required modules were then hydrated at exact #1044, including original
empty stdout files, and the unchanged 110-control suite passed. Those failed
recovery attempts remain retained. They are not implementation fixes.

The collector changes only `finish`; its strict reader, original cleanup
thresholds and all 16 original test methods remain unchanged. All six historical
development modules and seven parent development test files are byte-identical
to #1044. The existing Linux head/prospective-merge job adds one exact-count step
for 21 operator plus 18 collector controls; all original jobs and gates remain.
Reviewed corpus continuation changes the sole plan and two collector files:
2,613 frozen pins, 62 replacements, 34 additions, 2,647 current declared paths.
Frozen inputs, all previous additions and all qualification values are intact.

## Recovery and remaining work

Volatile runtime directories disappeared before the first operator draft was
published. Its earlier raw logs and unpublished archive are unavailable. Four
source files were recovered byte-for-byte using their previously recorded hashes
and saved to UNQUALIFIED checkpoint `00c9afee30543d2ad3f995b1948c25d2f10292a4`.
No old raw log was reconstructed or backdated. The results above use only the
new after-recovery runs identified by their actual command/time/source records.

`FILES.json` binds every regular file in `RAW_EVIDENCE.tar.gz`; intentional FIFO
fixtures are listed rather than followed. Source snapshots, before failures,
actual process records, source preservation checks and exact-parent patch checks
are retained. New exact-commit hosted verification is still required. Native
Rust tests/Clippy were not rerun locally for this Python change.

Fresh paired live execution, funded-v4 request/deadline/native-reader mapping,
real authority, model gain, independent holdouts, cross-user FinalUse and useful
learning rewards remain separate requirements. Nothing in these local process
or metadata controls establishes them.
