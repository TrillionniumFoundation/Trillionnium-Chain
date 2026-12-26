# Select one of three observed V5 successors in a shared Cell store

A local consumer retained a common parent and three distinct children in one CAS. All children had the same native score, generation, task root and number of correct answers on the newer six questions. Their answers on the older window differed. Each selection recovered the exact expected model, including after six explicit returns to the parent across two runs.

The test uses the existing M09 local adoption journal, the real signed two-window environment, M06 integer decoding, temporary CPV4 content grants and independent process-level reads. The three children come from three **separate** precomputed development histories. A controller chooses a pinned history locally. There is no live fork switch, consensus reorganization, automatic rollback or production authorization here.

## Result

| Artifact | History role | Native score | H of 25 | A of 6 | B of 6 |
| --- | --- | ---: | ---: | ---: | ---: |
| old72 | Common parent confirmed on A | 666,666 | 6 | 6 | 0 |
| new72 | Child confirmed on B | 666,666 | 6 | 0 | 6 |
| both72 | Child confirmed on B | 666,666 | 7 | 6 | 6 |
| all185 | Child confirmed on B | 666,666 | 25 | 6 | 6 |

H is the retained public set. A and B are the two public development windows. The historical set and both windows were exposed to the experiment. The last child used 185 training visits. The others used 72. The table tests exact identity and retention on known rows. It provides no independent quality estimate or training efficiency ranking. The unconfirmed all72 comparison never enters the catalog.

Each run creates a fresh CAS, four independent development grants and a private durable choice database. Both runs finish staging all four candidates before selecting one. They start at the parent and return to it after each child. Run one selects new72, both72 and all185 in order. Run two reverses that order. The two revision-one snapshots are equal. Every subsequent journal digest differs between the runs, including when both select the parent again.

* Fourteen decisions comprise two initial selections, six child adoptions and six rollbacks. The current revision advances on every decision, including each rollback.
* Two clean, separate read processes per decision reopened the latest trusted recovery floor. Across 28 reads the four-way guard checks admitted the selected commitment 28 times. The other 84 checks returned the expected selection mismatch and invoked no callback. These 112 probes check commitment selection only. The 28 actual prediction callbacks use `CellResidentVersionV1::with_selected` under the local owner's writer reservation. Only the selected model enters the inference callback.
* All 1,036 predictions matched Python row by row, counting 28 passes of 37 rows. There are 37 distinct examples. At every return to the parent the readback again produced 6, 6 and 0 correct. No provider was live during any decision or prediction.
* The two complete cycles took 919.111 and 972.150 ms after build and plan generation. Decision times were 5.246 / 7.476 / 8.842 ms and read times were 5.789 / 9.947 / 12.004 ms, reported as minimum, median and maximum. The local Rust timers begin after command and input parsing. They include reopening the choice store. The read timer includes all four probes, a content recheck, task installation, model materialization and predictions. These small single-host samples do not establish tail latency or distributed throughput.

## How the versions are bound

