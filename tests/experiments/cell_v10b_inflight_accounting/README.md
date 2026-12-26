# Native reconciliation when the target or payment already exists

On one new synthetic V10b chain, a **physical version acknowledgment**, a **physical shard acknowledgment** and two **already executed payment batches** survived orderly process stops before their dependent M12 records were complete. The same Task and effect identities resumed through the unmodified native APIs. The run finished with 174 settled Tasks, 92 cold reads, 150 blocks and the same terminal balances, complete payment history and M12 sequence as the uninterrupted [catalog control](../cell_v10b_catalog_handoff/README.md). This is a local functional comparison. It confers no independent storage guarantee, model-use grant, payment authority or production approval.

## New boundaries

[The earlier partial plan](../cell_v10b_catalog_handoff/README.md) ended between completed slot effects. [The catalog exit test](../cell_reconcile_exit/README.md) examined the physical owner separately. This experiment stops inside two individual native effects and between actual chain settlement and its local observation. It follows the same Task indexed 86 (second original TCA3 root) and Task indexed 0 (first original CSP1 shard) from on-chain reservations through reconciliation, active service, retirement, payment and terminal journal closure. Indices address this synthetic Task array, not global identifiers.

| Height | Orderly stop | Persisted evidence | Unmodified continuation |
|---|---|---|---|
| 20 | After both TCA3 catalog ACKs and all seven member completions | Catalog epoch 4, two active roots, 131,278 initial copy bytes. Nine M12 claims at sequence 35, only Task 86 pending | Remove raw seeds. Recover with an empty CAS. Root returns Pending then Done, all four member references return Done. Sequence 36. No additional physical copy or repair |
| 20 | After the first CSP1 physical ACK | Original descriptor, provider and 96-byte shard readable. Ten claims, only Task 0 pending, sequence 39 | Empty CAS, same receipt. Pending then Done, 96 initial copy bytes and zero repair bytes. Sequence 40 |
| 101 | Six ordinary payments already in the active block, before recording the batch in M12 | All six accepted for 3,690 development units. Local payment observations still zero. Sequence 783, 167,384 units of Task balance remain | Record the original six acceptance IDs through the current chain owner, sequence 789. Repeating Task 0 returns Done with identical balances and counters |
| 115 | Final three original-round payments accepted. Only the first has entered M12 | 87 settled original Tasks. The journal has recorded 85, with 2,462 units outstanding in local observations, sequence 955 | Replay yields Done, New, New for 84–86, sequence 957. Querying 86 again returns Done. Neither an extra debit nor an extra credit occurs |

The initial version reservation charges 1,231 development units, 65,656 bytes and 5,252,480 byte-blocks for Task 86. The initial shard reservation for Task 0 charges 615 units, 4,096 bytes and 327,680 byte-blocks. These commitments persist before and after the two empty-CAS continuations. The full 78-slot call sees one Done and 77 New. The first funded round finishes admission with 87 claims at sequence 348. Three separate staging databases are populated around the pauses and full-plan admission. Each reports 314,347 logical bytes, 86 chunk rows and 85 manifests. Empty-cache reconciliation of one existing target does not remove the cost of starting new work.

The ordinary 36-slot handoff, complete replacement plan and retained parent/child scans continue under the original limits. Both generations overlap at heights 98–99. Cold reads use all 13 bindings and all 78 slots. Their two full TCV2 scans reserve 131,312 payload bytes per request. All 526 transaction entries (174 reservations, four fee floats, 174 proofs, 174 acceptances), all 150 active tips and all seven tracked balances match the independently checked reference trajectory. Gross transfers total 171,074 test units and tracked transaction fees total 193,466. The journal reaches sequence 1,218 and stays there across the last separate-process readback.

## Implementation and limits

The public candidate is `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. All extra observer sources live outside it. [base.py](base.py) copies the tracked public `trillionnium` and `config` inputs into a new directory after checking the candidate and every file against its Git object id. [pause.patch](pause.patch) adds only two test-specific early returns in that disposable copy. They follow the existing TCA3 and CSP1 physical success paths, immediately before the root or shard target-receipt completion. The harness expects the exact pause reason, persists the application pins and Task lists and exits normally. The Node library has no ordinary pause switches at these internal points. This instrumentation is a development observer, not an upstream API change.

Only `pause-root` and `pause-slot` use that isolated library. **All 16 other processes use the unmodified candidate**, including both resumes and both payment stops. Each process reopens the Node store and M12 database. Scratch CAS directories are replaced between processes. Persistent catalogs, provider directories, CRP1 files and their owner pins stay in place. The branch is not advanced across a recovery boundary until the original work has been rechecked. Application-side Task, subject and payment IDs are retained on local storage for orderly restart. Loss of those identifiers, interruption during application-file writes, a crash, an unavailable original target, reorganization or loss of a provider requires separate evidence.

The ordinary [M12 owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1041-L1137) distinguishes a new intent from pending and complete replays. The [version](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs#L289-L332) and [shard](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard.rs#L149-L194) adapters reconcile the matching target on restart. A receipt is accepted here only after the real target exists and is readable. The [payment recorder](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1227-L1304) observes a previously executed transaction. The observer also invokes the separate chain recheck. Development fees and transfers are real state transitions on this isolated fixture. No real-world money, private accounts, production keys or network endpoints are used. Neither a positive resource report nor a completed monetary transfer establishes service outside this trace, CPV4 or FinalUse.

## Offline review

Keep the adjacent [catalog control and its public dependencies](../cell_v10b_catalog_handoff/README.md). From this directory use Python 3.11 or newer.

```sh
python3 -B verify.py
```

The 18 processes execute against a fresh chain, including every unchanged step. To avoid storing repeated public data, the controller records the SHA-256 digest of each **new complete canonical result**, and references an earlier field only after comparing its canonical bytes to the new result. Each `records/*.txt` is a base64 zlib JSON object of all other fields. `metadata.json` lists the exact borrowed fields, new result digests, binary identities and process elapsed times. [verify.py](verify.py) verifies the pinned earlier fixture and its independent arithmetic, reconstructs the canonical results, checks every new digest and matches the split phases to the uninterrupted trajectory. It also recomputes the two receipt IDs, target contents, resource charges, pending counters and monetary gaps. No saved raw transaction, mutable database or key material is distributed.

## Fresh local trial

Use a separate public Linux checkout `V` at the exact candidate, a local Rust 1.95.0 toolchain, GNU patch and cached locked dependencies. Each build has its own target. Run from this directory.

```sh
set -eu
W="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  nice -n 10 cargo build --locked --offline -j1 -p trnm-pon-node --lib \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
nice -n 10 python3 -B base.py --candidate "$V" --work "$W/cut"
nice -n 10 python3 -B run.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --cut "$W/cut" --work "$W/driver" --temp "$W" --out "$W/out"
python3 -B verify.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --cut "$W/cut" --work "$W/driver" --records "$W/out"
```

The observed run reused the previous candidate's locked ordinary libraries without `--cargo`. It used one native Node worker with nice +10, a requested CPU ceiling of 110% and a 2 GiB memory ceiling. A first setup attempt using Git archive could not resolve unrelated objects in the offline partial clone. Explicit path and object checks allowed the public inputs to be copied locally. A launch guard fired before the pilot had finished writing its metadata. No full run began at that point. After a separate height-20 rehearsal, the full run used `--reuse` with those already checked binaries and a fresh state directory. Timings describe process runs with different build settings and are unsuitable for comparing throughput.
