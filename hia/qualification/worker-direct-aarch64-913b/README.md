# Worker direct AArch64 syscall transports

This increment publishes the exact four Linux AArch64 assembly transports used in the recorded native executions. Its Git parent is `bf173077855644155b7fc2ce214a999cdcfb8dd3` (tree `028540583ed11ea562bdde9c85684c86c9a98b4e`). The actual tests used the original HIA and Rust test bytes from `2d4f58eb8d7b3955b49abc4e2f4a9dfba86d4083`; all recorded HIA inputs and the original pipe test are byte-identical in this publication parent.

## Published transports

| Component | Exact tested source | Kernel entry |
| --- | --- | --- |
| Wait observation / reap | [linux_aarch64.S](../../platform/worker_waitid_v1/linux_aarch64.S) | `waitid`, syscall 95 |
| Process descriptor | [linux_aarch64.S](../../platform/worker_pidfd_v1/linux_aarch64.S) | `pidfd_open`, syscall 434 |
| Owned process group signal | [linux_aarch64.S](../../platform/worker_group_signal_v1/linux_aarch64.S) | `kill`, syscall 129 |
| Borrowed pipe | [linux_aarch64.S](../../platform/worker_pipe_borrowed_v1/linux_aarch64.S) | `read` 63 and `fcntl` 25 |

The transports contain syscall argument handling and return the raw kernel result. The existing HIA state machines, existing x86 transport sources, stock toolchain lock and existing Rust caller implementations are unchanged. This increment does not activate an ARM Cargo producer or the full Worker collector.

## Actual execution

The four HIA objects were freshly emitted by the reference direct AArch64 backend at Hepta commit `62649f3b05e84ef1309837de52958ca6df8fb923`, tree `189b18b3532ac745743e4deed2d560ec10250f27`. The recorded target is `aarch64-unknown-linux-gnu`. This is a source-pinned reference compiler result; it is not a self-hosted compiler qualification.

The programs ran on native Linux AArch64, kernel `6.12.76-linuxkit`, in the ARM64 macOS host's Linux VM. Image `sha256:8cac439f94b48a43483ffcfb5cb724dddf762f7e22e1a8638d60d43a0357fdee` was fixed. Each execution used uid 501 / gid 20, no network, read-only inputs, 2 CPUs, 2 GiB and a 256 PID limit. No QEMU or hosted-CI execution is claimed.

| Recorded scope | Actual result |
| --- | --- |
| Three process interfaces | 15 inner commands and 9 host commands returned zero; C smoke made 10 HIA calls using two newly created, owned children |
| Wait / pidfd | One real pidfd acquisition, two WNOWAIT observations and one P_PIDFD reap; all child and descriptor owners cleared |
| Group signal | One SIGKILL directed only at the invocation's newly created session and process group |
| Original pipe Rust tests | All 3 original tests passed; 22,456 event/budget traces and the absent-pipe case were retained |
| Pipe kernel boundaries | 29 HIA calls, 9 raw reads and 9 raw fcntls on 3 own pipes; all 6 descriptors closed |
| Pipe boundary details | EAGAIN, EBADF, nonblocking flags, binary append budget, consumed over-limit reads, driver-owned EOF close and stdout-before-stderr refusal preserved |
| Pipe linking | 39 inner and 9 host commands returned zero; complete HIA code, actual transport and call binding were checked in the two linked executables |

The original pipe test names are:

- `all_kernel_errno_and_nonblocking_flags_are_preserved`
- `invalid_and_short_frames_refuse_atomically`
- `original_read_order_budget_eof_and_eight_attempts`

The three-interface run is a bounded C smoke. It does not substitute for the original 176 or 53 test suites, the four Rust bridge tests, full Worker qualification, full Node qualification or the whole-chain target gate. The global gate count remains 9 and retired packages remain 0.

## Original evidence and retained failures

[summary.json](summary.json) binds the publication sources, compiler revision, exact native jobs and bounded scope. [smoke-report.json](smoke-report.json) and [borrowed-pipe-report.json](borrowed-pipe-report.json) are the original product reports, without relabelling their source context.

[artifacts.tar.xz](artifacts.tar.xz) contains the original input files, raw and renamed objects, linked executables, compiler dependency records, original command records/stdout/stderr, native request/launch/terminal/complete-stream API records, emission receipts and complete source inverse. [artifact-index.json](artifact-index.json) binds every archive member's bytes and physical mode. Archive ownership and timestamps are normalized for transport; file payloads and recorded modes are retained.

The first three-interface attempt stopped before HIA execution because its ELF observer rejected the standard objcopy change of `.rela.text` `SHF_INFO_LINK` from 0 to 64. Its original failure remains in the archive. The successful revision accepts only that standard metadata change, proves all allocated bytes and relocation payloads/associations unchanged, and checks every local/global symbol except the exact `f0` name change.

The first pipe emission attempt stopped at project preflight under Python 3.9 before HIA compilation. Its original failure and corrected explicit Python environment remain separate. Neither failure is reclassified as success.

To inspect the retained run, verify the archive hash from the summary and unpack it into a new directory. The two original drivers and their exact inputs are under `smoke/native/inputs` and `pipe/native/inputs`; the emission objects and receipts are under `emission`. The recorded commands state all native compiler, linker and runtime arguments. The publication process does not rerun or alter those completed product executions.
