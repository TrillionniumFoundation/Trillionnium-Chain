# Active replacement service during M09 and M12 recovery

**At height 109 a fresh observer verified the complete replacement service, recovered 48 previously executed payments for the older term and read the same two versions again after reopening.** An independent copy repeated the recovery. At height 110 a separate ordering requirement became visible. A shared catalog member had to remain protected until both roots retired. Persisting the first successful root's exact owner anchor before exit enabled a clean continuation.

Public V10b candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The experiment linked the ordinary candidate libraries. The schedules, receipt collector, comparisons and checkpoint policy belong to this local development fixture.

## The two clocks

The two service windows are [20,100) and [98,110). Each service includes two version roots, seven distinct catalog objects and 78 provider slots, billed under 87 separate native Tasks. The development sponsor funds both terms in advance. All content, identities and balances are synthetic.

For service at height h through a horizon u, the [native service set](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_retention/inventory.rs#L203-L224) requires acknowledged duties covering **start ≤ h < u ≤ end**. The [root owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L76-L91) retires an active root at h ≥ end. Each of the tested payment inclusions precedes the corresponding monetary Task deadline.

For a storage Task, the [payment predicate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L539-L561) requires a Positive outcome. The [payment event checks](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1711-L1749) separately bind the observed payment to the original source, subject, amount, recipient and maturity. [Resource recording](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1192-L1226) takes a local outcome and measurement. It cannot independently certify an entire lease. This fixture follows the earlier [catalog handoff](../cell_v10b_catalog_handoff) and reports a full term only after the planned service and retirement. On that schedule a single term cannot be both active and already reported complete. This is a fixture policy. A universal protocol prohibition on all earlier monetary payments does not follow from these methods.

## One joint snapshot

The producer served both generations at heights 98 and 99. At 100 it retired the original generation and recorded its 87 outcomes. It continued serving the replacement through 109. The 54 original acceptances at heights 101–109 each followed a matching receipt transaction. Only the first six reached M12 before the producer deliberately exited. A copy of the stopped source held 220 files and 15,292,567 logical bytes, including the original SQLite journal file, WAL and SHM.

| Height-109 cohort | Tasks | Development units | Receiver action |
| --- | ---: | ---: | --- |
| Old, paid and already recorded | 6 | 3,690 | Reobserve the exact original payments |
| Old, paid and absent from M12 | 48 | 44,304 | Verify on the active branch and append each observation once |
| Old, retired with escrow outstanding | 33 | 37,543 | Leave the native reservations intact |
| Replacement, active with escrow outstanding | 87 | 85,537 | Verify funding and serve the pinned plan |

The two paid groups total 47,994. Remaining Task balances total 123,080. Together they account for 171,074 in original reservations. The nine blocks charged 37,044 in fees for 108 transactions. Recovery held all seven measured account balances fixed. The observer scanned 474,192 encoded bytes per height-109 pass back to the trusted height-100 block. The 48 appends advanced M12 from sequence 789 to 837. Reopening confirmed all 54 paid effects, with no new debit, refund, budget closure or service grant.

The observer recovered 174 associations by joining native storage descriptors to archived target receipts, completed-effect readbacks and actual funding sources. It used no application Task, subject, payment roster or seed files. Both CRP1 plans, original catalog pins, provider stores, version metadata, model and environment commitments, service windows, development identities, current chain state and the M12 file group remain necessary. The issuance fixture still uses its known role order. The recovery path never decodes a Task index from a claim or budget. The independent verifier uses the public producer schedule to cross-check every association.

The initial inspection, recovery and confirmation each started a new process and a cold receiver cache. An independent receiver performed one more recovery at the same height. All four readings matched the last producer reading exactly. Each used all 78 slots over 13 distinct chunks, charged 203,244 input bytes, 334,522 reconstruction bytes and 262,556 cache bytes, and produced 131,278 source bytes. A read-only reopen verified parent and child lineage under the service horizon of 110, reserving 14 chunks and 131,312 payload bytes across two scans. The counters describe overlapping work. They do not measure network bandwidth. The active block was `3fff70111f58be598921da4f9b4bc78afb4f8b02e7a84fd6ea96f5d1750f05f7`.

## Expiration and orderly continuation

A new empty block advanced this fixture to 110. It deliberately omitted the additional six payments in the earlier control. All 120 outstanding Tasks remained reserved. No service read ran at 110. The incoming inventories showed expired roots before retirement. This experiment made no new resource claim for the second term and left all 174 budgets open.

Three distinct operational conditions were observed.

1. **Acquisition completeness.** The first recorder missed the 36 replacement shards originally admitted one at a time during partial handoff. Its 8,832-byte archive failed the 11,136-byte completeness gate before any receiver ran. `first-check.json` preserves this stopped attempt. The corrected recorder saved the native return values at those additional 36 calls. A fresh producer repeated all seven stages with identical public response digests. No missing acknowledgment was fabricated.
2. **Shared member lifetime.** Processing one root and then its objects encountered the native protected-duty refusal. [The member owner checks every referencing root](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L134-L176). The two roots share one 4,096-byte reserved object. The first root transition had succeeded, but the original observer saved the pin only at the end of the batch. Reopening that copy stopped at the fixture's exact-pin assertion, with the live anchor at generation 5 and the saved anchor at 4. Native catalog open had returned before the fixture assertion. That copy was left untouched. Automatic repair of this stale application pin is unresolved.
3. **Ordered retirement and fresh pin.** A separate copy of the same stopped height-109 source reproduced all 48 appends and the same empty height-110 block. Two receivers then used the same height-110 starting checkpoint. One retired both roots before retiring any members. The other saved and read back the new catalog pin through the existing inventory helper after retiring only the first root, then exited. The second reader accepted the exact generation-5 pin and completed the remaining work. The checkpoint is an ordinary application file. This test covers successful persistence across process exits and makes no claim about atomicity between an owner commit and the next pin write.

| Catalog step | Generation | Protected roots | Occupied bytes | Occupied solely by retired roots |
| --- | ---: | ---: | ---: | ---: |
| Before expiry processing | 4 | 2 | 151,552 | 0 |
| First root retired and pin saved | 5 | 1 | 151,552 | 73,728 |
| Both roots and all members retired | 6 | 0 | 0 | 0 |

The direct and checkpointed final responses matched field by field after reopening, including the chain, every historical payment, both catalog inventories and the complete M12 report. The journal root remained `3db34ce92528415c7c5cc8daf6f48fb450d70682b5460e879100291aeee70ea5`. A logical retirement makes no assertion of secure erasure.

**Runner incident.** The external runner lost its terminal receipt after it had recorded the first-root child response. Its unit was confirmed inactive before any continuation. The last confirmed response, generation-5 pin and intermediate files were preserved. `continue_sample.py` checked the saved prefix and binary and copied the stopped stores to a separate directory. Two measured native processes there completed retirement and verification. Unconfirmed work received no success credit. This incident was unplanned and supplies no evidence for power-loss recovery.

## Reproduction and cost

From this directory with the public sibling experiments present, use standard Python 3.11 or later.

```sh
python3 -B check_active.py
```

The verifier independently reconstructs the two plans, the original per-Task receipts, generation anchors, active packet order and costs. It compares every account and budget at each relevant boundary. Response parts use Base64 over zlib. Repeated long strings use a table from the earlier public catalog records and newly encountered strings. After decoding, every successful native response must match its own full JSON digest. The earlier control provides the unchanged starting fields for the deltas.

| Measured phase | Successful children | Wall s | CPU s |
| --- | ---: | ---: | ---: |
| Corrected producer | 7 | 97.231 | 97.173 |
| Initial recovery through the empty block | 4 | 56.798 | 56.748 |
| Direct copy from height 109 through retirement and recheck | 4 | 71.237 | 71.214 |
| First-root save, continuation and recheck | 3 | 47.250 | 47.227 |

Timings include startup, native owner queries and observer instrumentation on one host using tmpfs, nice +10 and one worker. Compilation, copying, the separate initial recorder attempt, two rejected operations and unknown runner time are excluded. The direct and checkpointed rows cover different work. These observations give no speedup estimate. They measure height-based service opportunities, not continuous delivery during process downtime. Cross-operator availability, CPV4, FinalUse, production model quality and finality remain outside this experiment.

To reproduce from a fresh workspace, use the [public catalog build instructions](../cell_v10b_catalog_handoff/README.md) with Rust 1.95.0, locked offline libraries and the pinned candidate. Set `V` to the absolute candidate checkout and `DEPS` to the corresponding test-profile dependency directory. Pass the same optional `--cargo "$W/libs.jsonl"` to both commands if the dependency paths come from a new build. The recorded run reused the pinned libraries.

```sh
set -eu
W="$(mktemp -d)"
export TMPDIR="$W" RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
(cd "$V" && bash scripts/project-preflight.sh --audit)
nice -n 10 python3 -B finish_active.py --candidate "$V" --deps "$DEPS" \
  --work "$W/work" --out "$W/out"
python3 -B check_active.py --candidate "$V" --deps "$DEPS" \
  --work "$W/work" --records "$W/out"
```

The outer driver expects the protected-member refusal and stale exact-pin stop. It keeps the failed copy separate. Its standard path performs the voluntary first-root exit and continues without the runner incident. The extra continuation helper documents only the retained incident path. Use a new work directory for each run.