1. `binding.py` rebuilds the public plan used by `model_window_retention` and checks its digest against the frozen launch receipts. All six retained trial files must match. Each of the three 190-block histories has a Legacy and an AuthenticatedV1 producer observation. The common parent and each paired successor must agree across backends. The checker recomputes the release reference, ILM3 identity, task scores and the sequence of confirmation observations. It expects depth six at heights 62 and 190. Block execution belongs to the earlier experiment.
2. The adapter creates four local TCV2 packages for those identities. Each pin refers to the observed transaction, release, observed block, model digest, evaluation and branch record. The candidate evidence fields carry SHA-512 references to the canonical compact JSON of the corresponding evidence and round. These references allow replay of the local review. M09 treats them as opaque fields. The recorded history does not contain a chain commitment to this application-defined mapping.
3. The native model update boundary freezes the entire environment and every file except Base. The previous materialization experiment used changing environment bytes. This experiment instead uses the exact 3,988-byte owner-signed `model-task-windows-v1.manifest.json` as the shared Configuration file in a generation-one environment. Each child names the common parent root in its model Cell context and TMR1 lineage. Its model is generation two. The fixed loader and graph roles match the anchor. Two identical expert payloads share one immutable representation as in the earlier public parts fixture.
4. Independent loopback providers serve one actual file each through TCQ3. The controller supplies addresses and knows which objects are already cached. `selector.rs` invokes `fetch_complete_version` for every target. The source stores are removed. Before entering the local catalog every complete TCV2 passes `verify_cached_at_with_pins` and `content_at`. Each package has an independent development signing identity in a separate test namespace. Authorization is checked again before each decision and selected read. These are 50 full content scans in the two runs, each reserving 10,204 B and five chunks. The owner files remain valid throughout the fixture clocks. Rolling back a selection leaves the other documents unchanged and establishes no credential revocation.
5. `CellAdoptionOwnerV1::observe_candidate` records each version without selecting one. The controller holds the last encoded TAS1 snapshot outside the database between processes. It submits an explicit Adopt or Rollback through `decide` using this exact floor. The local policy permits four candidates, seven decisions and only Base changes. A child is adopted from its parent. Cached siblings are never assumed to be descendants of one another.
6. Every read opens the store read-only, replays the selection journal and checks each candidate commitment against the same snapshot via `with_selected_commitment_guard`. On the selected path, the receiver verifies the temporary CPV4, prepares both closures, calls `admit_local_version` and runs the actual consumer inside `with_selected`. The delivered environment bytes go directly to M06 `PinnedTaskWindows` and `Config::installed_with_model_profiles_and_task_windows`. The adapter checks the resulting network, family and both task roots and uses `evaluation_material` for rounds zero and one. The historical panel comes from `installed_policy`.
7. The consumer rebuilds all 7,758 ILM3 bytes, checks their SHA-256, runs M06 `IntegerModelV2::decode_evolution`, compares canonical re-encoding and checks the M06 artifact ID. The per-row scoring helper in M06 is private. The adapter computes the corresponding checked integer dot products and low-index tie rule. The independent Python oracle rechecks each predicted label and every historical, A and B count.

Local selection is a permission check for this cooperative consumer. It does not isolate files against another reader of the same public store. The controller supplies the freshest floor from memory. Process restarts here are clean and supervised. Loss of that floor, abrupt power interruption, safe credential renewal and atomic coordination with a changing chain tip are outside the test. The execution comparison pins include synthetic local identifiers. They do not attest the installed host or grant Hepta FinalUse.

## Transfer and metadata accounting

Counts below are per cycle. Staging order is fixed even when the subsequent decision order reverses. Each stage has five declared files. The parent needs five providers. Each child only needs the changed 1,590-byte header and base file. It reuses three unchanged files and the signed environment. Reusing identical bytes across two expert positions is explicitly checked.

| Staged target | Payload B | TCP | Requests | RX B | TX B | TCQ3 B | CAS logical B | Chunks / manifests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| old72 | 10,204 | 5 | 30 | 10,499 | 1,260 | 11,759 | 11,869 | 5 / 5 |
| new72 | 1,590 | 1 | 2 | 1,609 | 80 | 1,689 | 14,695 | 6 / 9 |
| both72 | 1,590 | 1 | 2 | 1,609 | 80 | 1,689 | 16,618 | 7 / 10 |
| all185 | 1,590 | 1 | 2 | 1,609 | 80 | 1,689 | 18,541 | 8 / 11 |

Each cycle transfers 14,974 payload bytes and 16,826 application bytes. RX is reconciled to both ends of the data transfer. TX follows the native 43-byte inventory and 37-byte object requests. With k new objects, each of the k providers gets k one-page queries and one payload request. The ledger charges one additional read attempt for EOF. TCP/IP headers and retransmission overhead are excluded. The first child's three retained model files still require new parent-bound manifests. Later siblings reuse those three manifests too. Their 1,923 B logical increments consist of a new 269 B manifest, 1,590 B payload and two 32 B keys.

