# Renew a cached V5 release and return to its parent

With both releases already in the same local store, the consumer completed **60 of 69** scheduled reads under earlier renewal and **48 of 69** under later renewal. The twelve extra successes break down evenly between uninterrupted child use and prompt rollback to a usable parent. Each matched pair reached the same three byte-for-byte TAS1 selection snapshots. In this adapter a snapshot records the choice and its local history. The selection alone gives no assurance of continued eligibility to load the bytes.

These are counts for a fixed synthetic schedule on one host. They are unsuitable as uptime, latency or network throughput estimates. CPV4 governs publisher authorization of specific content. This experiment supplies no per-user permissions, Hepta FinalUse, production keys or chain reorganization.

## What ran

The frozen `cell_window_selection` and `model_window_retention` fixtures bind a parent (old72) and three alternative children (new72, both72 and all185) to independent development histories. Each trial stages only the parent and **one** child into a fresh CAS. The six trials pair each child with each schedule. The second pair reverses the order. No new blocks are produced.

* M09 `fetch_complete_version` reads a parent from five single-file loopback servers and one changed file from a sixth process for the child. Source processes exit and their directories disappear before issuance and selection. The receiver opens its CAS read-only from then on. Each tick ends with the same main database digest.
* Each release gets a separate short-lived publisher process. It creates a temporary development key in memory, writes a CPK2 roster and signs three CPV4 statements as the controller advances. Only public documents are written in the private temporary directory. The first catalog reads these directly. The subsequent access commands also compare their exact file hashes supplied by the controller. The captured records keep hashes and lengths. Temporary credentials and model files are discarded.
* At tick 120 the catalog checks both signed contents and calls `observe_candidate`. A separate controller holds the latest TAS1 recovery floor, current sequence for each release and monotone development time. A fresh process for every selection attempt and scheduled read opens the owner journal at that floor. `authority.rs` calls `verify_cached_at_with_pins` and then `content_at` on success. See `trillionnium/crates/trnm-data-availability/src/cell/pq/content.rs`. For a decision the adapter requires these checks before calling native `decide`.
* On a successful scheduled read, `admit_local_version` and `with_selected` guard the actual callback. The existing adapter installs the 3,988-byte signed environment, reconstructs 7,758 ILM3 bytes including a repeated expert, and verifies M06 decode, re-encoding and artifact identity. The adapter computes integer predictions using the public task material. All 108 callbacks matched Python on all 37 rows, yielding 3,996 comparisons. Correct counts on H, A and B were (6, 6, 0), (6, 0, 6), (7, 6, 6) and (25, 6, 6) for the parent and three children in the order above. These are repeated public rows.

## Renewal and rollback

The fixture passes integer clock values to native APIs. It never changes the system clock. All intervals include their start and exclude their end. Both issuer keys are valid on [120, 141). Statements take effect at issuance, before any action and the single scheduled read at each tick from 120 through 142. The latest issued sequence is supplied externally.

| Statement | Earlier renewal | Later renewal |
| --- | --- | --- |
| Parent 1 | [120, 129) | [120, 129) |
| Parent 2 | [128, 137) | [133, 137) |
| Parent 3 | [138, 150) | [138, 150) |
| Child 1 | [120, 126) | [120, 126) |
| Child 2 | [125, 140) | [128, 140) |
| Child 3, signed withdrawal | [131, 140) | [131, 140) |

At 120 the owner adopts the parent, then the child at 122. At 131 a separate command checks the fresh signed child withdrawal before requesting a rollback. Earlier renewal permits a return immediately. Later renewal leaves the parent grant expired at 131 and 132. The adapter declines to call `decide` on those attempts. The journal still selects the withdrawn child, whose scheduled reads produce no predictions. At 133 a fresh parent grant allows rollback and the journal advances to revision three. Each successful decision uses the same local release evidence and revision in the paired runs. The application review digest omits the tick and CPV4 document, which explains the matched snapshots.

| Scheduled reads across three children | Completed | Expired statement | Withdrawn | Key expired |
| --- | ---: | ---: | ---: | ---: |
| Earlier | 60 | 3 | 0 | 6 |
| Later | 48 | 9 | 6 | 6 |

Later renewal loses ticks 126 and 127 to child expiry and 131 and 132 to the delayed rollback. Both schedules lose tick 137 to parent expiry, resume at 138 and lose 141 and 142 when the key expires despite the later statement end. Each successful rollback is explicit. The experiment assumes an up-to-date controller, serialized effects and clean process exits. It leaves durable recovery of that controller, trusted time, treatment of delayed owner messages, coordination with a changing chain and key replacement open.

### Holding an observation across a change

Six extra processes per trial obtain a valid observation, wait one tick and independently call `proof.content_at` against the current expected sequence and `with_selected_commitment_guard` against the earlier floor. The guard callback only sets a flag. These checks never invoke inference. In `held` the outer status refers to the initial verification. The returned value records the later content result, guard flag and new expected sequence.

