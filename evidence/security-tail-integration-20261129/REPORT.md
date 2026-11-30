# Security dependency integration through the current Chain candidate

## Result and review scope

This draft combines the reviewed curve25519-dalek 5.1.0 dependency repair from
PR #1038 with the retained legacy-tail controls in #1039 and the truthful
evaluation-deadline completion behavior in #1040. It preserves both lines of
history. The intended Git parents are the exact #1040 head
`d774428c05efc56d4a7e9e22b432e1a02077e60d` and the #1038 head
`09fe1af870afc847875e25b6cf0090c7912fb946`; their common base is
`1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`.

There are 17 changed existing source files. Fourteen have exactly the reviewed
#1038 postimages. Three overlapping files require an explicit integration:
the current corpus map, its independent reader, and the development plan.
The plan retains both historical appendices and adds a distinct continuation;
old per-stage counts are not rewritten. The four original #1038 evidence files
are carried forward as historical evidence, with their original bytes.

## Changes

Both Cargo lockfiles retain the exact normally resolved 5.1.0 bytes already
reviewed in #1038. The independent comparison checks all 188 native and 155 fuzz
package records, every dependency-edge value, and raw bytes outside the version
and checksum of curve25519-dalek. All 26 package manifests remain identical to
the first parent. There is no new dependency resolution, feature change,
backend switch, policy exception, workflow edit, production Rust edit, or
production activation.

The current corpus has 60 replacements: the 58 in #1039 plus the two original
lockfile paths. The 2,613 frozen pins, 34 additions and 2,647-path union are
unchanged. The complete declared union matches the first-parent Git tree or
the independently verified current candidate bytes. The legacy-tail test
remains exact Git blob `22b3e470e8a4fa39d345ec39de25d024eac340ba`.
The map and independent reader bind the combined bytes rather than either
earlier source state.

## Actual validation

The original project preflight, original Rust 1.95.0 workspace formatting check,
and final whitespace check completed successfully. The 17 source identities
were unchanged before and after these checks. The independent two-lock and
26-manifest preservation comparison passed. The structured results record
all source identities and exact command receipts.

The first formatting attempt failed because an original out-of-workspace fuzz
support module was absent from the sparse checkout. The exact file from the
first parent was restored and hash checked; the unchanged original formatter
then passed. The failed attempt remains in the evidence.

**The combined metadata suites, native tests, strict Clippy and supply-chain
policy check have not been represented as locally passed.** They remain
required on the final committed source through the original hosted workflows.
The prior #1038 results (308 metadata controls, seven signature controls,
and both original dependency-policy invocations) belong to that earlier source
and advisory snapshot. They are not relabeled as executions of this merge.

## Source recovery and preserved failures

The original local execution environment became unavailable during preparation.
The final candidate was reconstructed on the configured ROG host from the exact
canonical Git commit/tree, verified read-only copies, and exact GitHub blobs.
The canonical sparse checkout has the original native workspace source and
manifests; it is not a replacement implementation.

Two initial bulk checkout transfers failed with HTTP/2 early EOF and HTTP 408.
Exact object restoration then established the canonical first-parent checkout,
clean worktree and allowed development branch. Subsequent reads disable
implicit lazy fetching. The original project boundary passed before source
edits.

Full local current-corpus hydration remained incomplete. An initial explicit
blob fetch failed during Git revision negotiation; a corrected batch procedure
using the installed Git 2.53.0 promisor-fetch argument sequence completed three
batches and reached its original 90-second deadline on the next batch. These
failures and partial progress are retained. They do not justify weakening or
skipping a corpus requirement. The complete original corpus and native gates
are delegated to the unchanged hosted CI on this concrete commit.

## Remaining qualification boundaries

This stage addresses the observed dependency-policy refusal and integration
of its source bindings. It does not assert a complete Chain security proof,
successful four-second pressure qualification, a new foundation model, useful
training gains, independent end-user adoption, or consensus activation.
The separate commit-phase diagnostic continuation must bind and qualify its
own source; this dependency merge grants it no inherited runtime qualification.

The GitHub connector was independently verified as administrator ProfHepta.
Publication uses that authorized connector; it is not described as a successful
HeptaRuntime local GitHub-channel invocation.

## Evidence

`RESULTS.json` contains the independent preservation observations and actual
preflight/format command results. `FILES.json` binds every member of the raw
evidence archive, including failed transfers, original formatter failure,
restoration, merge inputs, integration helper, exact implementation diff,
and completed source checks. The archive is bounded source/command evidence;
repository files available at exact Git parents are not redundantly copied.
