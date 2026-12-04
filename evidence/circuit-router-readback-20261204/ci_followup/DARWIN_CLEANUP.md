# Darwin process-group cleanup: bounded exit-transition correction

The candidate fixes a definite single-observation limitation in the Darwin
cleanup classifier. The Linux owner suites and controlled transition tests
pass **96 / 96**, with no skips or expected failures. Native macOS execution of
the final composed source remains a separate required observation; this report
does not claim the exact failing kernel interleaving was measured.

## Actual failure and source identity

The retained [workflow run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47285912197)
failed only in cleanup job `144882410577`, the macOS prospective-merge lane.
The recorded runner is macOS 15.8.2, build `24H232`, arm64. Its tested merge was
`99557de8044901b2f2f7d30c7bc8fc4f638c9396`.

`CampaignProcessOwnerTests.test_real_stdout_and_stderr_floods_are_bounded_not_success`
failed for `fd=2`: the expected bounded `NATIVE_STDERR_LIMIT` failure was
replaced by `PermissionError: EPERM` from the cleanup `killpg(SIGKILL)` call.
The 26-method owner module reported one error. Its later original 12 cleanup,
14 Darwin and 32 qualification methods passed in that same job; those later
passes do not erase the failed owner method.

The actual merge's owner file was retrieved independently and matches the
patch parent `0952922ecb156c402fcbe12b502f814e95596b95` exactly:
SHA256 `16fa98206e75db5e925a31508e889df9d1968c32f518554f52c2a0711047b356`,
Git blob `b8579d1ea76e8c84214570f3f08d84595bfc77b6`.
The complete decoded original job log is retained with SHA256
`c6fc0555441a92ae82f6faea65c660b852408c32f290b4d942a9b74076aaefd0`.

The repository already retained a similar November 15 macOS failure and
pinned primary-source excerpts. In Apple's XNU source, an exiting process can
be removed from `proc_find` visibility through `P_REF_DEAD` before its state is
published as `SZOMB` for an exited `waitid` observation. Group signaling may
therefore find no signalable member and return POSIX `EPERM`, while a single
nonblocking `WNOWAIT` observation is still pending. The relevant original
sources are Apple's [kern_exit.c](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_exit.c),
[kern_proc.c](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_proc.c)
and [kern_sig.c](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_sig.c).
The copied primary-source receipt preserves immutable Git-blob URLs.

This is a source-supported possible mechanism, not a kernel trace of job
`144882410577`. That job did not record its `waitid` value, census result,
errno or intermediate timing. The inspected Apple source is not independently
bound to the exact runner kernel build. A different refusal cause remains
possible. The confirmed source defect is that the owner gives a pending exit
no opportunity to become provable inside its already existing deadline.

## Minimal change

Only the Darwin `PermissionError` proof gains the caller's original absolute
deadline. Its default remains a single observation for existing direct callers.

| Observation | New behavior |
|---|---|
| Not Darwin, or already reaped child | Refuse without probing a group |
| Already exited owned leader | Run the original strict census immediately |
| `waitid` returns pending or raises `InterruptedError` | Wait in at most 5 ms increments using only the original remaining deadline |
| Pending observation remains unresolved at the deadline | Refuse; preserve the original `PermissionError` |
| Exit is observed only after the pending deadline | Refuse |
| Wrong PID, non-exit status, other wait error | Refuse immediately |
| Exact owned exited PID and complete one-member census | Accept the existing no-live-group proof |
| Extra/foreign member, empty/short/full/oversized census, errno, missing API | Refuse as before |

The strict census remains byte-for-byte unchanged: an eight-byte buffer must
return exactly four bytes, containing only the owned leader PID, with errno
zero. It is not retried after failure. `WNOWAIT` is kept throughout; no poll,
reap or newly discovered PID signal is added. The original final child wait
still follows group cleanup classification.

`run_bounded`'s only AST change passes its existing `deadline` argument. Its
output limits, stdin accounting, timeout construction, process launch,
`SIGKILL` call, cleanup order and result/failure construction are unchanged.
An already-proved exit can still justify immediate cleanup after a timeout;
this does not turn the original timed-out exchange into success.

The pre-existing owner remains POSIX process ownership, not a sandbox or a
hard real-time guarantee. Its final `child.wait()` and descendants that leave
the owned session are not changed by this correction.

## Controls and preserved observations

Four targeted controls ran against the unchanged parent runtime. A tiny
signature-only wrapper accepted the new deadline argument while retaining
the old single-sample semantics, so failures were not merely `TypeError`s.
They produced five expected assertion failures (one method has two subcases),
zero errors and zero skips. Their source hash, exact selection and log remain
in `parent_negative.json` and `parent_negative.log`.

The first complete candidate run passed the original 26 owner, 12 cleanup,
14 Darwin and new 12 transition controls. The qualification module's 32
methods produced 13 environment errors because `/usr/bin/time` was absent.
The entire failed observation and exact source identities are retained under
the `attempt_1_` names. No method was skipped or replaced with a mock observer.

