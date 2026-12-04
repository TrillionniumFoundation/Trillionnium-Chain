# Restore the reviewed process owner without weakening the metadata gate

Base: `74f36e5b7cfbce13dd73e98f25dd37bef06d7a94`, the published head of
[PR #1064](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1064).
This evidence accompanies the paired evaluation publication repair in the same
candidate. It does not alter a consensus profile or qualify useful learning.

## Original current-source failure

[Run 47299450442, job 144927028712](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47299450442/job/144927028712)
failed in the original two-worker control entry with:

```text
REFUSE: CurrentCorpusError: original source owner changed: formal/pon-nakamoto-v1/bounded_process.py
```

The failure occurred after 0.206456276 seconds of the private fixture scope,
before either worker started its controls. The wrapper observed 8,380,071,936
available tmpfs bytes and 2,045,935 available inodes, above the unchanged minima.
Its reaped-child CPU was zero and it removed the empty private directory. This
was an execution-owner source mismatch, not a failed test or exhausted fixture
resource. The separate 2,650-path current-source correspondence stage succeeded
and retained its required HOLD result.

The 74f source had already changed `bounded_process.py` from blob
`b8579d1ea76e8c84214570f3f08d84595bfc77b6` to
`5450411ae53b83d17de213a06f4b2412ed2d900c`. Its reviewed Darwin-only change waits
for a pending/interrupted WNOWAIT exit observation within the original deadline
before the existing singleton census. The original budget, exclusive reaper,
single census and refusal of a live/ambiguous group remain. The Linux branch is
unchanged. `reviewed-process-owner.diff.gz` retains that already-published change;
this candidate does not modify the process owner again.

The partitioned runner had retained the old blob pin. This patch updates exactly
that pin and the tmpfs wrapper's dependent SHA-256 of the partitioned runner:

| Consumer | Reviewed source | Current exact identity |
| --- | --- | --- |
| Partitioned runner | `formal/pon-nakamoto-v1/bounded_process.py` | Git blob `5450411ae53b83d17de213a06f4b2412ed2d900c` |
| Tmpfs wrapper | `scripts/ci/run_pq_corpus_partitioned_controls_v3.py` | SHA-256 `1c49890fc1224d0968677678b37f975cc81c97b054cbea6990fe85aad09cdbb7` |
| Both entries, unchanged | Original serial named owner | SHA-256 `be852b050a205c107858d49610993491d989731038d5338cfe75d1ae3cddd0cd` |
| Original named owner, unchanged | Fixed 131-test roster | SHA-256 `f9ff508f211fd8e6e14c80428ec8d06eb1ccf56c4715f9d3b9c88cb9ce62f899` |

The workflow invokes the tmpfs wrapper directly; it has no additional literal
wrapper digest. Its independent before/after committed-source check binds the
whole checkout. No historic corpus pin is rewritten. These scheduling entries
are outside the separately declared PQ source map; only the already-declared
development-plan row and dependent digests change in that map.

## Executed checks and exact limits

The added three short owner-pin tests use the real descriptor reader and loader.
The former partitioned source refuses the actual 74f owner before import. The
patched entry imports that reviewed owner, rejects the former blob pin, refuses
a modified owner's bytes before execution, and keeps the wrapper's refusal of
modified runner bytes. The tests neither spawn an owner child nor alter the
original 131-test registry. Run from `scripts/ci`:

```sh
python3 -B -m unittest test_pq_partitioned_owner_pins -v
```

`pins-before.txt.gz` retains the actual loader error and `pins-after.txt.gz`
retains 3/3 passing methods. `pins-before-literal.txt.gz` is an earlier version
of the same baseline probe whose explicit pin assertion fired before import;
the retained final probe reaches the real original loader refusal.

The separate local roster invocation uses the original partitioned entry, two
owned processes, each executing its subset serially, and the original 600-second
job/540-second operation limits. It has an explicitly local run ID and an
uncommitted-input SHA-256 identity. It does not assert `GITHUB_ACTIONS`, bypass
the CI-only tmpfs wrapper, or claim a clean committed-source workflow pass. The
original 18 plus 113 named controls, exact-once union, source checks, no-skip
rules and all false qualification fields remain mandatory. Its receipts and
streams retain the observed result separately from the three new pin controls.

The original entry completed with `PASS_METADATA_ONLY`: all 131 named methods
passed exactly once with no skips, failures or errors, split 66/65. Wall time
was 294.294688030 seconds; the reaped entry and its children used 502.806413 CPU
seconds. This is metadata-check cost, not a speed-advantage claim. The private
tmpfs root was empty on completion and was removed. During this local run the
current map was restored to its original indented byte format, changing only
the current reader's expected map-digest literal. `LOCAL_INPUT_READBACK.json`
records that difference explicitly; the original 131 test bodies and execution
owners did not change. The final reader's 18 synthetic controls and all three
pin controls were then rerun together: 21/21 passed in 0.081 seconds. No native
or hosted qualification is transferred from either local invocation.

## Separate native confirmation blocker remains open

[Required Baseline run 47299450330, job 144956734530](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47299450330/job/144956734530)
compiled its native binary successfully and started the systemd service. All
five named native child commands exited zero without a timeout. The business
test itself reported `finite_target_met=false`; the outer runner correctly
returned `CONFIRMATION_TARGET`, giving systemd an exit-code result of 1. The
native commands' protocol/accounting invariant pass does not satisfy the
separate finite confirmation target.

The original signed packets are the same in both four-second phases:

| Original observation | Attack-free baseline | Sixteen-worker pressure |
| --- | ---: | ---: |
| Signed submission acknowledgements | 7/7 | 7/7 |
| History responses | 7/7 | 3/3 |
| Independently accepted History pages | 7/7 | 2/3 attempted, 7 required |
| Required transaction independently confirmed | 1/1 | 0/1 |
| Confirmation latency | 1,896,636,653 ns | No successful observation |
| Original-window finite target | true | false |

Under pressure the third History response ended at 3,889,265,239 ns. Its replay
ran from 3,889,300,579 to 4,085,931,919 ns, returning
`PUBLIC_REQUEST_DEADLINE`. The packet's Work phase failed; admission, execution
and commit did not start for that packet. Work used 100,815,761 ns of wall time
and 9,486,560 ns of caller-thread CPU. The two preceding accepted pages' Work
phases took 602,107,752 and 802,005,292 ns of wall time, with 40,460,067 and
44,004,689 ns of caller-thread CPU.

The original kernel snapshots bind the fixed parent to quota 25,000 per 100,000
microseconds, memory 2 GiB, swap zero and 256 PIDs. At the three Work intervals,
respectively, `nr_periods`/`nr_throttled` increased by 6/6, 8/8 and 1/1. Their
whole-parent CPU-use deltas were 155,253, 205,041 and 28,439 microseconds. The
last interval retained 370,098 microseconds of aggregate throttled time. These
are cumulative whole-parent observations across concurrent work, not importer
CPU or additive single-request wall time. They show throttling during the
failed original service condition; they do not assign every delay to one cause.

All retained protocol invariants and valid-honest-prefix checks remain true.
`full_native_state_equal=false` in the failed pressure phase records incomplete
progress, not evidence that an invalid packet was accepted. Physical network
bytes, full worker CPU, disk growth and per-request RSS remain unqualified.
The four-second window, attacker count, quarter-CPU quota and qualification
flags are unchanged. This patch does not claim to repair the throughput miss.

## Evidence provenance

`ORIGINAL_ARTIFACTS.json` binds the downloaded archive digests and each retained
original member. The complete original confirmation report is stored losslessly
as `protocol-confirmation-report.json.gz`; its uncompressed SHA-256 is
`3f1c1cef26389495e1a909e26d8177c73946a976c25faac82d1dcfe88de32da8`.
The original job logs, failed fixture receipt, successful source-correspondence
report, native manifest and systemd output are also retained as lossless gzip.
No native pressure test, compilation or hosted workflow was rerun here.
