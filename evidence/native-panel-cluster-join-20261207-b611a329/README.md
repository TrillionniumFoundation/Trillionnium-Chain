# Actual retained-panel to conditional-ledger qualification

The final committed integration passed all **14 actual native cases** on ai395.
The route is the original pinned ELF, Node/M12 admission, private live process
completion, retained-label grade and retirement, followed by the original
clustered ledger transaction. Synthetic labels and artificial external cost
envelopes are declared throughout. No case establishes real-user utility,
complete physical cost, independent sampling, Evaluation permission, adoption,
useful-work qualification or settlement.

## Exact source and execution

The tested source commit is `729eb88de61b20a3c88a86d64c83564879d652d8`, tree
`fde6d97d414e80854628ec20e2928b50686166ee`. The final bridge SHA256 is
`5d74c80aa9ede24753a6a762a1f3d3c5db587b9554ec1840a5b92e1bcc23425e`;
the qualifier SHA256 is
`39c78130a24acf0b579439cc46822dae07abba781724786d4a1b1a9bfd5acb9c`.
Both exact sources and the other imported components are retained in
[SOURCE_FREEZE.json](remote/campaign-v2/SOURCE_FREEZE.json) and
[frozen-source](remote/campaign-v2/frozen-source).

The actual single-link native executable has SHA256
`f60eb8e8c1681f47fe71e2c51dd5a57183e637a19df8bcaaa2804614d6b48803`.
Its qualified native source tree is
`d21ff04b3a13589daaaf05ce146c7fd21a3fbb88`, unchanged from
[retained-panel draft #1077](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1077).
The ELF was built from the original isolated retained-panel worktree; the
integration verifies every changed Rust source hash against that build receipt
and uses that preserved executable and installed adapter. It does not rebuild a
different binary and attribute the previous qualification to it.
The unchanged ledger comes from
[clustered-usefulness draft #1076](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1076).
Those PRs remain separately reviewable; neither was merged by this work.

Final runtime job `1a250104694-e37d-174d7` completed with exit zero and complete,
durable stdout/stderr. The [authoritative status](control-plane/final-campaign-authoritative-status.json),
[runtime records](remote/runtime-jobs/1a250104694-e37d-174d7),
[commands](remote/campaign-v2/COMMANDS.json) and
[case results](remote/campaign-v2/RESULTS.json) retain the actual execution.
The final campaign used at most two concurrent cases, fresh native stores for
each case, 15 prepared panels and 12 real process-cost receipts.

## Cases and observed boundaries

| Cases | Actual observation |
|---|---|
| Positive | One worker, one closed cluster, exact lower bound `9/10`; cold replay adds no execution or wealth. |
| Two-member mixed cluster | Both actual workers retained; one cluster update with exact lower `-1/10`. The unfavorable member is not omitted. |
| Nonvacuous retention | Actual retention counts are `neither=1`, `both=parent_only=candidate_only=0`. Native retention is false, candidate loss is one, and lower is `-1/10`. |
| Missing complete-cost envelope | Real process/output/cost retained; cluster stays pending and alpha is not refunded. |
| Contradicted complete-cost upper | A declared one-second complete CPU cap is rejected by the actual outer-command lower bound, despite the nested kernel CPU being below one second. |
| Actual process refusal | Original native numerical refusal is retained; no useful grade or complete cluster is fabricated. |
| Concurrent controllers | Return codes are `[0,1]`; exactly one real worker and one cluster completion. |
| Cross-trial reuse | The same panel's global member ID is refused before another worker. Both candidate alpha allocations remain consumed. |
| Five real crash boundaries | Actual `os._exit(77)` after enrollment, after attempt intent, after execution, before ledger completion and after ledger completion. Cold reopen never launches again; only the last case reads one already-completed cluster. |
| Changed enrolled source | Changing the actual target probe after membership commitment is refused before a worker; membership and risk remain consumed. |

The five crash cases are distinct tests, so the table covers 14 cases. The
unchanged ledger's 12 tests and the repository's 43 negative source-integrity
tests also passed on the final committed integration. Their raw outputs are in
[campaign-v2](remote/campaign-v2). Expected negative-test `FAIL` receipts inside
the source-integrity log are asserted refusals, not failures of that test suite.

## Failed first campaign is retained

The first source commit `96f51153f4219ce69fe2b687b20a2f77d87f22c5` passed 13 of 14
cases. The all-wrong retention case exposed a bridge error: it checked only
`parent_only == 0`, whereas the original Rust grader additionally requires
`both > 0`. The bridge consequently returned `JOIN_COUNT_CONSISTENCY` and left
the cluster pending. It did not produce a favorable update.

The original [failed actual output](remote/campaign-v1/remaining/retention/run/member-00.log),
[pending state](remote/campaign-v1/remaining/retention/run/FINISHED.json),
[failed campaign records](remote/campaign-v1) and
[authoritative failed-job status](control-plane/initial-campaign-authoritative-status.json)
remain unchanged. The correction restores the original native predicate and
adds a direct assertion on its actual all-wrong counts. The entire 14-case
campaign was then executed again on the final commit with fresh stores; no
consumed panel or failed run directory was retried.

## Costs and their limits

[OBSERVED_COSTS_AND_SCOPE.json](remote/OBSERVED_COSTS_AND_SCOPE.json) retains both
campaigns, including failed and refused commands. The first campaign has 12
distinct process-cost receipts totaling 5.535843 collector CPU seconds; the
final campaign has 12 totaling 5.898922 seconds. These are nested native process
components, not total training or protocol costs.

The final contradicted-cap case records **0.448853 native collector CPU
seconds** but an outer-command conservative CPU lower bound of exactly
`12743261/500000 = 25.486522` seconds. The earlier metadata command is separately
retained. The two nested CPU measurements must not be added; the bridge takes
their maximum, then adds only the disjoint metadata span. The one-second
external cap therefore cannot complete this cluster.

Target preparation and installation are visibly additional work. For the final
15 panels the recorded `prepare` command wall times sum to 202.192824 seconds,
and the `panel-prepare` wall times sum to 97.702193 seconds. Different cases run
concurrently, so these sums are not elapsed campaign time or throughput. They
are not added to CPU measurements. The debug qualification executable and tiny
synthetic heads are also not a production foundation-model performance test.

Binary/source hashing outside the command spans, controller work, preparation,
installation and external training/search remain obligations of the supplied
complete-cost intervals. Those intervals are explicitly conditional assumptions
and are not authenticated by the observations. Missing coverage is never zero.

## Source gates and control-plane limits

The native Cargo graph, lockfile, original example tests, strict Clippy and
formatting are unchanged from the exact native qualification in #1077. Native
tree and source hashes were checked rather than changing the dependency graph.
The final integration additionally passed Python compilation, ledger tests,
negative source-integrity tests, development preflight and `git diff --check`.

The broad repository/source-link gate remains **unverified for this delivery**.
The preceding retained-panel run failed because its inherited sparse checkout
omitted tracked historical files. A later attempt to inventory local objects
and restore exact bytes had a launch-unknown outcome; no gate result is credited.
Its original identity was reconciled and future execution formally fenced.
The gate script was not replayed or the checker weakened. The separate read-only
retention diagnostic also had a launch-unknown outcome and was similarly fenced;
the actual failure was instead diagnosed from the retained files. Both original
unknown histories remain in [control-plane](control-plane), with no claim of
historical non-execution or rollback of effects.

These transport uncertainties do not substitute for the authoritative completed
native campaign records. They also are not represented as passing checks.

## Evidence integrity and remaining work

The public archive contains 705 files, 669681 compressed bytes, SHA256
`c51042bee4d73cdfcf5ed9146222b218bf8a5c323b70b14886da0df02a82de15`.
All 704 indexed payloads were checked against their original size and SHA256
during download and extraction; the remaining file is the
[manifest](remote/MANIFEST.json) itself. The allowlist excludes private panel
databases, blinding secrets and installed executable copies. Archived Markdown
source keeps identical bytes with a `.md.txt` suffix so its old relative links
do not become new live documentation links.

[SOURCE_REVIEW.md](SOURCE_REVIEW.md) distinguishes code/mathematical review from
actual qualification. The [integration contract](../../docs/development/HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V1.md)
states the full operational scope. Remaining blockers include real original-owner
Evaluation-purpose grants across all inherited sources and Artifact CURRENT,
independent panel administration, authenticated complete costs, genuine user/task
clustering and semantic reuse control, and complete-host rollback resistance.
Hepta ParentUse and ModelUpdate grants do not confer Evaluation authority.
No new FinalUse, model adoption, reward settlement or consensus activation is
introduced by this component.
