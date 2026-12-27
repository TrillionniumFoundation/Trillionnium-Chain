# Recovering storage identities across genuine growth-chain switches

**Thirty-four historical payments, then seven active confirmations, then 34 again.** The native M12 journal stayed at sequence 556 with the same root and 32,614 historically observed units. The consumer recovered all 87 task-to-effect bindings without the application's task, subject, payment or model roster files.

This uses candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`, one local synthetic development chain and unchanged native libraries. It extends the [32-block scan](../cell_v10b_history_scan) after its direct path has completed. The test constructs valid empty maintenance blocks and lets the native cumulative-work rule choose the active branch. Each stage is a new process.

## Inputs and identity checks

The run copied a closed development fixture containing 100 files and 13,231,103 logical bytes. Only these inputs entered the new instance.

- Native growth node files and the closed M12 journal
- Six generation-7 provider stores, the TCA3 catalog and its retained pin
- The original CRP1 plan and its pin
- A 72-byte checkpoint holding the handoff height and block ID

No task list, subject list, receipt list, roster, parent or child model description, scratch database or seed directory was copied. The new reader obtains each Task ID from an M12 budget's native source. It walks CRP1 slots and roots, checks the original CSP1 descriptors and reopens the retained TCA3 contracts. It checks distinct members across the two roots. The original idempotent retirement APIs recheck completed effects and funding operations under the current anchor. Retirement remains in force. No retired content is loaded or reactivated.

One fixture convention remains essential. Each claim and its budget share an index in the public development ID scheme. The reader checks those type tags and the native owner bindings, then verifies all 87 principal amounts, owners, providers and subjects against the branch scan. The earlier application lists are used by the offline checker only. A general client would need a specified persistent claim-to-budget association and trusted store identities. This result does not remove the retained-chain or checkpoint requirement.

## Two native branch changes

The original history A ended at height 132. The coordinator selected the last historical observation anchor strictly before that tip, height 105. From there it admitted 28 empty blocks on B, heights 106–133. It then extended the retained A tip with two empty blocks, heights 133–134. Only that second builder receives A's earlier tip ID. Each reader discovers the actual active tip from the node.

`growth_activate_with_progress` in `trnm-pon-node/src/store/growth/recovery.rs` keeps the current head for work less than or equal to current work. The fixture uses the same timestamp spacing and the same native maintenance profile. On both competing paths, reaching the old height left the active tip and generation unchanged. The next block changed the active generation by exactly one. The test never sets the active tip through a database edit.

| Transition | Undo / apply | Native step writes | Readback callbacks | Commits |
| --- | ---: | ---: | ---: | ---: |
| A at 132 to B at 133 | 27 / 28 | 55 | 113 | 1 |
| B at 133 to A at 134 | 28 / 29 | 57 | 117 | 1 |

For a change of `n` steps, the observed readback callback count is `2(n+1)+1`. The implementation checks both step and event records including the end of each iterator, then the reorganization record. These are callback counts, not disk I/O counts.

## What still holds on the active branch

| Active head | Accepted | Cancelled | Expired | Current gross | Returns | Window fees |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A 132 | 34 | 17 | 36 | 32,614 | 52,923 | 34,445 |
| B 133 | 7 | 3 | 77 | 6,769 | 78,768 | 7,733 |
| A 134 | 34 | 17 | 36 | 32,614 | 52,923 | 34,445 |

Every row conserves 85,537 escrow units. The fee column covers the interval after height 100. On B, the sponsor balance became 9,935,924. On A it was 9,896,744 before the switch and after the return. All six provider balances were also restored exactly. The working-state Task tables were empty at all three tips.

For **27** earlier payments worth 25,845, the native M12 re-observation returned `NATIVE_PAYMENT_NOT_CONFIRMED` on B. That result alone does not establish a refund. The reader separately checked active Task transitions through expiry, seven account balances and the full transaction history from the saved checkpoint. Those 27 Tasks expired on B. The observed journal records remained intact. Once A was active again, the same operations and historical anchors were confirmed without another payment or a journal append.

One of the seven common acceptances illustrates why filtering by observation height gives the wrong answer. Task index 63 was accepted at 105 for 1,231 units but first recorded by the later observation at 132. Its original acceptance remains active on B. Only six payments had an observation anchor at or below the common ancestor.

## Measurement and scope

Each reader reopens the stores, traverses the active branch and obtains current native payment evidence for all active acceptances. It then asks M12 about all 34 historical credits, including those without current confirmation. Both B and the restored A were read a second time by separate processes. Each repeated response matched its first response exactly.

The five active walks re-encoded 8,363,683 packet bytes in total. The 30 new empty blocks encoded to 1,494,848 bytes. These are overlapping application counts. They should not be added as physical I/O or network traffic. The seven subprocesses took 36.429 s wall time and 36.410 s CPU time summed over one run. The recorded working copy used Linux tmpfs after a free-space check ruled out the shared checkout volume. This verifies separate process reopen on a running machine. Persistent-disk durability, power loss, network propagation, finality and cross-operator agreement remain untested here.

The publication retains an early observer error. The first build referenced a nonexistent root readback field. After that compile correction the first run stopped because it assumed a slot operation was an indexed ID. CSP1 operations instead come from the actual plan. The corrected reader joins on the verified funding claim and retains the complete operation separately. `initial-join.patch` records the change back to that first runtime calculation in the generated observer sources. A fresh copy was used for the successful run.

## Rechecking

In the public experiment tree from this directory, run the Python 3.11+ checker.

```sh
python3 -B verify_branch.py
```

It resolves the earlier control receipts and validates the separate observer records. It independently rebuilds all operation and Task mappings, every balance and Task state transition, active observations and switch counters. It compares the native journal root across all stages. It does not replay consensus from signed inputs. The text receipts contain zlib-compressed canonical JSON encoded with Base64. Repeated responses are pinned by hash without storing duplicate copies.

For a fresh run use the [history scan reproduction](../cell_v10b_history_scan/README.md#recheck) first. Keep that closed local runtime, the absolute public V10b checkout `V`, the temporary directory `W` and the same Rust 1.95.0 environment. The production repository and existing build outputs are never modified. The documented dependency receipts are for a fresh build. The measured run reused the pinned ordinary libraries without `--cargo`.

```sh
nice -n 10 python3 -B follow.py --candidate "$V" --history "$W/driver/direct" \
  --deps "$W/target/debug/deps" --cargo "$W/libs.jsonl" --work "$W/branch" --out "$W/result"
python3 -B verify_branch.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --work "$W/branch" --records "$W/result"
```

Use the stated disposable development fixture only. No raw database, account secret or signed transaction is distributed.
