# Reconciling a retained growth chain after its Task rows disappear

One development generation, 87 storage duties, 32 consecutive PGH2 blocks after a durable checkpoint. At restart the active Task table held **zero rows**. An application reader recovered 34 executed payments and classified 53 returns to the sponsor. The direct and interrupted paths ended with identical M12 journals, including the journal root. No transaction was resubmitted.

This is a local adapter on public V10b candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. It uses ordinary native APIs with synthetic data, no protocol edits and no external transport.

## Procedure

The first 20 blocks and original catalog match [the earlier control](../cell_v10b_catalog_handoff). The generation holds two TCA3 roots, seven members and 78 CSP1 slots under one CRP1 plan. Complete cold lineage reads succeeded at heights 20, 50 and 99. At 100, after ordinary retirement, the fixture records Positive Storage for the contractual 798,960 reserved bytes and 63,916,800 byte-blocks. It closes all 87 local budgets. This tests a nominal resource charge and three samples, without establishing uninterrupted service.

The application saves the current block ID and height at that handoff. Its separate execution child makes ordinary receipts, acceptances and cancellations, records only the first six payments and lets deadlines run. It exits voluntarily before saving any application payment list. Two isolated copies of this stopped development history start with the same closed journal and empty application receipt list.

The reader has no input for a payment block, a transaction ID, the current height or the generator's schedule. It reads the saved Task roster, subject identities and checkpoint. It finds the current tip and walks `growth_packet` parent links in reverse, checking block IDs, consecutive heights, network and parameters. The complete route must reach the saved ID before any observation is appended. The local scan allows at most 64 blocks and 8 MiB of encoded packets. A separate eight-block trial stops incomplete.

The forward pass decodes ordinary Task envelopes and matches each operation to its task, sender and output. It compares the entire roster against the checkpoint and every subsequent `growth_working` state. It also reads the sponsor and six provider balances with `growth_account` at each of those 33 points. Every charged fee, credit, return and remaining escrow must balance before recording any payment. These reads use retained native history on a stationary development chain.

### What the reader found

| Terminal evidence | Tasks | Principal | Native M12 payment |
| --- | ---: | ---: | --- |
| Acceptance of a provider receipt | 34 | 32,614 | Verified against the native owner |
| Ordinary sponsor cancellation while reserved | 17 | 17,231 | None |
| Reserved through mandatory expiry | 18 | 17,846 | None |
| Receipt submitted, then mandatory expiry | 18 | 17,846 | None |

Half of the 34 proof and acceptance pairs span two heights of separation. The rest appear in the same block. The receipt alone does not establish a payment. The 36 expiry transitions are visible before row reclamation. The 17 cancellation transactions and all expiry transitions reconcile to 52,923 returned units. The sponsor's balance rose by 36,314 after cancellation and acceptance fees. The combined provider increase was 14,778 after receipt fees. Over this window the escrow equation is `85,537 = 32,614 + 52,923`. Total fees are 34,445 for the window and 72,094 including earlier reservations and transfers.

Each complete scan asks `native_payment_observation` about all 34 acceptances before writing. Per-claim `record_native_payment` and `reobserve_native_payment` preserve the original observation anchor even when the current tip has advanced. Six old observations held 5,538 units. The reader filled the other 28, adding 27,076 observed units. M12 still reports 85,537 historical commitments. **Return classifications are external reconciliation evidence.** This adapter has no native M12 refund-entry operation and grants no authority to clear historical amounts. A difference between historical commitments and observed payments cannot by itself identify a liability.

### Restart and cost

| Isolated phase | Blocks | New / Done | Ending sequence | Wall s | CPU s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct completion | 32 | 28 / 6 | 556 | 5.919 | 5.891 |
| Short allowance | 8 | 0 / 0 | 528 | 2.210 | 2.204 |
| Voluntary exit after nine new entries | 32 | 9 / 3 | 537 | 4.574 | 4.563 |
| Resume after that exit | 32 | 19 / 15 | 556 | 5.780 | 5.759 |
| Another cold read | 32 | 0 / 34 | 556 | 5.458 | 5.441 |

Each complete scan re-encoded 1,621,223 packet bytes, including 22,425 bytes of transaction envelopes. The short suffix used 398,625 bytes. The interrupted route therefore inspected 3,641,071 encoded bytes through completion and 5,262,294 including the last cold read. These count the explicit packet walk only. Internal owner traversal, Task reads, account proofs and SQLite work add costs. These are neither physical disk traffic nor network bytes. No scan cache survived. Reopening trades another complete scan for avoiding reliance on a partial classification.

Timings are single observations on one host. They include process startup and response generation. CPU is user plus system time. The trace also includes regular file count, logical size in bytes and allocated bytes for the phase directory after each subprocess exits. Direct completion left 13,260,265 logical bytes. Build products, other copies and host caches are outside that measurement.

### Initial calculation error

The first local reader used a common basic fee of 120 for all three tags. At height 102 the calculated sponsor balance was 20 too low. Its assertion stopped the trial before journal writes. `initial-fee.json` and `initial-fee.patch` retain the diagnostic and the change back to that first calculation. The corrected reader uses the candidate's tag 3 base of 100 and tag 4 and 5 bases of 120, plus one unit per encoded byte. The run reused the same stopped history with fresh receiver directories. Timings in the table cover only the corrected reader.

## Recheck

In the public experiment tree, run `python3 -B verify.py` with Python 3.11 or later. The independent checker rebuilds the fixture schedule, task amounts, fee and balance transitions, terminal evidence, observation order and all budget rows. It compares block IDs, operation IDs and journal roots across the native receipts. It does not reconstruct consensus from raw signed blocks. Records are canonical JSON compressed with zlib then encoded as Base64. The first two phases use exact prior receipts verified by hash.

For a new local run use a separate absolute candidate checkout `V`, Rust 1.95.0 and cached dependencies.

```sh
set -eu
W="$(mktemp -d)"
export TMPDIR="$W" RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  nice -n 10 cargo build --profile test --locked --offline -j1 -p trnm-pon-node --lib \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
for step in prepare recover
do
  nice -n 10 python3 -B observe.py "$step" --candidate "$V" --deps "$W/target/debug/deps" \
    --cargo "$W/libs.jsonl" --work "$W/driver" --out "$W/out"
done
python3 -B verify.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --records "$W/out"
```

The measured run reused pinned ordinary libraries without `--cargo`, one worker, nice +10, requested 110% CPU and 2 GiB memory limits. The reader supports this ordinary Task grammar and a complete retained branch with a known roster. Missing history, unrelated transaction classes and unresolved states require separate handling. Concurrent branch changes, power loss, cross-operator settlement and production authorization remain outside this test.
