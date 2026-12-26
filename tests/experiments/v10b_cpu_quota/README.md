# Measured cgroup limits and original V10b Node selectors

Thirteen transient **user** services ran on one Linux x86-64 host. Each executed the
same four original Node tests in order. A quarter-core workspace pilot was followed
by four services per build. All 52 invocations and the 39 individual dispatches
matched the original success predicates. The original fixture and internal CPU
allowance were unchanged. No public traffic or system slice was installed.

The observed child cgroup matched the temporary service in every invocation.
The original numeric envelope was 25,000 us per 100,000 us, 2 GiB memory, no swap,
256 tasks and nice 10. A one-CPU comparison used 100,000 us per 100,000 us with
the same other limits. The service read every limit before and after each test.
systemd emitted a deprecation notice for the CPUAccounting property on this host.
The records retain the warning and actual kernel cpu.stat values.

## Measured seconds

Values are ranges across the two controlled repetitions per cell. The pilot is
excluded. The first selector runs both store backends. The second runs the
supplementary authenticated parent alone. The remaining two exercise reactor exit.

| Build | CPU | First test wall | First test service CPU | Second test wall | Second test service CPU |
|---|---:|---:|---:|---:|---:|
| Default test | 25% | 38.405–38.910 | 9.586–9.709 | 24.086–24.126 | 6.012–6.028 |
| Default test | 100% | 8.929–9.030 | 8.861–8.981 | 5.573–5.824 | 5.536–5.784 |
| Full workspace test | 25% | 39.411–42.415 | 9.833–10.576 | 25.731–25.764 | 6.438–6.446 |
| Full workspace test | 100% | 9.182–9.882 | 9.157–9.823 | 5.773–6.475 | 5.720–6.430 |
| Supplementary release | 25% | 13.441–13.714 | 3.339–3.406 | 9.095–9.201 | 2.272–2.301 |
| Supplementary release | 100% | 3.220–3.369 | 3.190–3.352 | 2.218–2.318 | 2.190–2.269 |

Wall time brackets process launch through wait. The cgroup usage delta includes
fixture construction and test assertions. The smaller charged owner CPU time is
nested within that total. In one full-workspace quarter-core run, the first test
used 9.833 CPU seconds and 39.411 wall seconds with 394 throttled periods. Its two
owned dispatches charged roughly 0.531 and 0.547 CPU seconds. Each selector process
begins anew. Memory peak is cumulative within a service. Repetitions share a host,
and concurrent workloads and OS cache state can vary.

A 30 s window at 25% has a nominal allocation of 7.5 CPU seconds. The complete
two-backend test exceeds this reference in both test builds. The release
measurements are smaller. These selectors do not implement the historical campaign's
workload or its deadline. The [original failed phases](../v10b_full_checkout/historical.json)
retain their own verdict. There is no independent-operator, sustained-rate, p99,
production or formal resource qualification here.

## Reproduction

Run from this directory with the sibling v10b_original_cpu and v10b_workspace_cpu
modules present. Source mode also replays the repository's named execution reader
on every decompressed transcript.

```sh
python3 -B test_limits.py
python3 -B verify_limits.py | cmp - summary.json
python3 -B verify_limits.py --source "$V10B" | cmp - summary.json
```

For new measurements use a trusted local Linux host with a functioning systemd
user manager and delegated cgroup v2 controls. Keep the original V10b native receipt
directories including their binary.txt and binary.json, original executables, and
provider environment. The runner creates a new transient user service and records
one arm per command. Use only fresh output directories. Indices run from 0 to 4 for
workspace and 0 to 3 for test and release. The first workspace service is the pilot.
Both test schedules then run 100, 25, 25, 100 percent, and release uses 25, 100,
100, 25 percent. The schedules can overlap across profiles. Example commands follow.

```sh
python3 -B run_limits.py "$V10B" "$WORKSPACE_RECEIPTS" workspace 0
python3 -B run_limits.py "$V10B" "$DEFAULT_RECEIPTS/test" test 0
python3 -B run_limits.py "$V10B" "$DEFAULT_RECEIPTS/release" release 0
```

The collector expects all arms. Use a fresh copy of the experiment directory with
no result JSON to collect them. Binary digests for a rebuild can differ. This
replay requires the exact three pinned executable identities from the sibling
records. The archived measurements came from the equivalent in-session runner.
