# A second machine reads two overlapping retention terms

Both public retention plans loaded the same parent and child at fixture heights **98 and 99**. Only the new plan admitted loads from 100 through 109. Neither did at 110. A receiver with all 52 previously selected shard inputs needed **zero new payload bytes**. A second cache initialized one item short requested and obtained **one 96-byte shard** from the renewal provider. Both receivers ran the same typed computation after each successful load and again after a process restart.

This is a two-machine development trial on candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The endpoints belong to one operator. They exchanged only a public plan notice and a request and response through the existing job channel during retrieval. There was no new network listener, WAN peer discovery, production credential or remote settlement. The client used pinned fixture heights and commitments. It did not follow an independent live chain.

## What changed

| Property | Term 7 | Term 8 |
|---|---|---|
| Active heights, inclusive | 20–99 | 98–109 |
| CRP1 commitment prefix | `c07e4f3f20a83964` | `5768897e3bd6c2a4` |
| Retained-set commitment prefix | `e28cb41799d938e7` | `56cffe72ff528862` |
| First CSP1 operation prefix | `274eaea65fba22ea` | `00ba5a7e2ed3e697` |
| Provider slots and chunk bindings | 78 and 13 | 78 and 13 |
| Model lineage | Same two versions | Same two versions |

The word *term* here distinguishes a renewal of retention from a change of model parameters. All 78 provider operation IDs changed, including the one used for the request. All 78 shard manifests and CRS1 payload identities remained reusable. The checker derives the two CRP1 commitments from the public fixture, parses the provider descriptors from each actual plan and compares every slot. It verifies the returned payload against the original pinned input. The source also compared the two live providers' first shards directly.

At the source a new ordinary 150-block public development branch reproduced all 12 original [catalog handoff](../cell_v10b_catalog_handoff/README.md) process receipts. Two added read-only observations at height 99 compared both archives, exported the renewed plan and answered the missing-slot request. All 14 source processes exited successfully. The chain, 174-claim M12 journal and balances at the observation boundaries remained unchanged. The remaining original stages retired the earlier archive at 100 and the later one at 110, settled 174 ordinary Tasks and reopened at 150. The checker verifies each full fresh receipt digest against the deterministic control, then verifies the source's 92 complete lineage reads, original transactions and terminal ledger.

## Receiver observations

| Source view tested on the desktop | Term 7 | Term 8 |
|---|---|---|
| 97 | Accepted | Before start |
| 98–99 | Accepted | Accepted |
| 100–109 | Expired | Accepted |
| 110 | Expired | Expired |

The full receiver tested both terms at **every integer from 97 through 110**. The second receiver repeated both checks at 99, 100, 109 and 110 after acquiring its missing shard. Across these histories, 36 load decisions gave 19 successful cold reconstructions and 17 out-of-window results. All 19 successful reconstructions were followed by a second process reopening the actual result. The 65 desktop process count also includes cache intake, inventories and two additional out-of-window inventory requests.

The desktop opened the correct CRP1 file against a fixed owner-authorized development pin. It independently rebuilt the retained roster using both local TCV2 inputs and that plan's heights. It called the native [owner predicate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/retained.rs#L295-L315) with the fixture height and the one-height horizon ending at the next height. All out-of-window calls returned `cell: retained current promise window` before input reads, reconstruction, tensor evaluation or issuance of a content receipt. Success also required the actual [TCV3 cached lineage scan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_content_closure_v3.rs#L211) and identity with the source's corresponding version set and height.

The offer was created at 99. Tests at 97–98 are retrospective checks on the recorded view. Later requested heights also come from the fixture. Validity in this table is a property of native retained-set checks under that input. It establishes neither timely propagation of a new owner decision nor clock synchronization. Sampled availability cannot guarantee continuous service between observations.

### Expiry and withdrawal

The source [TCA3 retirement operation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L76-L119) requires the retention end to have been reached. The old retained view ceases to authorize this read path at 100. The independent new plan, retained roster and unchanged cache let the reader continue through 109. If the new term is unavailable to the reader, the old view alone supplies no valid extension. Expiry does not erase previously cached payloads. These observations cover lease expiry and retirement only. Active CPV4 withdrawal, publication rights, independent clock freshness, M16 execution and FinalUse are outside this probe.

## Bytes, storage and minimum missing input

The full cache came from an offline copy of the prior [desktop height-22 cache](../cell_v10b_height_reads/README.md). Its quiescent database was 200,704 bytes with a 12,392-byte WAL. The trial preserved both originals. The new process inspected 52 complete objects under each plan at 98. No shard import was needed for that branch.

The second temporary cache received four selected streams with the first input deliberately omitted, using the original public copy for fixture preparation. It had 51 objects, 135,400 bytes of CRS1 content and 152,689 logical cache bytes. Twelve bindings already had four selected slots. Binding zero had only three. Under the existing four-distinct-input decoder and this restricted set, at least one additional complete CRS1 object is needed for that binding. Every slot in the affected binding is 96 bytes. The experiment requested slot zero under its new operation, used the verified source's 96-byte result, then observed all 52 selected objects under both plans. The logical cache increased by 435 bytes including manifest metadata. This establishes a minimum of **one object** for this exact input configuration. It assumes no other cached source chunk or independent alternative and is not a lower bound for arbitrary transports.