The genuine Debian GNU time package was then obtained from the
[official package page](https://packages.debian.org/trixie/amd64/time/download),
checking its published size 50,776 bytes and SHA256
`10257c6fe888e6578550b1f20705d282dd630b76f8df0c006aec3031fefe5e23`
before extraction to a private directory. The existing `TRNM_GNU_TIME` input
selected its real executable, SHA256
`efc0d1112e36ec76c14bf7508e287935cf1631d9d0d91fb532802d07aef51cea`.
Its actual version output reports `time (GNU Time) UNKNOWN`; package metadata
identifies Debian version `1.9-0.2`. No system installation or source change
was needed.

One subsequent request failed in process creation during an exec-server
transport outage. It returned no session; reconciliation found no matching
live process and no new execution receipt. The creation failure is retained
separately from test outcomes. A new unique run directory then recorded a
create-new start marker and the successful complete run:

| Module | Executed | Failed/errors/skipped |
|---|---:|---:|
| Original bounded process | 26 | 0 / 0 / 0 |
| Original group cleanup | 12 | 0 / 0 / 0 |
| Original Darwin controls | 14 | 0 / 0 / 0 |
| New exit-transition controls | 12 | 0 / 0 / 0 |
| Original qualification runtime | 32 | 0 / 0 / 0 |

The run took 6.055755283 measured wall seconds, 0.691231598 process CPU seconds
and 1.580174 child CPU seconds. Its exact log SHA256 is
`9a22fcb6663d8b6755bc8740accd234e5838fc3dcf6b326ba74e759e6b84d0cc`.
All checked source hashes before and after testing match.

The original 14 Darwin `test_*` method ASTs are unchanged. Only their shared
mock callback accepts and checks the supplied deadline. The new module tests
pending/EINTR transitions, original-budget exhaustion, late exit, reaped or
wrong identity, every strict census refusal, and real-child cap/denial behavior.
These use controlled Darwin observations on Linux; they are not native macOS
kernel execution evidence.

## Root integration and minimal native validation

`source.patch` applies cleanly to a separate parent index at `0952922e`.
Four source paths change; `SOURCE_REVIEW.json` supplies their SHA256 and Git
blob identities. The new owner blob is
`5450411ae53b83d17de213a06f4b2412ed2d900c` (SHA256
`d6bface86c51b1942c561b19f530104522b08efd94439356ca1e3c8b291caeb4`).
Root owns the exact current-source-map replacement and development-plan entry;
the original frozen corpus is not edited by this worktree.

The existing owned-cleanup runner is minimally extended to execute the new
12-method module. It continues to demand the original 26/12/14/32 counts,
zero skips and all original matrix source/merge checks. Runner matrix,
timeout, permissions and unrelated jobs are unchanged.

After root composes the final commit, the focused native confirmation is the
macOS cleanup lane on that exact new head/prospective merge, running these
96 controls with the actual GNU time observer. Preserve its source/tree,
OS/build, full log and result artifact. Re-running old job `144882410577`
would execute old source and cannot qualify this patch. A targeted cleanup
lane or the existing small cleanup matrix is sufficient; no model training,
funded campaign or complete long qualification pipeline is needed for this
process-owner claim.

No branch, pull request, remote workflow, production service or qualification
flag was written by this subtask. Project preflight and `git diff --check`
passed. The final composed-source native CI remains pending root integration.

## Independent reproduction

Use a separate checkout at the recorded parent commit, apply `source.patch`,
and run the existing `.github/workflows/pon-owned-process-cleanup.yml` module
loop with a real GNU time observer. For a direct local invocation from that
checkout's root (Python 3; POSIX; `TRNM_GNU_TIME` set to a genuine GNU time
executable when it is not `/usr/bin/time`):

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=formal/pon-nakamoto-v1:scripts python3 - <<'PYCODE'
import importlib, unittest
for name, expected in [('test_bounded_process', 26),
                       ('test_bounded_process_cleanup', 12),
                       ('test_bounded_process_darwin', 14),
                       ('test_bounded_process_darwin_transition', 12),
                       ('test_qualification_runtime', 32)]:
    suite = unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name))
    assert suite.countTestCases() == expected
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    assert result.wasSuccessful() and not result.skipped and not result.expectedFailures
PYCODE
```

The archived local runners are execution records with the original absolute
workspace paths. Use the command above or the workflow for a different
checkout; do not treat those historical paths as portable. This direct command
has the same module/count assertions as the observed runner; it has not been
run as an additional trial.

The package keeps every distinct failed and successful test observation. Logs
larger than 16 KiB are gzip-compressed with deterministic metadata; the manifest
records both their original and stored identities. The Debian GNU time archive
and executable are not redistributed here: their authoritative retrieval URL,
published package digest and observed executable digest remain in the receipt.
The archived code snapshots and patch can be inspected without that dependency.
