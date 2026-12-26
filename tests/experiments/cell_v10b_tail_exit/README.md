# The last shard and the last payment across a process exit

V10b candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. One local 150-block development history, two terms of 87 funded tasks each. Fixtures, amounts and control receipts come from [cell_v10b_catalog_handoff](../cell_v10b_catalog_handoff). The control had an orderly stop after 36 of 78 replacement slots. [cell_v10b_inflight_accounting](../cell_v10b_inflight_accounting) covered early single-owner transitions. This run tests the last aggregate write and a final acceptance with missing application receipts. All data and funds are synthetic.

## Two checkpoints in one run

Each of 15 phases starts a separate observer process. The original control completed seven aggregate passes. The fresh run completed eight, including the immediate repeat, with one additional interrupted attempt. Both have 92 cold lineage reads. The two departing children flush only their public observation to stdout and voluntarily call `std::process::exit(0)` before the ordinary session save. No thread sends any other process a signal. The driver fingerprints task, subject and receipt files on both sides of every exit. A new process reopens the same development chain, M12 journal and owner files. Scratch storage is recreated between phases and seeds are removed before the first cold read. The parent uses the exit markers for audit only. Neither child supplies the resuming process with a marker, operation list or transaction bytes.

### Height 98, after the last replacement target ACK

An isolated test build for this child adds one exit in `trnm-pon-node/src/store/storage_service/shard.rs` between the positive target check and `complete_effect`. All other steps link unchanged candidate libraries. The adapter uses original owner APIs for all storage and journal changes. Quotas and admission decisions are unchanged. The observer adds a local assertion for the expected replay type.

| Phase | M12 sequence | Durable effects pending | Committed units |
| --- | ---: | ---: | ---: |
| Saved after 9 replacement catalog duties and 36 slots | 528 | 0 | 123,068 |
| Reopened after ACK for slot 77, global claim index 164 | 695 | 1 | 171,074 |
| Reconciled by the original full plan entry point | 696 | 0 | 171,074 |
| Repeated immediately at the same tip | 696 | 0 | 171,074 |

The 4,177-byte last shard, operation, owner store and descriptor were verified before and after completion. At the first pass the 78 ordered outcomes were 77 `Done` and 1 `Pending`. The next pass returned 78 `Done`. Both included the two retained roots and an empty input cache. Neither pass copied an additional shard or charged repair bytes. The verifier still committed 13 attempts, 203,244 input bytes and 334,522 reconstruction bytes **per pass**. The original exit happened before the aggregate returned, so no completed verification report or exact CPU accounting is imputed to it. Full lineage reads and later settled owner/accounting outcomes equal the control, including both versions at height 99. The two acknowledged aggregate passes together report 26 attempts, 406,488 input bytes and 669,044 reconstruction bytes. These are native budget counters. The separate target inspections, catalog work, ledger scans and cold lineage read are outside those counters. The increase between the saved prefix and the interrupted attempt is 319,488 reserved bytes, or 3,833,856 byte-blocks for the 12-block term. The completion appended after reopening changes neither quantity.

### Height 130, after native execution and before the final M12 observation

The application saved 171 receipt pairs at height 129. The next child applied one ordinary block with the final three proof and acceptance pairs. It recorded the first two observations then exited without saving any of these three pairs. At reopen all 174 native payments had executed, 173 were recorded by M12 and 171 had application receipts.

The fixture-specific adapter starts at the retained historical anchor of claim 170. It calls `Node::growth_packet` on the current tip, requires the exact height, ID and parent, decodes six 223-byte envelopes and checks the exact ordered proof and accept identities, tasks, subjects, senders and operations. It asks the native funding owner to observe each payment before appending anything. The re-encoded PGH2 packet was 51,357 bytes. Its six encoded transactions occupied 1,338 bytes, leaving 50,019 bytes for all other packet fields. This is a local history read. No network request or payment submission occurs in the recovery process.

| Claim index | First record | Repeated record | Sequence after |
| --- | --- | --- | ---: |
| 171 | Done | Done | 1,043 |
| 172 | Done | Done | 1,043 |
| 173 | New | Done | 1,044 |

The last block exhausted 3,693 escrow units. Three 343-unit acceptance fees reduced the sponsor balance by 1,029. The sole beneficiary in these last three pairs received a balance increase of 2,664 after three proof fees. Total fees for this block were 2,058.

At height 130 the journal's historical gross and beneficiary credit each moved from 169,843 to 171,074. Native escrow was already zero and all account balances and the active tip remained unchanged. Application receipt identities recovered from the packet match every control pair. At height 150, another cold process confirmed all 174 closures, sequence 1,218 and no open budget. Historical commitments remain recorded. Measured chain fees over 150 blocks were 193,466 development units. Fees include task creation, proof, acceptance and four transfers. Gross credit is not net income.

