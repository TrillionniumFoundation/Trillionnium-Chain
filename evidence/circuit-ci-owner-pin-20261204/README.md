# Reviewed metadata process-owner pin continuation

This is a narrow source-binding repair on top of
`f9cc0074af29aee9a9fc02b76c59465826bf1aec` in PR #1066. It changes no process
implementation, Circuit evaluation logic, fixed metadata roster, timeout,
qualification flag or historical-evidence gate.

## Original hosted failure

The original [current-source job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47357389023/job/145125438955)
passed its source correspondence, distributed inventory and before/after exact
committed-tree checks. Its controls step stopped before executing the named
roster because `run_pq_corpus_partitioned_controls_v3.py` still pinned process
owner blob `b8579d1ea76e8c84214570f3f08d84595bfc77b6`, while both the preceding
#1064 source and #1066 contained `5450411ae53b83d17de213a06f4b2412ed2d900c`.

The full old/new owner comparison is retained as `reviewed-owner.diff.gz`.
Only the existing Darwin zombie-only EPERM check changed: it waits for a
pending/interrupted exited-leader observation within the original deadline
before its single census. The Linux early return, WNOWAIT reservation, process
group signal and original deadlines stay unchanged. This patch does not edit
that already-current owner; it pins the reviewed current bytes and updates the
enclosing tmpfs runner digest.

## Bounded execution evidence

- The actual old pin was reproduced against the exact current owner bytes:
  `parent-pin-red.log.gz`, expected exit 1 with the same source-owner refusal.
- `observe_owner_binding.py` passed the repaired two-level binding. It loaded
  the exact current owner, observed one real child with stdout OUT, stderr ERR
  and exit 7, and confirmed that the mismatching old pin is still refused
  before module import. It does not execute the full metadata roster.
- All 64 existing bounded-process/cleanup/Darwin/transition test methods passed
  on Linux, 2.754 seconds reported by unittest, with no skips. The Darwin
  control tests in this run use their existing controlled OS observations;
  this is not a new native macOS campaign.
- The earlier incomplete sparse materialization (one missing import dependency
  and seven missing campaign-source subtest errors) is retained separately.
  The unchanged source files were fetched with exact Git blob checks before
  the complete observations; those setup errors are not described as product
  regressions or discarded.
- A separate agent independently reviewed the two pins and full owner diff.
  That review did not repeat the 64 tests.

The 86 Circuit/intake/payment/loop tests retained by the preceding commit apply
to their unchanged source bytes. This follow-up does not turn that scoped
result into a new whole-CI pass. Full hosted named-control execution remains a
separate result.

## Historical evidence remains unavailable

The separate [retained-pressure-failure job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47357388616/job/145125437027)
requested original artifact 11531476198 from run 37730166589. GitHub returned
zero matching artifacts. The original failure log is retained. No replacement
historical artifact is fabricated and that gate is unchanged.

The plan and its existing current correspondence hashes are updated. All frozen
PQ inputs, source-read checks and HOLD/NO_GO statements remain unchanged. This
evidence grants no model quality, consensus, physical resource or production
authority.
