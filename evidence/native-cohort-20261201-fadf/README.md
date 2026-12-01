# Original native cohort: eight confirmation failures, two history expirations, two history passes

This is a readback of twelve original GitHub Actions artifacts, not a new native run. The exact head is `ad2732aac49280915bf4745cf0b392c1682d77a6`; the prospective merge is `0f4d6548a99e925042fdff438e71dcd243c9dd95`. They are distinct commits with the same tree `8039b13098f3ae31446b95df487b328d466d63f1`. Original before/after source checks and Host observations were retained. Host error lists are empty for all twelve artifacts.

## Eight failures of the unchanged four-second business target

All eight lanes pass the five named native refusal/control tests but fail the original manifest with exactly `CONFIRMATION_TARGET`. Their attack-free phase confirms one transaction; the sixteen-worker pressure phase confirms zero before its unchanged four-second deadline and returns `PUBLIC_REQUEST_DEADLINE`. Invariant checks remain true and no attack is accepted. The controller and native child both execute and report the failed predicate; these are not missing-systemd or missing-cgroup setup failures. The six-successor confirmation rule and original quarter-core Host budget have not been relaxed.

| Artifact | Exact job | Source | Baseline confirmation ns | Pressure confirmed |
| --- | --- | --- | ---: | ---: |
| 15453278608 | [job 142400472041](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584061/job/142400472041) | head | 1981989119 | 0 |
| 15454027986 | [job 142400471818](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400471818) | head | 1887286964 | 0 |
| 15454121615 | [job 142400472018](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584061/job/142400472018) | head | 2860813096 | 0 |
| 15454790734 | [job 142400471778](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400471778) | prospective merge | 1886065975 | 0 |
| 15454911930 | [job 142400472371](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400472371) | prospective merge | 1988783535 | 0 |
| 15455040444 | [job 142400471949](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400471949) | head | 3198134586 | 0 |
| 15456493527 | [job 142400471882](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584061/job/142400471882) | head | 3391201293 | 0 |
| 15457112362 | [job 142400471935](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584061/job/142400471935) | prospective merge | 3301796785 | 0 |

## Four original 4105-block history executions

The original native selector is `actual_v3_long_chain_public_full_sync_reopen_and_corrupt_index_refusal`. The 4105 blocks, four renewals, 1024-row SQL page cap, independent verifier and 1800-second listener lifetime are unchanged.

| Artifact | Exact job | Original outcome | Evidence |
| --- | --- | --- | --- |
| 15455094427 | [job 142400471876](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400471876) | ARM64 pass | 4105/4105 confirmed; four renewals; corrupt active index reopen refused; listener 1501194349095 ns, stop requested after completion |
| 15455961510 | [job 142400472329](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400472329) | ARM64 pass | 4105/4105 confirmed; four renewals; corrupt active index reopen refused; listener 1498408378632 ns, stop requested after completion |
| 15456337577 | [job 142400472476](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400472476) | x64 failure | 2702 successful import returns; listener lifetime_expired at 1800000190360 ns; next history RPC Connection refused |
| 15456855697 | [job 142400472335](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584058/job/142400472335) | x64 failure | 2825 successful import returns; listener lifetime_expired at 1800001028670 ns; next history RPC Connection refused |

Successful import returns are not durable committed-block counts: the x64 failure records deliberately retain `durable_committed_blocks: null`. The ARM observations establish those two native gates at their actual bytes only. Their original summaries still report `independent_accepted: false`, `hardness_accepted: false`, `public_network_ready: false` and `production_activation: false`. All executions are same-operator loopback. Architecture differences are observations, not a quantified causal speedup.

## Preserved evidence and limits

`NATIVE_COHORT_ORIGINALS.tar.gz` contains 72 selected original files with unmodified bytes, names prefixed by provider artifact ID. `NATIVE_COHORT_READBACK.json` maps every member to its size/SHA-256 and records the complete provider ZIP identities, source commits, native failures, controller exits and history outcomes. `PROVIDER_ARTIFACTS.json` retains the original API metadata, including provider digests and run identities. `COHORT_VERIFICATION.json` records exact membership, hash and grouping checks. Four complete decoded job logs retain both x64 history errors and head/merge protocol failures.

This small bundle does not contain all twelve ZIPs or seven other full F0 reports. The original x64 cost ZIP and its full report remain in the parent qualification evidence, and every other source ZIP is identified by its provider digest. This membership limit is explicit rather than representing selected summaries as complete archives.

The accompanying current-check snapshot was read at 2026-12-01 05:51:57 UTC: 70 checks, 53 success, one skipped, twelve failure, four in progress. The twelve red checks comprise these eight F0 failures, two x64 history failures, the retained CodeQL stabilization-deadline failure and the separate missing historical pressure artifact. Two ARM history successes do not close the other lanes. No deadline extension, reduced test scope, replacement historical artifact, production activation or useful-work reward is authorized by this readback.

The preceding detailed x64 pressure analysis is retained in [ORIGINAL_PRESSURE_READBACK.md](../paired-qualification-20261201-fadf/ORIGINAL_PRESSURE_READBACK.md). Existing refusal-cache CPU scopes overlap their parent dispatch scope; this cohort makes no claim that recorded costs can simply be removed.
