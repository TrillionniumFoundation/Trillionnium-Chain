# RootV3 retained positive functional observations

**Status: FOCUSED_FUNCTIONAL_PASS. Full qualification: NOT_RUN. Physical controls: NOT_RUN.**

This directory preserves freshly generated positive functional observations for the native HIA RootV3 owner and the actual original Rust implementation. It does not close the full qualification or physical-control gates. No negative corpus, retained-input replay, trace or syscall instrumentation was run in these observations. The original complete run record is [focused-run.json](focused-run.json); [report.json](report.json) summarizes it without expanding its scope.

## Observed behavior

| Observation | Policy transitions | Maximum Normal retention |
|---|---:|---:|
| Compared requests | 91 | 858 |
| Actual original signatures | 56 | 512 |
| Successful transitions | 4 policy, 3 Normal, 1 Revoke | 128 maximum-sized Normal |
| Policy actions | Rotate, Rotate, PolicyChange, Recover | — |
| Canonical state bytes | 43,077 | 2,181,251 |
| Complete maximum-state snapshot windows | — | 34 |
| Detailed observation elapsed seconds | 30.113690482 | 423.393197823 |
| Native terminal live blocks | 0 | 0 |

The policy sequence ends at generation 4 with one revoked key. The maximum sequence uses 16,532-byte intents, retains all 128 accepted intents, clones the complete state, drops the original, reads the complete clone snapshot and its final full intent, and closes. Its canonical state SHA-256 is `48e54e2eb1b28064c1b81fa68cafa7c544439ce0f8581c53d7a3c056b8275195`. Exact observations and stream identities are in [policy-focused-report.json](policy-focused-report.json) and [maximum-focused-report.json](maximum-focused-report.json). The retained observation drivers are [run_root_focused_observations.py](drivers/run_root_focused_observations.py) and [root_maximum_normal_functional.py](drivers/root_maximum_normal_functional.py).

Both native and original sessions exited with code 0, empty stderr and clean close; no cleanup error was recorded. The compared fields are `op`, `sequence`, `status`, `result`, `data_hex` and `live_objects`. `live_blocks` is excluded from cross-implementation comparison; the native terminal value is separately checked as zero. Raw output streams are **not byte-identical**, and their distinct hashes remain in the reports. Semantic field comparison passed.

The overall focused run took 493.726399047 seconds. The reports record monotonic starts and elapsed nanoseconds, so no UTC test-start time is inferred. Policy process wall limits were 1,200 seconds and maximum process wall limits were 2,400 seconds, each with a 3-second cleanup limit. These are the recorded focused-observation limits, not a new claim that formal qualification budgets passed.

## Source and implementation binding

The before/after source fence passed for **224 captured files**, with unchanged auxiliary driver sources. Its source-set SHA-256 is:

```text
0410acff30e29eb9a3a08e1f7b42719ad220691f42fa1c9d156f196ce786e4b7
```

The individual file paths and hashes are retained in each detailed report. This identifies the captured source bytes; it does not transfer a result to a later Git head.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| Native executable | 612,418 | `c7381936c1948b7267be1833768be10573d293c1eedc29ba0398e30b5c125d8f` |
| Original Rust executable | 31,323,056 | `100871856a973047ddd7dd0e485913e6e46ac0f8f36257354014f19c32c8684a` |
| Native compiler | — | `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54` |

The toolchain is pinned to Hepta revision `f33d8da316de8fdf27b504371f1a5310997ff548`, targeting `x86_64-linux-gnu`. The original build uses the recorded Rust 1.95 tools and OpenSSL 3.5.9 provider. Exact compiler, Rust-tool, provider archive, installed static-library and environment identities remain in the detailed reports.

[Native build report](native-build/build.json) records its build and source-fence PASS. Its build-only `original_rust_executed=false` field is preserved. The separate [original build report](original-build/report.json) records `BUILT_AND_ACTUALLY_EXECUTED` and both actual policy and maximum functional executions. No production authority claim is made.

## Retained archive and reassembly

The unchanged complete archive is split into five files described by [archive-parts.json](archive-parts.json). Its compressed length is **35,687,100 bytes**, with SHA-256:

```text
f92ae886241c234bb9126b1ef334083e03e2e6a4158d5cfadf9c006315a1fc13
```

[Members manifest](members.json) describes **2,104 data files**, totaling **139,873,619 bytes**. The archive also contains the exact 424,266-byte `MEMBERS.json`, for **2,105 regular files** and **140,297,885 bytes** of regular-file payload. These payload totals exclude tar headers, padding and compression. The embedded manifest SHA-256 is `cb0872aa548db5fec278884276fa592853a6041a9023658eef82e19b11fb66e6`.

The parent independently checked every declared data-file hash and mode, equality of the embedded and external manifests, each part hash and the reassembled archive hash. [archive-readback.json](archive-readback.json) attributes those observations to the parent and records this subsequent exact-copy restoration. The original [archive receipt](archive-receipt.json) is retained unchanged.

From the repository root, [reassemble.py](reassemble.py) can reconstruct the archive:

```sh
python3 -B hia/qualification/root-policy-maximum-20261206/reassemble.py --output /tmp/root-policy-maximum-observations.tar.xz
```

The parent already ran the reassembler successfully; its actual command, exit code 0, output hash and 35,687,100-byte result are retained in [reassembly-check.json](reassembly-check.json). This report restoration did not rerun it.

## Reproducible cache omission and integration history

Only the reproducible original Cargo target directory was omitted: **650 files, 379,515,176 bytes**. The actual original executable, original raw build-stage streams, native artifacts and comparison streams remain retained. [reproducible-target-omission.json](reproducible-target-omission.json) records the exact omitted files and hashes. After archive readback, the raw workspace tree was reclaimed; [workspace-reclamation.json](workspace-reclamation.json) records the verified reclamation and retained complete archive. The archive receipt's earlier `raw_observations_deleted=false` describes its creation time and is preserved alongside the later reclamation record.

Two integration failures are recorded without changing the underlying source evidence:

1. An initial count assertion treated 2,104 data files as all archive files and overlooked the additional embedded manifest. The correct total is 2,105.
2. Full archive verification passed, then copying reports into the repository failed with ENOSPC. This left a 786,432-byte exact prefix of the 788,123-byte maximum report. The complete report has now been restored byte-for-byte from its frozen mirror; the prior partial copy's identity is retained in [archive-readback.json](archive-readback.json).

All six source reports, the two observation drivers, the archive receipt and the reclamation record were copied exactly and read back for hash and mode equality. No candidate execution, test input, physical control, source edit, qualification-gate change or archive-part mutation was performed during this restoration.

## Repository integration checks

The unchanged repository source suite passed all 58 tests in 69.062 seconds; the CI partition and migration inventory suites passed 53 tests in 40.202 seconds. [Integration check records](integration-checks.json) retain both earlier source-suite failures: a not-yet-restored evidence README, then insufficient `/tmp` space during the suite's initial repository copy. The final run used an owned temporary directory on the workspace disk with sufficient space. No test, assertion, corpus, native budget or qualification gate was changed to obtain these results. The repository link check also passed. These source checks do not execute or replace the RootV3 full negative or physical qualification gates.
