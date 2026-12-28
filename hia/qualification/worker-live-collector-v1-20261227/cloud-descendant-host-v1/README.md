# Cloud descendant cleanup diagnosis

The current cloud kernel lacks the procfs children interface required by the unchanged Worker descendant owner. This is an observed host incompatibility, not a successful Worker runtime qualification.

## Direct evidence

Three independently owned C process cases covered a single-thread leader, a leader created by a second live thread, and an actual adopted grandchild. Across 69 proc snapshots, all 91 reads of stable live task children files returned ENOENT. Task-directory enumeration and stat reads remained available; the thread ID sets stayed stable. Relative open through an already-open task directory also returned ENOENT, so the failure is not caused by the /proc/self symlink.

All 57 repeated leader NOWAIT observations returned the same exited child with SIGCHLD, CLD_EXITED, and exit status 42. They covered raw P_PID, raw P_PIDFD and libc P_PID, before and after SIGKILL of the exclusively owned process group. Actual adopted-child pidfd consumption removed its proc entry, and subsequent waits returned ECHILD. The same held for final leader consumption.

The running kernel is Linux x86_64 6.18.64 with 4 KiB pages. Its readable /proc/config.gz contains `# CONFIG_PROC_CHILDREN is not set`. Upstream Linux [v6.18 fs/proc/base.c](https://raw.githubusercontent.com/torvalds/linux/v6.18/fs/proc/base.c) conditionally registers the children entry under CONFIG_PROC_CHILDREN at lines 3484–3486. The full observed compressed config is retained with raw and decoded hashes.

## Connection to the unchanged Worker

In command_runtime_exec.rs, child_ids treats ENOENT on a task children file as changed_tasks=true (lines 216–225). reap_one_complete_scan initializes found from that value and requires leader_exited && !found (lines 294–295 and 338–341). On this host every complete attempt remains marked incomplete, so the original cleanup deadline is exhausted even though waitid has proved leader exit and there are no descendants left. This explains the original default run's descendant-cleanup failures without altering any source, test, deadline, wait option or ownership check.

## Host requirement and limits

Use a native Linux runtime with CONFIG_PROC_CHILDREN enabled and verify that every stable live task exposes readable children lists, including the owned child's PID. The admission should additionally exercise actual adoption, repeatable leader NOWAIT and consuming pidfd waits. No full test rerun or retry-for-green was performed here. No global kernel, mount or security configuration was modified. PR_SET_CHILD_SUBREAPER was applied only inside the isolated probe processes, and signals/waits addressed only their own children and process groups.

## Retained failures and corrections

The first probe compile failed under -Werror because a 128-byte proc path buffer could truncate an arbitrary dirent name. Probe v2 increases only that buffer to 512 bytes; the original failure and source remain. The first findings report mistakenly called /proc/config.gz unavailable before reading it; findings-v2.json explicitly supersedes that statement with the observed kernel configuration. Both reports and all raw outputs remain in this archive.
