# Current-source CI follow-up

This follow-up starts at the published Circuit readback commit
`0952922ecb156c402fcbe12b502f814e95596b95`, tree
`9074b5c95f7fc83556b023218f1e69e4fc17dff5`. It addresses two observed failures
without changing activation, reward eligibility, review requirements or security
gate meanings.

## Exact current-source correspondence

[The original PQ workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47285912354)
passed its 131 metadata controls but refused the actual checkout. Independent
comparison of all 2,647 declared paths found exactly one stale entry: the required
development-plan update. The map still named Git blob
`62442ccb59e34f5b5fb1183c473bc94e085d95ac`; the published checkout contained
`9552a32a53971440787ead394b0b16c75cc947dd`.

The reviewed refresh updates that plan identity and the bounded-process source
described below. It additionally binds the existing Darwin test, its new
transition test and the exact workflow that executes them. There are now 2,650
declared paths. The four frozen V1 inputs remain byte-identical. The original V1
reader still rejects changed source; every qualification field remains false or
unset, and the current reader reports HOLD. This is neither a whole-repository
security certificate nor an assertion that the frozen campaign qualifies the
new revision.

The unchanged 18 current-source negative controls pass in 0.272 wall seconds.
Final inspection of the actual 2,650-path checkout passes in 1.111 wall seconds.
The [source-map transition](source-map-transition.json),
[validation receipt](current_source_validation/receipt.json) and original raw
outputs retain the exact changes and results. The first successful inspection
is also retained; the final map additionally removes one redundant development-
plan EOF blank line and regenerates its exact hash pins. These small metadata checks do
not repeat model training or the 131-control historical workflow locally.

Reproduce from the repository root:

```bash
PYTHONPATH=scripts/ci python -m unittest -v test_pq_corpus_current_v2
python scripts/ci/pq_corpus_current_v2.py
```

## Bounded Darwin exit observation

[The actual process-owner run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47285912197)
failed the macOS stderr-flood case when an EPERM cleanup failure replaced the
expected bounded-output failure. The retained merge checkout has exactly the
same tree and bounded-process source as the published head.

The correction retries only pending or interrupted, non-reaping exit
observations within the original monotonic deadline. It still requires exact
owned-PID exit evidence and the original strict one-shot process-group census.
It adds no grace period, fresh PID signal, permissive cleanup result or repeated
census. All original test methods remain, and 12 focused transition controls
are added to the same workflow matrix.

The unchanged original controls plus the new controls pass **96/96**, with zero
skips, errors or expected failures: 6.056 wall seconds, 0.691 parent process CPU
seconds and 1.580 child CPU seconds. Those results are Linux execution with
explicit Darwin-observation fixtures; they are not an actual macOS result for
the new commit. The original failing CI log, unsuccessful local environment
attempt, signature-only old-behavior reproducer and complete passing receipt
remain in [the sealed evidence](DARWIN_CLEANUP_EVIDENCE.zip). See
[the detailed mechanism, source review and reproduction instructions](DARWIN_CLEANUP.md).
The new composed head still requires its own native macOS CI result.

## CodeQL export remains an observed boundary

[The separate API export](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47285912206)
finished without an exact-source analysis or check after 39 observations and
its existing deadline. The default-setup configuration request returned HTTP
403. These observations do not establish that default setup is disabled or
identify why its analysis was absent. Local SARIF generation is a separate
observation and is not substituted for the missing API security verdict.

The export workflow, permissions, deadline and security gate remain unchanged.
This follow-up does not claim that the CodeQL API gate is closed or that all
CodeQL findings are resolved. It retains the original complete export artifact
instead of rerunning the same long polling loop without a changed condition.

## Retained input artifacts

| File | Bytes | SHA-256 |
|---|---:|---|
| [Original PQ refusal](pq-current-source-47285912354.zip) | 21,802 | `a25e9e961bf9683f38b464ffb405fce3bd82a6c30881b41a11c4b712baf99a8d` |
| [Original CodeQL API export](codeql-export-47285912206.zip) | 184,553 | `3671131c29b1eda8e2a91f96e66d53289728ddca9f503e02dd0b587282196db2` |
| [Darwin correction and all local observations](DARWIN_CLEANUP_EVIDENCE.zip) | 77,978 | `4aeabb832b0c851f09ced126026db4f1f030f4779057c664a1bf0f765169c7d0` |

Raw artifacts are evidence of the stated executions and errors. Their presence
does not establish useful learning, physical-cost completeness, independent
users, ordinary model adoption or production consensus qualification.
