# Native V10b migration and retained ancestry across processes

**The same four edited F32 elements cost either 4 MiB or 16 MiB of fresh payload.** Four neighboring edits affected one original piece. One edit per piece required the entire Base, matching a replacement of every weight. With only the release identity changed, every piece was reusable and a new member declaration was still required for three files. Equal payloads alone did not establish the selected two-version history.

This study links the unmodified Rust M09 library of candidate **7f00287d4b0a1a6af9bc55d33b002afc1de5556c**. The observed Cargo artifact matches the [original three-mode study](../cell_v10b_three_modes/README.md). No experimental batch method is used. Providers and consumers are independent processes on one Linux machine, with ephemeral IPv4 loopback TCP only. The earlier [storage comparison](../cell_store_disk/README.md) sampled two hosts separately. Neither that comparison nor this experiment measures TCP delivery between hosts.

## Version geometry and cost

The public parent is the prior 16 MiB dense SafeTensors release, generation 2. Its 4,104-byte prefix precedes 4,193,278 F32 values. Four generation-3 children have the same immediate parent model ID in both the model context and explicit TMR1 lineage. Each is paired with the parent in a fresh receiver. They are alternatives and never chained to one another. The environment, rules and tokenizer keep their payloads. Only the runtime retains the same manifest ID across the transition. The model files use the new parent context. BEP52 member indices are resolved from the canonical manifest ordering of each version.

- **Identity** keeps all tensor values unchanged and updates the version declarations.
- **Packed** adds one to each value at indices 100 through 103.
- **Spread** adds one at indices 200 + k × 1,048,576 for k from zero through three.
- **Dense** adds 512 to every value.

Four rounds rotate the child order and alternate which direction runs first. Each variant has four parent-first and four child-first cases. All 32 cold deliveries started with empty stores and used five distinct native source processes. Each delivered all seven pieces, 16,777,336 payload bytes, 16,792,344 client RX bytes and 18,129 client TX bytes. The table shows the **second delivery** into the retained receiver. Forward and reverse values matched in all four repetitions per direction.

| Variant | Reused pieces / 7 | New payload B | Connections | Client RX / TX B | Union CAS logical B | Chunk rows | Manifest rows |
|---|---:|---:|---:|---:|---:|---:|---:|
| Identity | 7 | 0 | 0 | 0 / 0 | 16,779,925 | 7 | 7 |
| Packed | 6 | 4,194,304 | 1 | 4,197,967 / 4,486 | 20,974,261 | 8 | 7 |
| Spread | 3 | 16,777,216 | 2 | 16,791,198 / 17,676 | 33,557,269 | 11 | 7 |
| Dense | 3 | 16,777,216 | 2 | 16,791,198 / 17,676 | 33,557,269 | 11 | 7 |

The 16 edited value bytes in packed and spread describe the footprint of the four F32 fields. Fewer individual byte positions may differ. This API retrieves complete original 4 MiB pieces in 16 KiB BEP52 blocks. For this fixture the incremental weight cost is exactly 4 MiB times the number of changed pieces. A cache storing both versions needs the union of original chunks, all seven distinct manifests, and the logical row charges. One version alone occupies 16,778,896 logical bytes. M09 counted 32 bytes per row in addition to stored payload and encoded manifests. Even identity grows by 1,029 logical bytes. All trials fit the same 48 MiB logical, 64 MiB database, 128 chunk-row and 32 manifest-row configuration.

The result motivates organizing frequently updated tensors by co-change patterns and comparing layouts at equal version and verification budgets. The experiment supplies no smaller-delta protocol, codec, or guarantee for a real model's update distribution.

## What each cycle establishes

The launcher creates two separate publisher processes. Each uses the native packing, TCV2 capture and CTS1 snapshot paths in a temporary source. It splits Base into even and odd pieces in separate SQLite databases. Three other databases hold the 34-byte runtime, 27-byte tokenizer and 59-byte rules individually. Each publisher exits with its full temporary source removed before the first listener starts. Only the split stores and public declarations remain. No network endpoint owns a complete release. All files remain under one local supervisor and trust domain.

1. The first release is requested from scratch. Each selected provider process opens its own read-only store and makes a single native partial-member service call. A distinct consumer calls the existing V3 `fetch_member_parallel` in canonical order with one operation ID. Two Base suppliers can overlap. Each consumer closes and reopens the destination read-only, calls `verify_complete`, admits the local CTS1 snapshot and checks every input and output of y = 2x + 1. It exits after a final inventory.
2. Another process checks the declared parent and child through two independent read APIs. **Both retained-set and TCV3 checks failed for all 32 one-version caches.** This includes 16 child-first deliveries where the selected child itself had passed the complete read. Even the identity pair lacked the other version's actual manifests in the receiver. The local metadata files were available throughout. The controls isolate inventory completeness under the same owner inputs.
3. The other version is requested on the same database under a fresh bounded owner. The supervisor derives the set of suppliers from deterministic synthetic chunk identities. Native M09 independently checks each cache hit, validates missing pieces, installs manifests, verifies the complete version and repeats the typed read. This is fixture-based scheduling with out-of-band metadata and no peer discovery. No previous version is advertised as the new version.
4. The controller removes both source directories. A new process rechecks explicit direct ancestry and both retained-byte APIs. **All 32 two-version checks passed.** The graph uses the child as its sole selected root, with the complete parent present. TCV3 validates every declared version. A second retained-set method checks distinct manifests. The original declarations, independently supplied roots and exact owner set commitments must agree.
5. Two more fresh consumers select the first release and then the second again without any providers. They use the same four member calls, terminal scan and typed path. All **64/64** post-removal deliveries used zero peer bytes. In the records, rollback means returning to the first selection. It selects the child when the child was downloaded first. This is a local selector sequence with no chain reorganization or authority change.

