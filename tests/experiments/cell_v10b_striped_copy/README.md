# Four-device file handoff for a two-version Cell release

**Every four-of-six selection restored the same public parent and child in two site orders.** This includes all three ways to leave one seed device entirely out of the selected inputs. The receiver loaded only the requested streams into each native cache. Each partial restore with fewer than four reported its actual resident pieces and deferred. No payment, use authorization, new custody claim or production vote follows.

## What moved

Three devices each received two immutable slot streams in a dedicated directory. Site 0 held slots 0 and 1, site 1 held 2 and 3, and site 2 held 4 and 5. Each stream has one CRS1 piece from each of thirteen distinct chunks. The data came from the [public V10b export](../cell_v10b_passive_replica/). The site helper checked original file commitments, synchronized files and directory, and exited. On each of two passes every site opened these files in new jobs. Each returned three responses, one for each individual stream and one for the pair. The passes requested these in opposite orders. No site needed a different site's stream to answer.

These four devices were available to **one operator**. The caller selected the devices explicitly and relayed the actual response bytes through the operator's existing job channel to the fourth machine. No listener or direct peer connection was used. Nine responses per pass were cached in a staging inbox for reuse across fifteen choices. Thus a full set was accessible at the staging layer. Only the selected payloads were passed to the per-choice native data directory. This is a check of a three-site placement and offline recombination. It does not show exclusive placement, independent custody, online discovery, a network outage, authenticated operator identity or WAN throughput.

The caller supplied the pinned owner roster, one CRP1 plan and two TCV2 descriptors separately. The owner file is 2,995 bytes. The other three control files add 155,079 decoded bytes or 19,772 bytes of text in this envelope. They remain necessary even if all the content streams are available. Every four-stream choice supplies 135,496 decoded bytes. The corresponding responses are 30,314 to 34,929 bytes including the lab JSON framing, zlib and base64. This range counts a selected subset once, excluding control files and job-channel overhead. These small synthetic payloads compress unusually well. They are unsuitable for estimating the compression ratio of trained model weights.

## Native results

The fourth device compiled the unchanged [receiver](../cell_v10b_passive_replica/receiver.rs) against three original development libraries from V10b at 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. Its build records the Cargo input, executable, source and library digests. Of seven tracked source files, six have the same digest as in the earlier two-machine destination build. The current version_content.rs digest was checked independently at V10b. The data cache and reconstructed model store were disposable tmpfs on the receiver. This experiment makes no new disk durability claim.

| Per pass | Two sites | Three sites | Total |
|---|---:|---:|---:|
| Four-stream choices | 3 | 12 | 15 |
| Fresh native import processes | 6 | 36 | 42 |
| Fresh reads deferring before decode | 3 | 24 | 27 |
| Complete native restore and lineage scans | 3 | 12 | 15 |

The [first pass](ascending.json) imported groups by increasing site number, the [second](descending.json) by decreasing site number. Each choice started with a separate empty data directory. After each ingest the plain input files were removed. The next reader observed only the imported manifests and chunks in that cache. The application condition below four inputs returns without invoking the decoder. With exactly four, the native path reconstructed 26 missing slots in memory across 13 bindings, produced 131,278 source bytes and charged 334,522 reconstruction bytes and 262,556 cache bytes. Each completed scan read two versions and 14 chunks totaling 131,312 bytes, with a matching lineage and an 84,661-byte logical receiver cache.

Measured median wall time for the final native restore subprocess alone was 38.89 ms and 38.53 ms in the two passes. These observations include process startup. They exclude remote reads, job scheduling, earlier imports, control-file transfer and the intermediate deferred reads.

## Why this placement works

For uncopied slot streams on three sites, write xᵢ for the number placed on site i. Given an accessible plan and descriptors, the common four-of-six rule means loss of site i leaves enough streams exactly when 6 − xᵢ ≥ 4. Thus each xᵢ ≤ 2 and the sum is six, forcing 2,2,2. A single remaining site then has only two streams. This proves the balanced allocation condition only for disjoint complete streams with the same stripe mapping for all chunks. It supplies no probability of long-term availability. In a deployed system the plan, pins, version descriptors and directory lookup also need independent recovery.

## Reproduce

Run the offline audit from this directory with Python 3.11 or newer. It regenerates all responses locally, verifies their lengths and digests, independently regenerates the 78 public pieces through the earlier audit and checks all 168 native process records. It cannot certify which device emitted a response.

```sh
python3 -B verify.py
```

For a live file replay, set the site index I to 0, 1 or 2 and copy its two designated files from the original objects directory into an otherwise empty INPUT. Supply the original owner manifest as OWNER. On each site run the first command once and the other three commands for each pass. The scripted steps use only ordinary files and Python. Preserve the final newlines in the responses.

```sh
FILES=$(python3 -B site_files.py "$I" "$OWNER" --install "$INPUT")
A=s$((2*I))
B=s$((2*I+1))
python3 -B site_files.py "$I" "$OWNER" --read "$FILES" --slots "$A" "$B" > "response-$I-2.json"
python3 -B site_files.py "$I" "$OWNER" --read "$FILES" --slots "$A" > "response-$I-0.json"
python3 -B site_files.py "$I" "$OWNER" --read "$FILES" --slots "$B" > "response-$I-1.json"
```

Collect the nine files for each pass into its own empty receiver inbox FIRST or SECOND. Use authorized file transfer and run the receiver with the public sibling experiments, a clean absolute V10b checkout V, Rust 1.95.0 and the locked dependencies already available offline. OUT must be new.

```sh
OUT="$(mktemp -d)"
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  cargo build --offline --locked -j1 --lib -p trnm-pon-node \
    --target-dir "$OUT/target" --message-format=json-render-diagnostics > "$OUT/libs.jsonl"
)
python3 -B striped.py build "$V" "$OUT/libs.jsonl" "$OUT/target/debug/deps" "$OUT/build"
python3 -B striped.py run "$OUT/build" "$FIRST" /dev/shm "$OUT/ascending.json"
python3 -B striped.py run "$OUT/build" "$SECOND" /dev/shm "$OUT/descending.json" --reverse
python3 -B verify.py --records "$OUT"
```

The two replay builds must agree with each other. Different installations can have different Cargo and executable digests. Transport costs, scheduling fairness, dynamic provider discovery and independent failure domains require separate observations.
