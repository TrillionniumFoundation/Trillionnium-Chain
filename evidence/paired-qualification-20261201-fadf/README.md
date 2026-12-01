# Exact-source paired and owned CI qualification

This evidence records the scoped results for [#1053](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1053) and [#1054](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1054). It retains the original failures as well as the subsequent passing lanes. It does not certify complete integration, model improvement, authenticated customer use, physical execution, useful-work rewards, or production activation.

## Source identities

| Role | Commit | Tree |
| --- | --- | --- |
| Original stacked base, #1052 | `ffc45b158ddca823c812ee214f751cdd09fecd0f` | `0e1b4846a4f51ba86e0990408e653ad1dfd1a901` |
| Duplicate paired-task/input refusal, #1053 | `48ead95f104a8b29e4009ef9b6b1fed2c835d35f` | `9b2197c1d79aace007ffc410c16844e935f6b215` |
| Sparse evidence checkout and exact test count, #1054 | `ad2732aac49280915bf4745cf0b392c1682d77a6` | `8039b13098f3ae31446b95df487b328d466d63f1` |
| #1054 prospective merge tested by owned controls | `0f4d6548a99e925042fdff438e71dcd243c9dd95` | Recorded by the source guard in the original job log |

The original denial counterexamples and 55-method local control are in `evidence/paired-denominator-readback-20261201-fadf/`. The local 135-method development suite, 27-method owned suite and 18-method collector suite are in `evidence/owned-ci-inputs-20261201-fadf/`. Those results remain distinct from the hosted results below.

## Observed scoped hosted results

| Gate | Tested source | Original job/run | Observed result |
| --- | --- | --- | --- |
| Original namespace and funded native evaluation | #1053 `48ead95f` | [Run 46576378227](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576378227), native job 142399824556 | Namespace passed; actual Rust 1.95 build and original native paid test passed; model mismatch, rehashed CPU-cost mismatch, and coordinated raw-timeval mismatch refusals passed; paid readback returned zero. |
| Paired acceptance with restored tracked ZIP input | #1054 `ad2732aa` | [Job 142400471322](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584035/job/142400471322) | 135 development methods plus 67 PFT methods passed. All four new duplicate task/input controls passed. The f311 archived ZIP regression ran successfully. |
| Aggregate owned process controls, head | #1054 `ad2732aa` | [Job 142400470523](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576583996/job/142400470523) | 240 methods passed, including the original exact 27 owned and 18 collector counts; no skipped or expected-failure substitution. |
| Aggregate owned process controls, prospective merge | `0f4d6548a99e925042fdff438e71dcd243c9dd95` | [Job 142400470915](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576583996/job/142400470915) | Same 240-method scope passed after source-parent and merge-tree checks. |

All eight jobs in owned-process run 46576583996 succeeded, including macOS, Ubuntu x64 and Ubuntu arm head/merge cleanup lanes. This new macOS success does **not** explain or repair the older `os.killpg` PermissionError at base job 142376129752. The complete old failure log is retained alongside the new results.

The fresh native run belongs to `48ead95f`, not to the older successful `ffc45b1` run and not to the later evidence-only commit. Native build wall time was 199,042,639,565 ns. This is a build observation, not a training-speed result.

## Original native archive and authority limits

`NATIVE_48ead95f.zip` is the complete original Actions artifact 15453810244 from run 46576378227:

- Original ZIP size: 8,645,110 bytes.
- SHA256: `310db86f477cc5b931f109f2cca611bd989f7eb5c53a049fe733d08a8073aeaf`.
- Git blob: `11d44372477b6a4a5b53aa26dd65323ca89fe47d`.
- 2,894 ZIP entries, 27,205,425 expanded bytes.

The first ordinary download timed out after 150 seconds. A subsequent read-only ranged download checked every Content-Range and chunk length, then checked the complete archive against GitHub's published digest. It completed successfully; the timeout is not erased. ZIP member names, types, encryption flags, counts and expansion bounds were checked before selected JSON records were read. The complete archive retains the original file bytes. `SELECTED_NATIVE_READBACK.json` contains parsed convenient readbacks plus the SHA256 of each original member; it is not presented as the original member serialization.

The four-example paired execution recorded 10,113,702,000 CPU ns and 9,063,210,319 wall ns. Rust reconstructed the exact integer cost relation from the supplied caller wait4 bytes, refused the tested mismatches, and observed a development fee. The retained original records still declare:

- `new_training_executed=false`, `independently_authenticated_users=0`, `useful_learning_reward_qualified=false`.
- `actual_consumer_use_verified=false`, `learning_improvement_bonus=false`, `chainwork_awarded=0`.
- `execution_authenticated=false`, `raw_wait4_provenance_authenticated=false`, `physical_costs_verified=false`, `cost_completeness_verified=false`.
- `dependency_runtime_closure_verified=false`, `payload_site_startup_authenticated=false`.
- `consensus_credit_authorized=false`, `production_activation=false`.

Passing consistency and refusal controls does not turn unauthenticated source statements into proof of independent users, useful learning gain, external final use, complete physical cost, or public consensus authority.

## Failed and unfinished integration gates remain visible

At the retained approximately 05:08 UTC snapshot, #1053 had 74 check runs: 48 success, 11 failure, 14 in progress and 1 skipped. #1054 had 70: 46 success, 7 failure, 16 in progress and 1 skipped. These are time-stamped observations, not a claim that the remaining jobs settled. Full check snapshots are retained in `CURRENT_CHECKS_1053.json` and `CURRENT_CHECKS_1054.json`.

The #1053 paired failure (job 142399772315) and owned-count failures (142399771543 and 142399771850) are retained. #1054 repairs the missing tracked ZIP checkout and the stale 21-versus-27 exact count without dropping tests or relaxing skip gates; its fresh scoped lanes passed.

The broader #1054 failures are not repaired by those workflow corrections:

1. `retained-pressure-failure`, job 142400471739, cannot retrieve historical artifact 11531476198 from run 37730166589, whose required source is `560d44ac28fee7b073d1740e372839ab52f057b6`. A different pressure run is not a substitute. Existing missing-artifact records remain at `evidence/pon-native-profile-closure-20261107/ci-source-pin-repair-v1/`. No recovery is claimed.
2. Cross-architecture cost jobs 142400472018 and 142400472041, plus three service-model jobs 142400471949, 142400471818 and 142400471778, report original from-zero host-controller `systemd_run_exit=1`. The complete logs are retained for root-cause investigation. Later service-model Rust controls report 288 passed, 0 failed, 2 ignored; expected panic fixtures are not reclassified as failed tests, and passing later tests does not erase the controller failure.
3. CodeQL export job 142400472031 failed because analyses/checks did not complete and stabilize by the existing deadline. No acceptance window or analysis scope is reduced here.

A subsequent original-artifact readback narrowed the x64 from-zero failure: all five named Rust tests passed, host errors were empty, and the original validator rejected `CONFIRMATION_TARGET`. In the unchanged four-second window, the attack-free phase confirmed one transaction in 2,860,813,096 ns; the 16-worker pressure phase confirmed zero after 482 completed false calls. `invariant_target_met=true`, `no_attack_accepted=true`, and the receiver remained a valid honest prefix, while `finite_target_met=false`. This is an unmet business acceptance target, not evidence that the runner lacked systemd or namespace facilities. `FROM_ZERO_X64_ad2732.zip` retains original artifact 15454121615 in full (10,310,104 bytes; SHA256 `b93a8108f132c9fac302ded32ebf9b11e9f694615c49ac7ffbbd7f80b4055c31`), and `FROM_ZERO_X64_READBACK.json` binds the relevant original members and scalar observations. Root-cause work remains separate from this evidence-only commit.

The candidate target branch was unprotected and applied rules returned an empty list. This permits no claim that all checks passed. No self-approval, merge, main update or activation occurred in this evidence publication. The repository also has automatic branch deletion on merge enabled; preserving the candidate stack avoids that side effect.

## Main remains explicitly unaccepted

At default main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`, all 18 M00-M17 rows report native components and executable contracts, while all 18 report `native_product_integrated=false` and `independent_accepted=false`. Consensus mainline still has `runtime_implemented=false`, `work_profile_qualified=false`, `active_consensus_implementation=null`, and production/testnet/release flags false. `MAIN_FLAGS.json` records the exact paths, Git blobs and selected values. These candidate CI observations do not modify those main-branch declarations.

## Reproduction and retention

`JOB_LOGS.tar.gz` retains 15 complete decoded job logs without trimming or newline normalization. `JOB_LOG_INDEX.json` provides each original job URL, exact decoded UTF-8 byte length and SHA256, plus concise error and host-controller observations. The gzip and tar timestamps are deterministic; the archive is a lossless packaging of received text, not a claim to original GitHub compressed transport bytes.

`OBSERVATIONS.json`, `SCOPED_RUN_JOBS.json`, `PR_SNAPSHOT.json`, `BRANCH_RULES.json`, and `FILES.json` bind the readback to the observed sources and archived bytes. Repository preflight and staged whitespace validation were performed for this evidence-only addition; no test suite or expensive native build was repeated merely to create this evidence commit.