The synthetic retention owner supplies epoch 7, current height 30, horizon 90 and per-version windows [20, 100). An independent Python implementation constructs all five versions, parent names, mappings, snapshot and content commitments, the 6,302-byte TCV3 encoding, sorted owner roster and output digests. The native code calls `verify_parent_roots`, `verify_cached` and `verify_content_lineage_cached` in [migrate.rs](migrate.rs). The [original retained-set implementation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/retained.rs) deduplicates by manifest. In each observation it reserved 33,554,638 bytes, seven manifests and thirteen references. The [original lineage reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_content_closure_v3.rs) charges each complete TCV2 separately, including the shared runtime twice. A successful pair reserved 33,554,672 bytes and fourteen references. Incomplete reads kept one or two complete scan reservations according to the missing version's canonical position. Neither measure is a physical disk byte count.

## Resource and clock reconciliation

The 32 cycles involved 456 worker processes, 200 TCP connections and 128 complete typed deliveries. All 536,739,584 output elements were checked, repeating the fixture across trials. Native clients received 839,597,912 bytes and sent 898,832 bytes, covering 838,864,640 bytes of fresh payload. There were 600 cached piece hits. Each request used an explicit new operation, a 60 s absolute deadline, a 5 s request timeout, six connections at most, 64 MiB per direction, 10,000 message credits and a 64-request window. Each delivery retained all four attempts, a two-pass member debit of 33,554,672 bytes and fourteen references, plus one 16,777,336-byte terminal readback of seven references. Those allowances applied even to a cache-only request.

The original [five-provider budget shares](../cell_v10b_dependency_delivery/README.md) remained fixed, including on second deliveries with fewer peers. Native provider counters summed to 600 chunk loads, 5,033,164,800 reserved read bytes and 8,462,390,784 reserved hash bytes. Each packed transfer used one provider holding two pieces and sending one. That source recorded three loads, 25,165,824 reserved read bytes and 50,380,608 reserved hash bytes. Per-socket application bytes, frame reservations and source debits are independently recomputed. TCP/IP overhead is outside the ledger.

The two local declaration sets total 6,607 and 6,703 bytes respectively for TCV2, CTS1 and four CBM2 mappings. Across all cycles 425,920 bytes were provisioned. Counting each provider and consumer reading its own declaration and each history process reading both gives 3,034,680 logical import bytes. Process arguments, listener coordination, independent pin generation and the in-memory graph are separate from both peer traffic and these declaration totals. The largest sum of ordinary file lengths at recorded transfer boundaries was 68,151,702 bytes across all stores and metadata in that trial. This excludes intermediate publication space and filesystem allocation overhead.

| Stage | Deliveries | Sum of request wall times s | Logical release MiB/s | Fresh payload MiB/s |
|---|---:|---:|---:|---:|
| Initial | 32 | 24.9439 | 20.526 | 20.526 |
| Other version | 32 | 23.2080 | 22.061 | 12.409 |
| First selected again | 32 | 21.7243 | 23.568 | 0 |
| Second selected again | 32 | 21.3981 | 23.928 | 0 |

Request time starts before provider startup, or before the client startup on a cache-only request. It ends after client and supplier completion, including metadata import, inventory, transport, full readback, admission and computation. Logical rates divide complete release bytes by summed request durations. Fresh rates use only downloaded payload. The four variants contribute equally. The rate data are descriptive, with four trials per direction and variant. The sum of cycle clocks including publishers, history checks and source removal was 122.060 s. Trial directory cleanup, compiling and Python fixture generation are separate. The host used volatile /dev/shm storage, nice 10, a requested 110% CPU quota and a 2 GiB memory cap.

## Verification and replay

Keep the adjacent three-mode, dependency-delivery and batch-lifecycle studies unchanged. Run from this directory using Python 3.11 or newer. The supplied records can be checked without a compiler, network or binary. With a matching disposable candidate at V, also verify the exact 322 tracked inputs and generated Rust helper fragments.

```sh
python3 -B check.py
python3 -B check.py --candidate "$V"
```

A new observation requires Linux, Rust 1.95.0, cached locked dependencies, an initially normal-priority shell and at least 384 MiB free on /dev/shm. The following uses a fresh temporary Cargo target outside the checkout.

```sh
set -eu
W="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  cargo test --locked --offline -j1 -p trnm-data-availability \
    --example parallel_throughput_observer --no-run --target-dir "$W/target" \
    --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
deps="$W/target/debug/deps"
nice -n 10 python3 -B study_cases.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --out "$W/observed"
python3 -B check.py --candidate "$V" --deps "$deps" --work "$W/driver" \
  --records "$W/observed"
```

The observed build reused the pinned offline Cargo test rlibs and omitted --cargo. The standalone application uses opt-level 2. It changes the copied public example's fixture values, declared model lineage and typed reference calculation. Native M09 source, schemas, authorization and transfer APIs remain unchanged. Unused example helpers emit dead-code warnings. A preliminary four-case rehearsal preceded the full four rounds. The formal run kept every planned case. Each `records/round-*.txt` is a base64-encoded zlib-compressed JSON array of eight trials. Metadata binds the inputs, artifacts and record files. The wire vector gives connections, RX, TX, incoming and outgoing message reservations, refusals and completed members. Scan vectors give attempts, completions, reserved bytes and piece references.

These results describe repeated observations over clean local process exits. The study does not issue CPV4 authority or establish Hepta FinalUse, paid custody, origin authenticity, durable history, power-loss behavior, independent operators or WAN capacity.