| Local object or input, B | old72 | new72 | both72 | all185 |
| --- | ---: | ---: | ---: | ---: |
| TCV2 including TCV1 | 3,356 | 3,388 | 3,388 | 3,388 |
| Parent TMR1 supplied | 0 | 783 | 783 | 783 |
| CPK2 plus CPV4 | 5,620 | 5,620 | 5,620 | 5,620 |
| Provider input packets | 34,108 | 5,920 | 5,920 | 5,920 |
| Issue command | 8,657 | 10,285 | 10,286 | 10,286 |
| Fetch command | 8,697 | 10,301 | 10,302 | 10,302 |
| Decision command | 17,852 initial or 17,979 rollback | 19,608 | 19,609 | 19,609 |
| Read command, each of two | 17,746 | 19,374 | 19,375 | 19,375 |

The command rows measure actual local compact JSON inputs, including repeated declarations and hexadecimal encoding. Each read has its own process and input. Issuer documents cost 2,047 B plus 3,573 B per version and are read locally. The embedded four-pin JSON totals 7,603 B. The one-time catalog input is 48,151 B. Do not add the raw object rows to the serialized commands as disjoint costs. If a remote client instead paid once per version for the binary TCV2, parent TMR1 and both issuer documents, the four acquisitions would add 38,349 B to the 16,826 TCQ3 B. That 55,175 B total is a conditional accounting example excluding pin delivery and provisioning. None of those extra transfers was simulated on TCP.

The final receiver directory held 94,312 B of file lengths on ext4 and the owner files occupied 22,480 B. The adoption database was 49,152 B after catalog creation and 57,344 B after decision seven. The initial floor is 141 B and each selected floor is 205 B. Every selection retained the same 18,541 logical CAS bytes. Each admission allows 10,204 unique payload bytes, five references and two closures before consumer-side copies. File lengths do not capture physical media writes, allocation, process RSS or host caches.

## Reproduce

Run in the repository root with Git, Python 3.11 or newer and Python cryptography, as required by the public window oracle. Keep the sibling experiments `model_window_retention`, `model_chain_replay`, `cell_v5_materialization` and `cell_dht_pinned_retrieval`. The two Python commands below check the retained history and the new consumer separately.

```sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/model_window_retention/verify.py
d=tests/experiments/cell_window_selection
python3 -B "$d/verify.py"
```

The checker reconstructs the version metadata, native policy and TCE1 evidence references, TAD1 decisions and TAS1 history digests. It verifies every retained source, transport budget, command length, selection result, credential size and independent prediction. Timing and local file lengths are recorded observations. Live native verification requires a fresh run.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_window_selection
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B "$d/exercise.py" --work "$w/build" --out "$w/records"
python3 -B "$d/verify.py" --records "$w/records" --work "$w/build"
```

Use Linux, a private local temporary directory, initial niceness zero and the pinned Git tree `984ab6ad177ad2cdf275f7890b427a0ae957b1a1` with its locked dependencies already available offline. The runner checks 1,781 build inputs and links a separate Rust example. It reuses the earlier public cache helpers, development issuer and provider through `exercise.support()` with an exact source digest. The recorded host used `--cached PATH` on both commands for a completed read-only M06 and M09 Cargo build and `--window PATH` for a copied plan and original observation files. The latter directory retained the same depth relative to the repository root. The optional work check compares the exact executable, Rust inputs, pins and nine direct library hashes.

The captured runs used Rust 1.95.0, one job and niceness ten. TCQ3 retains 5 connections, 40 requests, 8 per connection, a 16,384 B response budget and parallelism two. One provider has one worker, one connection, 8 attempts and 8,192 B for responses. The original connection timeout is 3 s. Data acquisition has 10 s. The local service window and individual content operations have 15 s limits. The experiment uses only loopback traffic and public development material. The included records contain no signing keys. The two cycles refer to the final compiled source. A preliminary run before separating the prediction function produced the same counts and was excluded from the totals.
