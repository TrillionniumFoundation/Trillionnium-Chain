# R6 independent continuation: ready-batch CAS trace

This record closes the missing observation boundary around the explicit
ready-batch store call. It does not establish a throughput gain, full-model
qualification, WAN service, whole-chain readiness or production activation.
The R6 storage line and the V49/HIA development line remain unintegrated.

## Exact executed source and retained evidence

The functional run used `1063f4d8a3a7fb0f45c2d086225c8dbdeafbecdc` plus the
reviewed nine-file overlay. Its patch SHA256 is
`460d32f0f6af4a70b26aa9065c2b46347e194829836b4fe97a1eadf81817cbb7`.
The publication adds this evidence and the unique plan append; none of the
nine reviewed files changes during publication. It is not relabelled as a
whole-tree execution of the eventual publication commit.

- [Exact implementation patch](raw/ready_batch_observer.patch)
- [Actual diagnostic receipt](raw/diagnostic-receipt.json)
- [Original JSONL output](raw/diagnostic-native.stdout)
- [Independent reader](raw/verify_ready_batch_trace.py)
- [Before source](raw/source-before-diagnostic.json) and
  [after source](raw/source-after-diagnostic.json)
- [Frozen 23-file bundle](ready-batch-functional-evidence.tar.xz), 186720 bytes,
  SHA256 `654d2c2275394f05656b01d8823ef55fc70e319e43e48e69b029aa4c64c7e830`.

`raw/` preserves every original bundle file, including both initial failed
compilations and the failed whole-repository check. Actual logs are explicitly
tracked as evidence despite the general runtime-log ignore rule. They have not
been replaced with successful reruns or edited summaries.

## Functional result

Opt-in library tests 6/6, opt-in example tests 8/8, default library tests 2/2,
default example tests 7/7 and legacy phase tests 7/7 passed: 30 test executions
across configurations, not 30 independent performance samples. Source-integrity
negative tests passed 43/43; project-boundary tests passed 16/16. Strict Clippy
for the affected package/all targets/observer feature, workspace formatting,
locked Cargo metadata and the R6 staged preflight passed.

One fixed synthetic 8 MiB/P2/Q64/budget-off condition retained its three original
repetitions. All three original operations passed. The new trace observed four
CAS calls and six members, with total call wall 989701631 ns. Batch sizes were
`[1,1]`, `[2]`, `[2]`; 58 independent identity/count/time/source checks passed.
The build was **dev unoptimized**. These observations validate measurement and
functional behavior only; no baseline comparison or speedup claim follows.
The 3370 materialized source files matched before/after; 42859 sparse omitted
paths were explicitly outside that comparison.

The schema is `trnm-ready-batch-cas-publication-trace-v1`. A batch ordinal binds
an observed API call, not a durable SQLite transaction ID. Member/manifest and
session identities accompany monotonic start/end/duration. A returned error
does not prove no bytes were written. Overflow or missing/unfinished timing
makes diagnostics incomplete without replacing the original API result. The
old nine-stage per-chunk observer and default selection remain unchanged.

## Gates and integration still open

The whole-repository checker did **not** pass: sparse checkout omitted the
existing `evidence/pon-v1/README.md` link target. See
[original failure](raw/repository-check.log). No full-tree or full-CI pass is
claimed, and no missing historical file or successful stub was fabricated.

[Pin differences](raw/pinned-blob-differences.json) identify two existing corpus
pins (`src/lib.rs` and `peer/tests.rs`). Both already disagreed with the actual
1063 baseline blobs before this patch. This continuation changes neither the
pin table nor any cryptographic/research gate. The older R6 staged preflight
does not implement the later pin guard; its PASS is not a pass of V49/HIA's
newer gate. Migration into the unified product needs separate integration.

[Workflow review](workflow-push-review.json) covers all 41 workflow definitions.
This exact branch does not match research push entries; no create/workflow_run
or repository_dispatch entry exists. The only branch-unrestricted push entry
is the original consumer/ledger functional readback with unrelated paths.
New-branch diff rules are not used to assert that every possible workflow will
be absent. No workflow is changed, no manual research job is dispatched, and
no PR or main merge is part of this publication.

## Historical R6 stays separate

[Original archive and CSV identities](r6-history/source-identities.json) bind
unchanged copies from commit 1063. The archive SHA256 is
`24dbf7bdca46759d8c918f81622c1a84692eff4574d673e56fdeab9aba54ae32`.
[The earlier independent receipt](r6-independent/r6_raw_audit_receipt.json)
retains its 2889 checks, 144 original observations and zero executed native
workloads. Its original script and CSV arithmetic receipt are preserved beside
it. This publication does not rerun or relabel those checks.

R6's Q1/Q64 parallel groups published 240 members in 237/208 successful calls.
Fewer calls are not fsync counts. The primary condition's order-median goodput
ratios were 0.7610539668 and 0.8432936915; the paired geometric ratio 1.2520284743
does not establish stable benefit. Historical mixed results and all failures
remain. The current batch trace adds no new ABBA performance experiment.

The sole development plan remains
[TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).


## Publication preparation record

The first evidence-preparation helper (job `1a298cfcdfd-d253-3b55`) exited 1
because the complete staged `git diff --check` returned 2. Its diagnostics are
limited to the retained original CSV CRLF, original test-log final blank lines
and patch-context whitespace. [The complete diagnostic](publication-preparation.json)
is preserved as an escaped JSON string. The original evidence bytes and hashes
remain unchanged. A separate check of the nine reviewed files and newly authored
Markdown passed. The full evidence diff check is still not claimed to pass;
no hook, workflow or repository whitespace setting was changed.