| Application data exchanged | Bytes |
|---|---:|
| Renewed CRP1 before compression | 148,795 |
| Actual self-contained notice with compressed plan | 16,044 |
| Request naming the renewed slot and operation | 200 |
| Response including the 96-byte payload | 407 |
| Total with the requested recovery | 16,651 |

These numbers count the actual three serialized envelopes. The receiver was preconfigured with the expected public pins, both TCV2s, original plan, test adapter and earlier cache material. Initial seeding, runtime wrappers, evidence collection and transport overhead are excluded. The plan's compression is fixture-dependent. For this example the notice costs more than 26 times the single-item exchange. Payload reuse alone leaves a measurable control-data cost.

## Actual bounded tensor consumption

Each successful fresh reconstruction used 52 CRS1 inputs totaling 135,496 bytes, reconstructed the other 26 shards in memory and reached all 13 bindings. Native codec budget usage was 334,522 reconstruction and 262,556 cache bytes. The receiver reopened read-only with eight unique chunks, seven manifests and 84,661 logical bytes. Both TCV3 scans together reserved 14 chunks and 131,312 payload bytes.

The driver then loaded each version with `CellResidencyV1::prepare_cached`, including its runtime, and called [admit_local_tensor_model and read_f32](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/residency/tensor.rs#L182-L254). Each pool held 65,656 unique payload bytes, two closures and seven chunk references. The local application read all 15,358 F32 elements for each model and performed the public synthetic transformation `2*x + 1`. It hashed the complete little-endian input and output vectors independently of the Rust reader. The verifier regenerates every expected scalar in Python, including the four changed child elements at indices 100–103. Across 19 fresh and 19 reopened reads, all **1,167,208 element outputs** agreed with their respective references. Parent and child outputs differ. Renewing the retention term preserves each version's output.

The 19 fresh processes averaged 60.703 ms including explicit output database and directory flushes. The 19 reopen processes averaged 41.632 ms. These observations use a tmpfs receiver and include process launch, local checks and tensor output writes. They exclude subsequent Python hashing and the time spent exchanging work requests. No model-quality or WAN performance conclusion follows.

## Review and reproduce

Use Python 3.11+ in this folder and keep the prior public experiments beside it, including `cell_v10b_height_reads`, `cell_v10b_writer_reopen`, `cell_v10b_passive_replica`, `cell_v10b_catalog_handoff` and their helpers.

```sh
python3 -B verify.py
```

The three exact envelopes are stored alongside the source metadata and the client's compressed JSON, which uses Base64 over zlib. The verifier checks both sides of each exchange, the operation mapping and each individual call and result. It uses recorded host observations unless actual build directories are supplied.

For a local replay, set `V` to the absolute separate Linux checkout at the pinned public revision. The commands need Rust 1.95.0 and the local locked Cargo cache. They create a regenerated full fixture cache through the original public native writes. The regenerated path adds two receiver setup calls. The published run used an existing unmodified closed cache and no such calls.

```sh
set -eu
W="$(mktemp -d)"
RAM="$(mktemp -d /dev/shm/renew.XXXXXXXX)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  nice -n 10 cargo build --locked --offline -j1 -p trnm-pon-node --lib \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
nice -n 10 python3 -B source.py start --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --work "$W/src" --out "$W/out"
nice -n 10 python3 -B ../cell_v10b_writer_reopen/build.py --candidate "$V" --work "$W/base"
mkdir "$W/inbox"
cp ../cell_v10b_passive_replica/owner.json ../cell_v10b_passive_replica/objects/*.txt "$W/inbox/"
nice -n 10 python3 -B client.py issue --base "$W/base" --work "$W/client" --state "$RAM/trial" \
  --offer "$W/out/offer.json" --inbox "$W/inbox"
cp "$W/client/request.json" "$W/out/request.json"
nice -n 10 python3 -B source.py finish --work "$W/src" --out "$W/out"
nice -n 10 python3 -B client.py finish --work "$W/client" --state "$RAM/trial" \
  --response "$W/out/response.json" --out "$W/out/client.txt"
python3 -B verify.py --candidate "$V" --source "$W/src" --deps "$W/target/debug/deps" \
  --release "$W/base" --client "$W/client" --records "$W/out"
```

On the two original machines the source and client ran in separate directories. The runtime conveyed the offer, request and response in that order. The source used its existing verified ordinary libraries without `--cargo`. The desktop compiled the client separately against the prior release projection, then used `--reuse` and `--previous` with the quiescent cache. Source and receiver code use normal public APIs. Neither changes the upstream candidate. Jobs requested nice +10, 110% CPU and a 2 GiB memory ceiling.
