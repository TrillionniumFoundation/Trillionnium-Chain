# Native Task settlement across branch changes with live escrow

**The same final active block and identical financial rows can coexist with different M12 journal roots.** In these two histories a payment was first observed at different heights. A separate 615-unit payment changed from accepted to pending, then expired, then became active again when the original branch regained the lead. Recovery never submitted a transaction.

Public V10b candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The experiment used ordinary Rust libraries, a local synthetic development node and seven observed accounts. It extends the [branch readback](../cell_v10b_branch_receipts). Here the switch happens before the Task deadlines, while escrow remains locked and the local budgets have not been closed.

## Common checkpoint

The first generation consists of 78 shard duties, seven distinct catalog members and two version roots. It uses the [history scan fixture](../cell_v10b_history_scan) through the end of physical retention. Both versions were cold-read at heights 20, 50 and 99. At height 100 the original M09 retirement methods ran. Positive resource accounting records the scheduled capacity, not proof of continuous delivery. The retention interval ended and no reader loads retired weights. The still-open settlement records allow payment observations. They do not extend permission to serve or use the model.

At height 110 the development producer had applied 14 acceptances. Seven had M12 observations. The other seven remained unrecorded. Another 66 Tasks still held 65,846 units. After returning its measurements the producer voluntarily exited without an application session save. Separate complete copies of that stopped fixture seeded the direct and switching paths. Neither recovery path receives the task, subject, receipt or model roster files, model descriptions, original seed data or scratch store.

### Recovering the claim association

The earlier control used matching byte positions in budget and claim identifiers. Here the producer derives opaque budget labels from native Task IDs. The new recovery reader never decodes an index from a claim or budget. For each operation it performs the following steps.

1. Obtain the funding claim, storage terms and effect from retained CRP1, CSP1 and TCA3 descriptors. Recheck the original retirement through native owners.
2. Find the **original** target receipt saved when the native storage API returned success. The new local `ack.bin` archive holds 87 pairs of 32-byte operation and receipt IDs, totaling 5,568 bytes. It contains no Task, budget or claim IDs. It is an extra input to this adapter.
3. Call M12 `reobserve_completed_effect` with the actual operation, claim, effect, window and saved receipt. A wrapper forwards the funding request unchanged to the native node and records the returned source key. It never supplies a replacement result.
4. Match that unique source with the native budget report, then validate the Task, provider and amount in the retained branch. The read order is lexicographic by source. The checker translates that order back to the public fixture independently.

The participant identities and generation-7 store configuration are still known. This experiment requires the native stores, retention pins, M12 state, height-100 checkpoint, retained block history and receipt archive. It did not establish a minimum possible backup size.

### Why the journal file group matters

A first integration used an earlier copy list designed for a cleanly closed checkpoint. It included the node directory and only the M12 main SQLite file. The node reopened at the correct tip with the correct balances, but M12 opened at sequence 435 instead of 442. All downstream results from this incomplete copy were excluded. The trial metadata and cost are in `first-copy.json`. A separate setup mistake in the Python source resolver was corrected before that observer could build.

The original stopped history remained intact. A complete copy of the same owner group included the 163,840-byte main file, 65,952-byte WAL and 32,768-byte shared memory file. The recovered sequence was 442 and all seven prior observations were present. This is evidence of a copy-list error on a quiescent fixture. It does not show that each companion file is individually necessary. The rerun from a fresh genesis matched this complete recovery response byte for byte after canonical JSON encoding.

The accepted driver captures every `events.sqlite*` file after the producer exits. Before either copy can advance or append a payment observation, it checks the active height, block ID, balances, M12 sequence and journal root against the producer's last observation. No application writes the database directly. This is not a live backup protocol.

## What changed with the active branch

| Active head | Reserved | Receipt only | Accepted | Cancelled | Held units | Paid units | Returned units |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A 110 | 55 | 11 | 14 | 7 | 65,846 | 12,922 | 6,769 |
| B 111 | 71 | 6 | 7 | 3 | 75,691 | 6,769 | 3,077 |
| B 132 | 0 | 0 | 7 | 3 | 0 | 6,769 | 78,768 |
| A 133 | 0 | 0 | 14 | 7 | 0 | 12,922 | 72,615 |

