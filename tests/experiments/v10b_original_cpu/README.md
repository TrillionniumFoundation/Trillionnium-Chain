# Native large-parent CPU policy in the two original Node profiles

**All four named controls and all four execution readers passed in each local build.** The [original large-state matrix](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md#L14899) distinguishes test and release. This observation covers the PR head on one Linux x86-64 machine, not the hosted, ARM, prospective merge, or complete workspace lanes.

| Default-feature binary | Legacy CPU ms | Authenticated CPU ms | Authenticated separate repeat ms | Highest test process peak KiB |
|---|---:|---:|---:|---:|
| Test | 431.686 | 460.837 | 466.891 | 132,740 |
| Release | 128.278 | 183.570 | 193.169 | 136,240 |

The first [original control](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/detached_admission/tests.rs#L851) executes both backends. The next one executes the authenticated backend again. The remaining two selectors cover the existing reactor lifetime and signed-read exit behavior. This is six measured dispatches from eight named cases. Differences between single runs cannot establish a profile speedup or a reliable service deadline.

## What was checked

The fixture seeds 2,100 strings of 4,080 bytes. The original validator and a signed seed block establish the same parent in every dispatch. Each reports 8,625,548 complete canonical key and value bytes and an observed early capacity lower bound of 8,391,103 bytes. The [signed growth campaign](../v10b_growth_cold/README.md) has a different origin and accounting unit.

The native CPU policy has 2 s burst, 0.25 s of permitted refill per second, 0.1 s start reserve and two workers. The two identities checked independently in nanoseconds are

- settled CPU = owner CPU + scoped worker CPU = live paid CPU + settlement residual
- remaining credit = initial credit + credited refill − settled CPU

The second equality applies here because reservations and unsettled live charges are zero, the entire charge is paid and the settlement discard is zero. Discarded refill is excluded from credited refill. The verifier also requires two known, started and finished workers, unchanged policy, successful dispatch and successful native result. It preserves the original false flags for host qualification, all honest service and demonstrated budget depletion. A large input and an observed successful dispatch cannot establish those properties.

## Evidence and reproduction

[records.json](records.json) contains the eight complete zlib-compressed, base64-encoded combined test transcripts, native and reader exits, projected build metadata and process peaks. The receipts omit build paths and raw host metadata. Test used opt-levels 3 and 1 for Node and M06, both with debug assertions, debug information and overflow checks. Release used level 3 for both with those checks disabled per Cargo. No build profile, feature, CPU limit or lifetime override was applied. Cargo used an available offline cache. Both builds used rustc 1.95.0, two build jobs, one test thread, no incremental compilation and a fresh shared target directory. Concurrent development workloads were present.

From this directory run the following. The last command checks the workflow blocks and invokes the exact repository validator on each decoded transcript.

```sh
python3 -B test_cpu.py
python3 -B verify.py | cmp - summary.json
python3 -B verify.py --source "$V10B" | cmp - summary.json
```

For a fresh collection use a clean trusted local Linux x86-64 checkout of the [pinned workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/.github/workflows/pon-original-large-state-cpu.yml). Retain its environment and original two shell blocks in each run directory as build.sh and tests.sh. The workflow variables GITHUB_WORKSPACE and TRNM_CI_RECEIPT_DIR must refer to the source and the per-profile directory. Set TRNM_BUILD_PROFILE to the corresponding original matrix value. Use separate test and release receipt directories below a fresh root with both executables still available. The [collector](collect.py) checks the unindented block bytes and recorded binaries. Run `python3 -B collect.py "$V10B" "$RUN_ROOT"` for a new observation. Fresh resource times and digests need not match this record.
