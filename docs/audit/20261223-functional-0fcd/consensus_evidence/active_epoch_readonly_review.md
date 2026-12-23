# Active State epoch candidate: read-only peer review

Baseline: `8089632b9307882fdade69e20d951bcdcf6d3d15`.
Reviewer: collaborating child agent `/root/consensus_audit/review_active_epoch`.
This is a separate static review within this task, not an independent operator acceptance or an actual native test execution.

## Findings

- All four added test cases appear structurally compilable. `Connection`, `Result`, and `Error` are in scope via the existing parent imports; `ErrorCode` is copyable.
- Same-connection no-op update changes `total_changes`. Same-connection generation write/restore covers an unchanged final active tuple.
- Foreign input correctly uses two actual autocommits, then checks the reader's `data_version` changed. A foreign no-op `UPDATE value=value` alone is not sufficient evidence.
- Both Legacy and AuthenticatedV1 backends are covered; each checks complete logical rows, normal reread, and cold reopen.
- The tests check a strengthened write-epoch refusal contract. Because the final logical database is unchanged, a successful baseline result does not prove returned State corruption or a remotely reachable attack.

## Recommended implementation ordering

1. Preserve the initial progress checkpoint; capture `admission_state_epoch` immediately after it succeeds.
2. Preserve all current namespace, State, root, and authenticated readback checks.
3. Preserve the original active tuple/slot comparison.
4. Preserve `scope.validate_consumed` before the new fence. Its `NATIVE_POST_WRITE_CHANGED` error is local-integrity / owner-stop and must not be downgraded to ordinary `STALE_VIEW`.
5. Compare the epoch immediately before `publish_commitment`, returning `STALE_VIEW` if it changed.

No inspected normal internal path writes the Node SQLite database during this reader. The callbacks found in production are progress, cancellation, budget, or observation callbacks, not database mutations. The check adds two `PRAGMA data_version` observations, so it is not a throughput improvement. It conservatively refuses even rolled-back or unrelated same-connection changes. It does not replace the Node owner or transaction isolation, and does not detect arbitrary filesystem replacement.

## Suggested existing regression selectors

- `consumed_active_reader_refuses_a_last_callback_write`
- `original_cancellation_before_and_after_a_match_is_preserved`
- `four_original_roles_are_bounded_and_a_fifth_root_never_becomes_a_receipt`
- `persisted_state_bytes_and_root_are_local_but_progress_errors_keep_their_identity`
- integration selector `test_active_state_` (cancellation/cache publication and generation-change cases)

The first three can be covered together by the broader library selector `post_write_readback`. Actual baseline/candidate results must be recorded separately.
