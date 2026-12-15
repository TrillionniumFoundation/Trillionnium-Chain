# Bounded release-member scheduler: retained component evidence

This record binds the optional scheduler to c7d2fe849d0b37bc3ad95239efc2b9b5f7e1f685. It preserves successful observations, preparation failures and cloud non-dispatches. Production activation, whole-chain PQ qualification, WAN availability, model learning and ordinary Hepta FinalUse remain unqualified.

## Fixed experiment and denominator

Runtime desktop completed six alternating AB/BA pairs: 12/12 trials and 24/24 cold/warm phases passed the component checks. One Rust 1.95 release executable ran both arms. Every phase consumed all 4,194,304 F32 weights through the original typed loader and matched all 2,048 binary64 outputs bit for bit. The fixture has five members, 21 unique chunks and 16,777,837 payload bytes, including 16 MiB of synthetic dense-operator weights.

| Pair | Order | Cold B/A | Warm B/A |
| --- | --- | ---: | ---: |
| 1 | AB | 0.815041219101 | 0.997204428719 |
| 2 | BA | 0.774278698971 | 1.058273801874 |
| 3 | AB | 0.789914963257 | 0.950652151496 |
| 4 | BA | 0.809054557106 | 1.041337287120 |
| 5 | AB | 0.892352982347 | 1.019019850378 |
| 6 | BA | 0.774095035032 | 0.948556082421 |

The median of the six paired cold ratios is 0.799484760182; all six cold pairs improved. The paired warm median is 1.008112139549. Original thresholds were cold median <= 0.90, at least five cold improvements, and warm median <= 1.10. Warm regressions in pairs 2, 4 and 5 remain visible. The frozen summary passed 404/404 checks. A separate reviewer independently checked 265 identities, fields and arithmetic results without calling that summarizer.

The sequence was fixed, not randomized. CPU load and OS cache were uncontrolled. Fetch CURRENT checks also decrease from five to two; this is not a pure socket-concurrency comparison. No p-value or measured Amdahl serial fraction is inferred. B retains the original receiver/source budgets, absolute deadlines and full-version verification. Its four-MiB cap covers private ChunkStaging payload, not RSS; actual peaks were 2,097,152 payload bytes and two active members/peers. All cold phases recorded 16,792,873 receive bytes and 18,163 send bytes. All warm phases recorded zero transport after sources stopped.

## Exact artifacts

| Artifact | SHA256 |
| --- | --- |
| Eleven-file implementation manifest | `6bd06da4afb8bb7e01fb17b9d9e43ab99ad0cca1410edda2b8d2829c9c2673f4` |
| Actual release executable | `39966b959e6b28255ab2820292d3a018b08345e09c6bd6e1f5bbf575d3e11e12` |
| Raw result.json | `4533a021fb4ba9f0e40946ae6116bccc87668c00ad4a69d860c3663ba6d2e97f` |
| Raw native stdout | `14227ea640817ca05f82a9b8ac7e8d2cd5edddccf63997d7a3543e99a19f5e10` |
| Original fourteen-artifact archive | `cde3aed4c1c4506df0c1add582280b8dddf4e63bad2d20d8bcdb42464f4af689` |
| Independent summary | `be8e2c28c9401735294e3467ad0b9419e4a22576ddab34c8c2399134916c8ba2` |
| Retained archive below | `2b0d4a4e6b211e078e7ec4667537d1ab3da7c56fe0195a3f4158ee9f4ceb6910` |

The [complete retained archive](retained-evidence-v2.zip) contains the original fourteen-artifact experiment archive and its 38 command-stream logs, raw Runtime observations, byte-identical local summary recomputation, the independent 265-check review, prior source gates, worker/source preparation, resource reasoning and unsuccessful attempts. Its internal `archive-manifest.json` pins every included file. The [machine summary](independent-summary-v5.json) retains every pair, check and false qualification claim. The [conditional throughput analysis](CONDITIONAL_THROUGHPUT_ZH.md) distinguishes counted source operations from physical I/O, CPU measurements and unmeasured scaling assumptions.

## Retained failures and non-dispatches

| Observation | Outcome | AB trials |
| --- | --- | ---: |
| ROG source gates v1 | sha2-asm temporary quota failure before new Rust tests | 0 |
| ROG source gates v2 | Exact release compile, 3 normal cases, strict DA Clippy and package format passed | 0 |
| Desktop v1 | Checkout timeout before native execution | 0 |
| Desktop v2 | Original unknown action reconciled under its original key; runner absent, process failed before native execution | 0 |
| Desktop v3 | Original/overlay preflight passed; online Cargo graph request timed out | 0 |
| Source preparation v4 | Local clone lacked promisor objects; preparation failed | 0 |
| Source preparation v5 | Genuine independent worktree/index; original 2,518 files and 44,105,321 bytes verified | 0 |
| Colab request v2 | `COLAB_RUNTIME_NOT_TASK_OWNED`; provider dispatch count zero | 0 |
| Kaggle evaluation | One HTTP_ERROR and two AUTH_INVALID accounts; no experiment dispatched | 0 |
| Desktop v5 | Offline 183-package/26-member graph, three normal cases and fixed AB experiment passed | 12 |

Historical files under `historical-proposal/` retain their original UNKNOWN/draft labels; later reconciliation and v5 observations supersede them without rewriting history. Cloud refusals are not relabelled as local success. Source-only verification did not claim all 46,080 repository paths or whole-repository test qualification.

## Scope of publication

The benchmark binds eleven frozen implementation/test files and the selected Cargo input closure. Later documentation, generated inventory and current-correspondence changes require separate exact-candidate gates; publication cannot enlarge the benchmark scope retroactively. The API remains explicit and optional, with no default enablement or change to consensus, wire identity, signed authority or stored schemas.

Source-level resource reasoning and three normal controls are not complete adversarial or termination proofs. Synchronous CAS/hash/full-readback still occupy the shared receiver thread. WAN throughput, independent custody, durable full-model retrievability, chunk swarming, real model loading/learning and ordinary Hepta FinalUse remain open.