Accepted and cancelled counts are reconstructed from current ancestry. All Task rows had been reclaimed at the last two heads. The table conserves 85,537 principal units at every point. Refunds are classified from ordinary cancellations, mandatory expiry transitions and the sponsor balance. They are not journal payment entries.

The direct control appended empty maintenance blocks on A through height 133. The switching run grew B from the common block at 105. Equal work left the active head unchanged. When B reached 111 the native switch wrote 11 reorganization steps. Another process reopened B before advancement to 132. The original A tip at 110 was then extended with the same empty blocks as the control. At height 133 it regained the lead with 55 reorganization steps. No payment or cancellation transaction was added by either extension.

Two original fixture Task numbers illustrate the decisions. Recovery uses source keys, not these numbers.

- **Task 3, 615 units.** The proof was recorded at 105 and accepted on A at 107. The owner could no longer confirm the historical payment on B. Its receipt remained live at 111. The reader took no payment action. The Task later expired on B. The accepted operation returned on A and retained its original observation anchor.
- **Task 63, 1,231 units.** The acceptance at 105 was common to both branches but had not been observed at the checkpoint. The switching run recorded it at B 111. The control recorded it only at A 133. No second payment occurred.

| Observation point | Historical credit units | Currently confirmed units | Still unrecorded on active branch | M12 sequence |
| --- | ---: | ---: | ---: | ---: |
| First A 110 inspection | 6,153 | 12,922 | 6,769 | 442 |
| B 111 after one new record | 7,384 | 6,769 | 0 | 443 |
| B 132 after expiry | 7,384 | 6,769 | 0 | 443 |
| A 133 after six records and 87 closures | 12,922 | 12,922 | 0 | 536 |
| Direct A 133 after seven records and 87 closures | 12,922 | 12,922 | 0 | 536 |

The reader never interprets a historical nonconfirmation as proof of nonpayment or as permission to pay again. It checks the explicit state on the active chain. Closure here is a test-driver choice after all outcomes are terminal and all previously recorded payments are active. It does not assert a general protocol requirement to delay closure.

Both final reads preserve the exact same block ID, route, balances, 14 payment identities and all 87 budget rows. Their roots differ. The observation anchor for Task 63 differs, and appending it earlier also changes the local event order. A shared root is therefore too strong as the sole test of financial agreement across these independently observed histories.

## Costs and limits

The common four child processes took 23.240 s. Each complete stopped copy held 12,298,415 logical bytes across 105 files. Single-run costs follow.

| Path | Processes | Wall s | CPU s | Encoded bytes in explicit walks | New maintenance packet bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 4 | 20.256 | 20.230 | 3,821,983 | 1,146,032 |
| Switching | 9 | 40.656 | 40.631 | 6,530,691 | 2,491,351 |

The switching path includes more observations and additional empty blocks. Durations include startup, per-owner checks and output. The two byte measures overlap and exclude internal owner traversal and filesystem traffic. This was an isolated tmpfs run, with a single node worker, nice +10, a requested 110% CPU ceiling and a 2 GiB limit. The run covers normal process exits and reopens. It provides no disk power-loss guarantee, cross-operator finality, general transaction grammar, production authorization or new protocol feature.

## Verification and reproduction

From this directory in the public experiment tree use Python 3.11 or later.

```sh
python3 -B check_open.py
```

The checker reconstructs ACK identities, funded tasks, all active state transitions and account balances, decisions, historical anchors and budgets. The JSON text records use zlib then Base64. For repeated fields, `REF` in `trial_open.py` selects the preceding response and `merge` in the checker reconstructs the full tree before checking its digest. Earlier controls supply the identical funding and first storage receipts. No raw transaction or mutable database is distributed.

For new local observations set `V` to the absolute public candidate path and use Rust 1.95.0 with cached dependencies.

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
  nice -n 10 python3 -B trial_open.py "$step" --candidate "$V" --deps "$W/target/debug/deps" \
    --cargo "$W/libs.jsonl" --work "$W/driver" --out "$W/out"
done
python3 -B check_open.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --records "$W/out"
python3 -B confirm_copy.py --work "$W/driver" --target "$W/copy" --out "$W/copied.json"
```

The measured run reused the target's pinned ordinary libraries without `--cargo`. The last command is an optional extra reopen of the complete stopped fixture. It leaves the source unchanged. The historical diagnostic remains separate in the published files.