### First trial and independent recovery

In a preliminary history we selected the generic `Node::history` read at height 130. It returned `HEADER_CODEC` on the growth-profile chain and the observer exited 1. The adapter requires the candidate's profile-specific reader. See `store/history_page.rs:185–216` and `store/growth.rs:504–519` in `trnm-pon-node`. The failed observation did not certify nonpayment. Its 12 completed phases, exit classification and driver fingerprints are preserved in `first.json`. `first-code.patch` records how the preliminary observer and driver differ from the completed run.

We kept that stopped fixture and used `retry.py` to copy the closed local history without scratch storage. On this copy the corrected ordinary observer completed the payment readback, without replaying any block or issuing another payment. `first-retry.json` binds the before/after lists, observer and complete response hash. The completed run began with a separate new genesis. Its first 12 full responses and application file fingerprints matched the first trial, then its recovery response matched the copy exactly. Only the completed run proceeded through height 150.

### Event and balance conservation

For this fixed success path, write `n` for reserved claims which have all entered their effects, `p` for effects still awaiting completion, `r` for retirements, `m` for recorded payments and `c` for closures. The expected M12 sequence is `4n − p + r + m + c` at these checkpoints. Each claim opens its own budget, reserves, starts and completes once. The other three actions append once each. The two reopened states are `4 × 174 − 1 = 695` and `4 × 174 + 174 + 173 = 1,043`. Both recoveries append exactly one event. Final closure gives `7 × 174 = 1,218`. The verifier compares these totals with receipt identities and the full terminal journal. Other lifecycles such as repairs, cancellations or multiple claims per budget need different event counts.

## Limits

This is a functional restart test on one host with a voluntary process exit, persistent files and a previously saved task roster. It does not cover interrupted filesystem writes, power loss, disk loss, branch changes, unavailable history or independent operators. One exit falls inside the owner only in a disposable instrumented build. The recovery code assumes the fixed, single unambiguous block and known checkpoint. Missing prerequisites halt this demonstration. No automatic resend, payment authorization, production activation, unrestricted consumption or background recovery is implied. A production service would need a durable cursor and explicit identity matching across branches and pages, with ambiguous cases left unresolved.

## Verification

From this experiment directory on Python 3.11 or later in a complete public experiment tree:

```sh
python3 -B verify.py
```

The checker independently rebuilds the control plans, accounting and receipt expectations. `records/extra.txt` contains the five new phase responses as canonical JSON compressed with zlib and encoded with Base64. `records/metadata.json` pins all 15 full responses, two builds, source inputs, child exit codes and per-phase durations in microseconds, plus sizes in entries and fingerprints of the three application files. For unchanged phase responses the checker resolves the exact pinned control data. No raw envelopes, mutable databases, development secrets or machine paths are distributed. Timings include different build profiles and startup costs and should not be used as throughput estimates.

## Fresh local reproduction

Use a separate public candidate checkout in `V`, Linux, Rust 1.95.0, GNU patch and a populated offline Cargo cache. Run only on disposable development data. No daemon, real account or network service is needed.

```sh
set -eu
W="$(mktemp -d)"
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
export TMPDIR="$W" RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  nice -n 10 cargo build --profile test --locked --offline -j1 -p trnm-pon-node --lib \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
nice -n 10 python3 -B compile.py --candidate "$V" --work "$W/cut"
nice -n 10 python3 -B drive.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --cut "$W/cut" --work "$W/driver" --out "$W/out"
python3 -B verify.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --cut "$W/cut" --work "$W/driver" --records "$W/out"
```

To verify both builds use the full command above. The optional preliminary diagnostic can be reproduced on another disposable copy of this directory with its sibling experiments available by applying `patch -p1 < first-code.patch` there and choosing a new work directory for `drive.py`. Only the exact height-130 `HEADER_CODEC` diagnostic corresponds to this first trial. After the child has exited, run the corrected `retry.py` from the original directory with `--checkpoint "$FIRST/driver" --driver "$W/driver" --work "$W/retry" --out "$W/retry.json"`. Here `FIRST` holds that preliminary driver's directory. Its original development files remain untouched.

The fresh ordinary build selects the candidate test profile for the checked full-state traversals. The recorded trial used the candidate's existing locked ordinary libraries without `--cargo`, one Node worker, nice +10, a requested 110% CPU ceiling and a 2 GiB memory ceiling. The stop build used a fresh directory and GNU patch with zero fuzz. The test never edits the source checkout or a shared build target.