| Ticks | Earlier content / selection still matches | Later content / selection still matches |
| --- | --- | --- |
| 121 to 122 | current / no | current / no |
| 124 to 125 | new sequence / yes | current / yes |
| 125 to 126 | current / yes | observation expired / yes |
| 130 to 131 | new sequence / no | new sequence / yes |
| 136 to 137 | observation expired / yes | observation expired / yes |
| 140 to 141 | key expired / yes | key expired / yes |

Across 36 held observations the native checks returned 12 current, nine changed owner contexts, nine expired observations and six expired keys. Nine selection guards saw a different floor. In the changed contexts only the expected sequence changed. The old observation cannot itself report the meaning of the newer statement. The separate signed withdrawal check supplies that evidence at 131.

### Finite schedule model

Let u be the second child issue tick (123 through 130) and v the second parent issue tick (127 through 136). Hold all other events fixed and retry the rollback once per tick until successful. Three losses are fixed. The two disjoint additional gaps run from tick 126 up to u and from tick 131 up to v when the respective deadline is missed. Completed reads therefore equal

```text
20 - max(0, u - 126) - max(0, v - 131)
```

The checker enumerates all 80 pairs independently of this formula. The range is 11 to 20 and 20 pairs attain the maximum. This is a conditional model. Only the two schedules in the table ran natively. For this workload the parent grant needs to be ready by rollback demand at 131. Its previous expiry at 129 falls during child service.

## Accounting

Each trial transfers 11,794 payload bytes over six TCP connections and 32 TCQ3 requests. Parent and child respectively use 10,499 and 1,609 response bytes, reconciled with provider ledgers. Request sizes are reconstructed as 43 bytes per inventory query and 37 per object request, giving 1,260 and 80 bytes. Total application traffic across all trials is 80,688 bytes including 70,764 payload bytes. This excludes TCP/IP overhead. All later model reads are local.

The two-version cache holds 14,695 logical bytes in six chunks and nine manifests. Recorded receiver file lengths total 90,216 bytes per trial and the adoption database is 40,960 bytes. The two 2,047-byte rosters and six 3,573-byte statements occupy another 25,532 bytes per trial. Parent and child TCV2 sizes are 3,356 and 3,388 bytes, with 783 bytes of parent TMR1 for the child. These declarations are carried inside repeated local commands.

The verifier reconstructs 4,441,728 bytes of compact local process inputs across six trials, including newlines on interactive commands. Provider and fetch setup accounts for 354,160 bytes, issuer bootstrap for 113,668 and subsequent commands for 3,973,900. These are local stdin costs, including repeated hexadecimal declarations. They exclude replies and must be kept separate from TCQ3 traffic and raw object sizes.

There are 216 fresh CPV4 checks comprising 12 catalog entries, 24 pre-decision checks, 138 scheduled reads, six explicit withdrawal checks and 36 held starts. Of these, 174 reserve one full scan of 10,204 bytes and five chunks, totaling 1,775,496 bytes and 870 chunks. The remaining 42 stop before reservation. These counters exclude loader copies, database activity and the later observation checks. They measure budget reservations and cannot estimate physical disk I/O.

## Replay

Use the repository root, Git, Python 3.11 or newer and Python cryptography. Keep the earlier public experiments used by `cell_window_selection`. The offline verifier reconstructs identities, policy, evidence, decisions, transport, timing boundaries, local commands and per-row predictions. It checks captured hashes and dispositions. A fresh run is needed to repeat native signature checks with new keys.

```sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/model_window_retention/verify.py
python3 -B tests/experiments/cell_window_selection/verify.py
d=tests/experiments/cell_window_authority
python3 -B "$d/verify.py"
```

For live replay use Linux with initial niceness zero, Rust 1.95.0 and locked dependencies already cached offline. The launcher checks 1,781 public inputs against Git object `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`. It hashes the earlier selection helpers and builds an independent Rust executable from the current adapter plus the retained public support code. Development clocks are independent of the original TCQ3 service limits and the 15-second content operation budget.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_window_authority
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B "$d/experiment.py" --work "$w/build" --out "$w/records"
python3 -B "$d/verify.py" --records "$w/records" --work "$w/build"
```

The capture used `--cached PATH` on both commands for an existing read-only build and `--window PATH` for a copy of the original plan and six observations at the same depth relative to the repository root. With `--work` the checker compares the executable, generated Rust inputs, embedded pins and nine linked libraries to the corresponding receipt. Expect fresh document digests, ephemeral ports and timing differences. The six captured runs used a single build. A preliminary compilation stopped on an included file header before trials began. The launcher now includes the retained Rust adapter from its first import through the code preceding its main function.
