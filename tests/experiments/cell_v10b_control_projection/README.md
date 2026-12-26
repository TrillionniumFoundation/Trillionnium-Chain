# Fetching the original control files over TCQ3 with fewer bytes

The [shard loopback experiment](../cell_v10b_shard_loopback/README.md) supplied 87,704 bytes outside the network path. This experiment keeps the same public owner inputs and instead retrieves the rest as two ordinary TCQ3 objects. It reconstructs **every original TCV2, CTS1, CBM2 and CSP1 byte** before native verification. The client first loads the child, then requests only the missing parent material and finally rebuilds both without peers.

For this synthetic version pair, the smallest measured bill was **109,021 bytes**. That includes 93,187 application bytes on TCP, two 32-byte pins for the control objects and 15,770 bytes of locally provisioned public owner data. The comparable total with plain compression was 112,165 bytes. The new format saved 3,144 bytes over that stronger baseline, or 2.80% of the total. The original uncompressed control transfer required 176,846 bytes under the same accounting.

The experiment uses candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c` on one Linux host. [The application envelope](codec.py) is limited to this declared fixture. The candidate, protocol, retention obligations, codeword and loader checks are unchanged. The earlier [owner metadata study](../cell_owner_metadata/README.md) tested dictionary compression for a different release and authority flow. Here the reusable fields come from the native physical RS storage contracts and release encodings. There is no zlib dictionary, network negotiation, CPV4 issuance or new authority.

## Actual control and shard traffic

The controller provisions `args.json` (8,113 bytes) and `catalog.json` (7,657 bytes) once per trial. These include both declaration pins, codeword information and slot operation IDs. In each phase four independent serving processes read slots 0, 2, 4 and 5 from separate native providers. The controller assembles a packet from the actual source declarations and the original CSP1 descriptors exported with these slots. A fifth process packs the packet using `CellStoreV1::pack_file` and serves the resulting manifest over [native persistent TCP](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/network/persistent.rs). The controller passes its exact manifest ID to a new client. All endpoints bind ephemeral IPv4 loopback ports and exit within their own application stage.

The client retrieves the packet with `fetch_cell_persistent_rarest_first_to_file`, then closes and reopens its control CAS. The external decoder uses the received bytes and the receiver's own public inputs. The observer compares every reconstructed file to the original, with no file substitutions. The receiver imports the full original files. It checks operation pins, installs the verified physical manifests, fetches the original CRS1 chunks over TCQ3 and performs full native [codeword restoration](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs). A clean new process verifies the resulting version and computes all synthetic F32 outputs. The raw receiver CAS is discarded after every phase.

| Phase | Original metadata B | Newly fetched CRS1 objects | CRS1 payload B | TCP data channel B |
|---|---:|---:|---:|---:|
| Current generation 3 child | 57,999 | 28 | 67,928 | 70,700 |
| Add generation 2 parent | 13,935 | 4 | 16,708 | 17,104 |
| Rebuild both offline | 0 | 0 | 0 | 0 |

Each version consists of a 65,536-byte Base and three dependencies of 34, 27 and 59 bytes. Four F32 values change in the first 16 KiB Base piece. Three Base pieces and the three smaller raw files match between versions. The child has seven coded jobs, with a further job for the old-only first piece. The second phase adds four shards while preserving the earlier 28. It reconstructs all eight raw chunks in a new CAS, with no old raw weights retained. It verifies both complete versions and the full TCV3 parent link. The final replay processes all 32 physical objects using zero peers and a zero response budget. This is selective retrieval of **previously retained parent material**. It does not reconstruct missing old bytes from child weights alone.

### Control representations

Each control packet begins with a six-byte development label, mode and phase. The ordinary source record contains six version files and four physical descriptors per coded job. The raw representation prefixes every file with a four-byte length. The five modes were fixed before the full run.

| Mode | Representation | Child packet B | Parent packet B | Both control transfers with pins B | Total bill B |
|---|---|---:|---:|---:|---:|
| raw | Length-prefixed originals | 58,141 | 13,981 | 73,272 | 176,846 |
| project | Original fields with repeated fields removed in each phase | 7,417 | 5,433 | 13,754 | 117,328 |
| reuse | Projected fields and previous placement terms | 7,417 | 4,233 | 12,554 | 116,128 |
| zraw | Level-9 zlib over the raw body | 5,297 | 2,390 | 8,591 | 112,165 |
| zreuse | Level-9 zlib over the reuse body | 2,782 | 1,761 | 5,447 | 109,021 |

The projection uses three concrete identities checked against the supplied bytes.

- CTS1 repeats the TCV1 already present in TCV2. Send TCV2 plus the nonrepeated snapshot suffix. The client reconstructs the original length-prefixed CTS1.
- Every mapping piece in this fixture is at most one 16 KiB BEP52 block. Its root is the digest already stored in TCM1. The receiver reconstructs all four CBM2 mappings in original order and compares the original pins. Longer multi-block pieces would require additional data.
- The 1,832-byte CSP1 entries repeat an existing 268-byte CRC1 from the owner catalog, the placement roster, owner generations, retention terms and physical TCM1 structure. The projection carries a shared 1,200-byte block containing all six placement records, four generation numbers and two retention heights. Each job then carries 32 bytes of original operation identity and 72 bytes per selected slot for the separate funding operation, repair limit and payload digest. Every reconstructed CSP1 must still decode under its original pinned operation and binding. The reuse mode takes the shared block from four previously received child descriptors. All terms stayed constant in this study.

The fixture uses repeated synthetic labels that compress well. The results do not establish the same zlib ratios for arbitrary controllers, placements or live versions. The codec is tied to four declared slots, this RS profile, the fixed TCM1 context and these exact field layouts. A different layout or changed placement needs a newly admitted compatible representation. No automatic fallback is implemented here.

## Exact cost threshold

For a fresh packet of length *b* and *p* distinct TCQ3 chunks, with 1 ≤ *p* ≤ 4, this fixture's packed TCM1 contains 239 + 36*p* bytes. There are *p* + 2 complete requests for its manifest, inventory page and chunks. An inventory request adds six bytes to the ordinary 37-byte request and returns one payload byte. Each response includes a nine-byte header. One independent manifest pin adds 32 bytes. Thus the bill per packet is

```text
response  = b + 239 + 36p + 9(p + 2) + 1
request   = 37(p + 2) + 6
with pin  = b + 370 + 82p
```

The comparison below counts the same declared bytes at each endpoint once. All modes additionally need the same 15,770 input bytes and 87,804 data-channel bytes. Against supplying 71,934 original declaration and descriptor bytes directly, two network packets save bytes exactly when

```text
71,934 - (b_child + b_parent) > 740 + 82(p_child + p_parent)
```

The raw packets fail this condition. Their added framing, pins and network headers cost 1,338 bytes over the earlier 175,508-byte mixed bill. The compressed reuse pair succeeds by 66,487 bytes. Against compressed originals over the same TCP path, the savings are 2,515 bytes on first delivery and 629 on the parent increment. Extra recurring coordination beyond those margins would remove the corresponding advantage. All 25 trials used the same 4-source selection and two control objects.

The uncompressed reuse mode saves exactly 1,200 bytes when the placement block is available. A conditional sizing example assumes an absent block would require a separate 1,200-byte object on the same one-piece path, costing 1,652 bytes including its own pin. Under this hypothetical retrieval rule, reuse beats independent projection when the local block is available more than 452 / 1,652, or about 27.36% of the time. This arithmetic assumes no additional delay or discovery overhead. The experiment always had the prior descriptors and did not run that fallback.

## Observed completion and resource bounds

Five Latin rotations put each mode in each order position once. There were 25 independent client directories. All 25 child loads, 25 incremental parent loads with full lineage and 25 offline rebuilds with full lineage passed. The 125 complete typed checks covered 1,919,750 elements under the same synthetic `y = 2x + 1` rule. No Hepta quality or execution entitlement follows from this arithmetic.

The measured response totals were 560,085 bytes for control and 2,131,100 for shard transfer. The corresponding request totals derived from completed frames were 6,405 and 64,000 bytes. The native endpoint counters agreed across 50 control connections and 800 data connections. There were 800 further cache-only shard checks. In all 75 rebuilds the native RS path restored 575 chunks and reserved 5,930,000 input bytes, 14,638,400 reconstruction bytes and 11,486,800 cache bytes. These logical allowances are separate from network traffic. Controller process arguments, ephemeral port assignment, TCP/IP framing, retransmissions and discovery are outside the bill.

| Mode | Median child ms | Median parent increment ms | Median paired sum ms |
|---|---:|---:|---:|
| raw | 161.169 | 99.403 | 258.389 |
| project | 164.238 | 97.511 | 264.012 |
| reuse | 150.847 | 100.781 | 248.896 |
| zraw | 154.423 | 104.019 | 250.121 |
| zreuse | 148.680 | 98.181 | 251.526 |

A phase starts before supplier process creation and ends after read-only reopening and computation. It includes source staging, control encoding, transport, decoding and equality checks, data retrieval and reconstruction. Paired sums use each actual child and parent run before taking the median. Offline replay took a median 77.971 ms across all modes. The small samples support the byte savings. They do not demonstrate a consistent latency gain.

The source and client cap the control object at 65,536 bytes. The client allows one connection, up to six requests, 65,974 response bytes, one worker and five seconds per connection under a 60-second budget. The source limits use the exact encoded response and frame counts. Shard service keeps the earlier exact TCQ3 per-object allowances and narrows the active source counts to seven objects per provider for the child and one for the parent. The wire CAS uses all 32 physical manifest rows by the second phase. The control CAS is a separate bounded database. The application uses multiple processes with separate deadlines. No end-to-end network SLA, real outage tolerance or long-term data availability has been demonstrated.

## Verify and reproduce

Keep this directory alongside [cell_v10b_shard_loopback](../cell_v10b_shard_loopback/README.md), [cell_v10b_retained_shards](../cell_v10b_retained_shards/README.md) and their dependencies. For a different source layout set `CELL_LOOPBACK` to the loopback study's directory and `CELL_EXPERIMENTS` to the directory containing the retention study. From this directory use Python 3.11 or newer.

```sh
python3 -B check_projection.py
python3 -B check_projection.py --candidate "$V"
```

[The verifier](check_projection.py) independently rebuilds the source catalog and physical IDs and checks all original operation pins, source versions, mappings, snapshot identities, packet manifests, TCP ledgers, cache rows and typed outputs. Each `records/*.txt` file is a base64-wrapped zlib-compressed JSON value. The publication file contains the initial provider results. The five rounds hold every selected mode and phase. The vectors contain the public raw and compressed packets for independent redecoding without matching the original compressor build. The noncompressed projections are regenerated and checked against their original hashes. The compressed bodies must expand to those exact raw or projected records.

Set V to the absolute path of a clean matching candidate for the second command or a full replay. Use Linux, Rust 1.95.0, offline locked dependencies, an isolated work directory and at least 64 MiB free on /dev/shm.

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
nice -n 10 python3 -B run_projection.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --out "$W/observed"
python3 -B check_projection.py --candidate "$V" --deps "$deps" \
  --work "$W/driver" --records "$W/observed"
```

The measured run reused the pinned native test libraries without `--cargo`, with a standalone opt-level 2 driver, a requested 110% CPU quota, 2 GiB memory cap, Linux tmpfs and nice 10. The earlier application helper is generated with phase selection in the temporary build only. The upstream library is unchanged. One five-mode rehearsal preceded the formal runs. No real model, production key, external peer, service qualification or chain publication is involved.
