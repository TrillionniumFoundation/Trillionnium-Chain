# Actual native retained-panel V2 qualification

The exact four-file native-panel bridge was built and qualified on Linux on 2026-12-09. All 14 originally selected controls passed. This is a local conditional integration qualification with synthetic labels and explicitly artificial cost envelopes. The records grant no Evaluation permission, useful-work authorization or settlement authority.

## Source and executable

- Source parent: `9d2a030509ec243c296b3ce9154a008961eecf4a`.
- Native Rust tree: `cecb6f8d49bc0cb9b96678624826deea35ce6f29`; no Rust-source delta.
- Pinned source manifest: `eacc7a7271d34c6819b05fc1d88a770d80c51b1149a2120d270671fa110cc500`; 2,595 selected files were verified before and after execution.
- Cargo.lock: `a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`.
- The direct Rust 1.95.0 toolchain built `trnm-pon-node --example hepta_head_owned_target` with `--locked --offline -j 2`, private Cargo/vendor/target/temp directories and all 162 locked registry packages.
- New ELF: 219,539,616 bytes, SHA256 `4f5c2ea8eb136a02f684aea575f54aa4945e708c7ee515ad93474bb6ac4f2cc0`. It uses the default development profile and was not stripped or postprocessed.
- The older available ELF had different Rust source identities and was not reused.

The targeted build took 72.43953257193789 seconds. Its original runtime job succeeded with exit 0. Its exact cgroup was observed removed before native qualification began.

## Original single campaign

The original driver ran the fixed 14 cases with `--profile v2 --workers 2`. The wrapper took 325.16727296309546 seconds; its bounded child took 324.1891416050494 seconds. Both actual jobs used an effective 2-CPU quota and 6-GiB memory bound. The build outer deadline was 1,200 seconds; the qualification outer deadline was 1,800 seconds, with a 1,500-second child limit.

| Case | Actual checked outcome |
|---|---|
| positive | One complete cluster, conservative lower bound 9/10; replay did not execute again |
| mixed | Both members retained in one cluster; lower bound -1/10 |
| retention | Vacuous retention rejected; candidate loss charged as one |
| missing-cost | Original observation retained, cluster unresolved, no zero imputation or alpha refund |
| cost-upper | Actual owned CPU exceeded the supplied complete-cost upper bound |
| process-refusal | Real native refusal retained without a completed score |
| concurrent | One successful controller and one refused controller; one worker attempt |
| cross-trial-reuse | Reuse refused before another worker call; failed trial allocation retained |
| crash-after-enrollment | Real exit 77, zero worker attempts, no cold-reopen execution |
| crash-after-attempt-intent | Real exit 77, zero worker attempts, no cold-reopen execution |
| crash-after-execute | Real exit 77, one original worker attempt, incomplete ledger cluster |
| crash-before-ledger | Real exit 77, one original worker attempt, incomplete ledger cluster |
| crash-after-ledger | Real exit 77, one completed cluster, no duplicate completion |
| changed-enrolled-source | Changed source refused before any worker attempt; allocation retained |

The driver also checked the exact V2 component capitals, score sum and aggregate wealth against its actual SQLite rows. One completed synthetic cluster is not a promotion decision; the declared minimum is 20.

The process owner used the unchanged repository helper with a new process session, bounded nonblocking stdin, owned-group cleanup while retaining the leader PID, and direct-child reap. Both output streams were bounded to 64 MiB; neither was truncated. Descendants that create another session are outside that group helper's scope. A separate read-only observation confirmed the original qualification cgroup was removed after authoritative completion.

## Evidence and limits

The adjacent files are exact returned build, qualification, case and process-owner records, plus the earlier independent source review and the two cgroup observations. PROVENANCE.json binds their hashes and original job request digests. The complete selected campaign/command audit archive has 1,019 files, ZIP SHA256 `0097c9d3849ff51acfc9b1fc50b2442f1047814b096623fb4a9d323741cb4cba` (1,541,360 bytes), and manifest SHA256 `3d115c4c66fee55ba28bf8bb539ecc846ff301ba65ddd99959185b912f4ab7cc`. That archive preserves original per-member grades, cost receipts and SQLite data; it is retained separately from this small review attachment. It does not include the entire build/runtime tree.

Source review and 41 local regressions passed (10 V2 namespace cases, 4 original FIFO regressions and 27 evidence-ledger regressions). Final project preflight passed for all 26 packages. Full Rust test and Clippy suites were not run for this change.

Sampling authenticity, complete-cost authenticity and a globally exclusive risk owner remain explicit external requirements. The native owner and same-UID host are still trusted. No production activation, chain transaction, payment, main-branch merge or new model/Hepta80 evaluation occurred.
