# V5 history to local M09 materialization

Two development releases were confirmed in one retained history. A local adapter recovered each exact 7,758-byte ILM3 model through the public M09 data path and evaluated all 25 fixed rows. The third candidate matched the second on every prediction and had zero gain. It was evaluated in an isolated offline control only. It had no release in the history, M09 package, content grant or provider.

Across two orders and two layouts the run completed 12 transfers, 20 subsequent process-level reads after source shutdown and 32 full local CPV4 checks. All 800 predictions from delivered models and the 25 offline control predictions matched the independent Python oracle. The same 25 public examples recur throughout. These counts measure interoperability, with no evidence of generalization or prospective benefit.

## Inspect and replay

Run from the repository root. The first readback validates the prior two-node observation set. The second checks this experiment. Both run offline with Python 3.11 or newer. The second also needs Git and the retained public build tree at `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`.

```sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/model_chain_replay/verify.py
d=tests/experiments/cell_v5_materialization
python3 -B "$d/verify.py"
```

A fresh run requires Linux, loopback TCP, Rust 1.95.0 and all locked Cargo packages in the local cache. Start at niceness zero. The test writes build products under a separate temporary directory. It checks the 1,781 tracked input files in scope. No production sources, Cargo manifests or lockfiles are edited.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_v5_materialization
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B "$d/run.py" --work "$w/build" --out "$w/observations"
python3 -B "$d/verify.py" --records "$w/observations" --work "$w/build"
```

The captured run used an isolated single-job `cargo build --locked --offline --release --lib` of M06 and M09 before starting the local test. Its `cargo.jsonl` and target were passed to the same launcher using `--reuse-libraries`. The normal command above performs both steps. The standalone consumer links the nine recorded libraries using Rust 1.95.0. The prior history file was copied into the isolated build area on this host and selected using `--history PATH` on both commands. Its bytes match the public sibling path required by default.

The checker regenerates the three V5 vectors, owner metadata and expected predictions. It compares the supplied files, preloaded pins, two trial hashes, order, distinct development grant digests, all native receiver and server counters, cache transitions, selected IDs, timing bounds, readback and per-row predictions. The optional `--work` checks the executable, Rust adapter, embedded pins and linked library identities on the original build host. The retained JSON contains observations and public identifiers. No private keys, signed owner files or persistent stores are distributed. A live rerun is required to repeat the native verification.

## Fixed adoption boundary

Inputs are `formal/pon-nakamoto-v1/vectors/model-evolution-v5.json` and `tests/experiments/model_chain_replay/observations/history.json`. The latter has SHA-256 `770ddcdf6bfe7a76ab229ba50c5fde3100f74af8ba848be7250f5b23e0a94730`. It records 318 development blocks. This experiment consumes a pinned observation, without re-executing the chain or granting any authority to a JSON file.

| Candidate | Included | Depth-six observation | Enabled mask | Correct on 25 rows | Recorded score | Consumer action |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| First | 56 | 62 | 7 | 24 | 200,000 | Package generation 1 |
| Second | 184 | 190 | 2 | 25 | 40,000 | Package generation 2 |
| Neutral | No release | None | 3 | 25 | 0 | Isolated direct calculation only |

`publisher.py` checks the pinned input hashes and the full independent `model_evolution_oracle.vector()` result before packaging. It matches contributions, parents, observed current IDs, evidence counts and status of the corresponding releases at depths zero, five and six. The neutral row must have refusal `PUBLIC_EVAL_ADOPTION`, no release observation and current equal to the second release. Its vector contains a hypothetical release ID, which is never admitted. The local compiler embeds four owner pin records, two layouts of each accepted ID. The provider, receiver and issuer tests operate on those two accepted models. The receiver receives no ILM3 bytes through its owner input.

The pinned history and vectors do not commit to the M09 package prescribed here. This application chooses the grouping, local loader profiles, associated environment and mapping between a V5 release and independent TCV1 and TCV2 commitments. The development issuer uses fresh material for each acquisition and a separate test namespace. A depth-six observation alone gives no FinalUse or adoption authority. This test has no live consensus event subscription, chain reorganization handler, production authorization, host attestation, release finality or activation.

## Native path and application work

* The whole layout has one Base file holding the original 7,758 bytes and a separate 416-byte environment. The parts layout stores the header plus base matrix in 1,590 bytes, the router in 1,542 bytes, the identical expert 0 and 2 bytes once in 1,542 bytes, and expert 1 in 1,542 bytes. TCD1 requires distinct manifest identities per file. The adapter checks equality before sharing the expert file. This fixture-specific rule must change for distinct experts. No coefficient is inferred, padded or converted to floating point.
* Both layouts bind a 416-byte environment data file. It contains the local format identifier, layout, generation, two observed heights and twelve fixed-width fields covering chain context, family, release, lineage, artifact, contribution, release transaction, observed blocks, tasks and exact model digest. The previous M09 model root is also checked for generation 2. The local generations 1 and 2 correspond to V5 rounds 0 and 1. The M09 model lineage starts at the first release.
* Each needed file occupies one 16 KiB-capable piece and has a distinct loopback process with its own CAS. The process receives the public manifest set and its single payload. It verifies its stored presence mask after reopening, then serves one connection with `serve_cells_persistent_rarest_first_with_ready`. The controller preassigns endpoints and knows the retained data. The run exercises no autonomous discovery, open swarm or external network. The full-file control necessarily has one source holding the entire model. No parts source holds the complete model.
* `adapter.rs` uses M09 `fetch_complete_version` with persistent rarest-first TCQ3. The receiver installs owner-provided declarations in advance. Each complete TCV1 readback includes both the model and the environment. The second package changes all manifest identities because its environment pin changes. The CAS can still reuse three unchanged pieces by payload digest. A retained transfer starts only the two necessary providers. The same second version is also fetched cold into a separate store for comparison.
* Each process runs `verify_cached_at_with_pins` and `content_at` against a separately issued temporary CPK2 and CPV4. It prepares both closures, calls `admit_local_version` and reconstructs within `with_local`. The local clock values are 120 through 123 within the development grant. Reopenings use the same unexpired owner files. These are clean process boundaries, with no simulated crash or missing credentials. After the second retained delivery, separate processes read generation 2, then generation 1, then generation 2 again. These are explicit historical reads, with no transition of a durable current pointer.
* The CPU consumer compares the complete environment, reconstructs ILM3 and invokes the actual M06 `IntegerModelV2::decode_evolution` and canonical re-encoding from `trnm-mvcc-fee/src/integer_factor_candidate_v2.rs`. The artifact ID and a separate raw SHA-256 must both match the pin. The 3,855 signed coefficients cover five 3 by 257 matrices. The loaded environment names the public task set. The consumer takes the 25 rows from `model_evidence_v3::installed_policy()`. The native per-row scoring helper is private. The adapter implements checked integer router and base-plus-expert logits, gated by the mask and resolving ties by lowest index. The Python oracle recomputes all predictions independently. ILM3 uses signed integers, so this path uses the M09 resident-byte interface.

## Traffic, storage and timing

The captured host was a single Linux machine with ordinary local filesystem storage and loopback TCP. The two cycles reverse the layout order. Counts below are per acquisition and agree in both runs. RX is measured application response bytes. TX is derived from the native frame lengths and confirmed request counts. Combined bytes are RX plus TX. The final two columns retain both receiver timings in cycle order, in milliseconds. Timing starts after the receiver decodes its local owner input. It ends after native acquisition, full checks and predictions. It excludes provider startup, owner issuance and later reopening.

| Layout and case | Data B | TCP | Requests | RX B | TX B | Combined B | Receiver 1 ms | Receiver 2 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Whole first cold | 8,174 | 2 | 6 | 8,232 | 246 | 8,478 | 248.763 | 249.012 |
| Parts first cold | 6,632 | 5 | 30 | 6,927 | 1,260 | 8,187 | 578.435 | 940.329 |
| Whole second cold | 8,174 | 2 | 6 | 8,232 | 246 | 8,478 | 281.418 | 239.806 |
| Parts second cold | 6,632 | 5 | 30 | 6,927 | 1,260 | 8,187 | 1,027.297 | 584.393 |
| Whole second retained | 8,174 | 2 | 6 | 8,232 | 246 | 8,478 | 242.878 | 178.872 |
| Parts second retained | 2,006 | 2 | 6 | 2,064 | 246 | 2,310 | 438.193 | 184.278 |

The retained parts case delivers the changed 1,590-byte header and base plus the new 416-byte environment. It saves 72.75% of combined TCQ3 application traffic versus the retained whole layout. It took longer in both measured runs. There is no throughput or latency advantage demonstrated on this host. The retained two-generation CAS holds 11,872 logical bytes with parts versus 17,680 with whole. The parts resident working set uses 6,632 bytes before the consumer reconstructs the 7,758-byte buffer. Logical storage excludes SQLite pages, allocator, private inference copies and OS cache.

For k new pieces, this layout uses k providers, k inventory pages per provider and one payload per provider. The ledger accounts for k² page requests of 43 B and k piece requests of 37 B. A page response uses 10 B. Each payload adds a 9 B header. Each server charges one more read attempt at EOF. The source and receiver ledgers reconcile to 36 connections, 168 completed requests, 79,584 delivered bytes and 88,236 bidirectional application bytes over all 12 acquisitions. This excludes TCP/IP headers and retransmissions.

The limits are 5 data connections, 40 requests, 8 requests per connection, 16,384 total response bytes and parallelism 2. Each provider has one worker, one connection, 8 attempts and 8,192 response bytes. Request and original persistent connection deadlines are 3 s. Acquisition has 10 s and the receiver has 15 s. Each scan and resident set is bounded to its own full declared payload and chunk count. All sources shut down normally. No budgets were extended.

## Accounting sensitivity

Owner inputs and provider setup are local. They must be charged separately in a distributed plan. The observed parts provider input packets total 26,964 B cold and 9,492 B retained. Whole costs 18,582 B in both cases. The packet totals include local JSON, hexadecimal bytes and declarations. Receiver input sizes and full attempt timings are also retained. The cold parts path needs five separately provisioned stores.

A conditional byte model illustrates why the transport saving alone is insufficient. Charge each acquisition the combined application bytes, one raw TCV2, the previous TMR1 when present, and once each the 2,047-byte CPK2 and 3,573-byte CPV4. Assume preinstalled pins. Exclude remote provisioning, discovery and further framing. These extra charges are calculated from object lengths. No such additional metadata stream was sent over TCP.

| Charged B per acquisition | First cold | Second cold | Second retained |
| --- | ---: | ---: | ---: |
| Whole | 15,764 | 16,202 | 16,202 |
| Parts | 17,161 | 17,976 | 12,099 |

If all three reusable parts are present with probability p and otherwise the receiver starts empty, the parts second cost averages 17,976 − 5,877p B. It beats whole for p above 1,774 / 5,877 or about 30.19%. Including the first acquisition raises the two-generation threshold to 3,171 / 5,877 or about 53.96%. Full reuse saves 2,706 B across both acquisitions under these assumptions. The checker derives both ratios. Neither a cache-hit distribution nor probabilistic independence is inferred from these trials.
