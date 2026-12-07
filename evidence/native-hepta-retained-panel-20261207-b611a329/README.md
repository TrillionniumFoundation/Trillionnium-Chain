# Native retained-label owner: actual local evidence

This is an unqualified, same-UID development slice based on Chain
`b1b0bf48c0b37cd2c115c8c8fadb3a444013794d`. It joins retained labels to the real
private `PersistedOwnedAttempt`, hides the low-entropy label commitment, reserves
before Target Intent, and durably retires before releasing counts. It creates
no Evaluation-purpose grant, independent future panel, useful-work permission,
adoption, payment, or complete-host rollback resistance.

## Executed campaigns and source identities

| Attempt | Actual observation | Exact executable SHA256 |
| --- | --- | --- |
| campaign-v1 | The ordinary Cargo example had two links; original owner refused `HEAD_LIVE_FILE_ALIAS`. One failed prepare command, no observed worker receipt. | `269cb80bad0a4af1c4263c68fe027b071e330fbf5985eba546cb40eb995c131e` |
| campaign-v2 | 23 controls completed, then the competing caller hit `WRITER_BUSY`. Controller failed before collecting the second child. Its absent controller return status is not inferred. All command and worker cost records remain. | `269cb80bad0a4af1c4263c68fe027b071e330fbf5985eba546cb40eb995c131e` |
| campaign-v3 | 28 checks passed; 115 real commands. Concurrent reservation produced return codes `[0,1]` and exactly one actual process attempt. | `5874684014bca3978a3403eb737438f0658c086a59308ac4868568fd8ce7ee38` |
| final-wire | Final public variant name `process_refusal`; actual normal grade and actual `HEAD_OUTPUT_RANGE` refusal both re-executed, each once with replay refused. Eight commands. | `f60eb8e8c1681f47fe71e2c51dd5a57183e637a19df8bcaaa2804614d6b48803` |

The hard-link refusal was addressed by a fresh single-link copy of identical
ELF bytes, retaining the original anti-alias check. The writer race was addressed
in the actual driver: reserve the panel before opening the Node/M12 writer,
then drop the Node writer after the original Running transition is durable.
The controller now collects both children before evaluating the race assertions.

Full campaign v3 used panel module SHA256
`b450bb1347badd6db41e09819fd8e625072d79d6dc1d7a3b7b7f1aaf27f9f1ee`.
The final module is
`f3e34a8b4f73f3a4677be41b4512472814c3c1a30dcd110cd1a17c5598a5c021`.
The only module delta is two uses of the enum name `NumericalRefusal` becoming
`ProcessRefusal`: the underlying original route also refuses operational/output
errors, so the earlier name overstated the cause. The controller additionally
checks the original collector's `HEAD_OUTPUT_RANGE` stderr, whose SHA256 is
`c4538db386ce4363221f3729d1173e18377c881c2acccc5b7ecb1fa4bca0370a`.
Both complete source versions are retained; the full 28-case campaign is not
misattributed to the later executable.

The final driver SHA256 is
`e9fac320cb53a0c6b612ff7c8c531550c48fa14fd1ff04da26fb437ca83da9b0`
and final controller SHA256 is
`ef54fa657593e16b91cd3227a6493fd23641dc0b9de2889e0f88f7073fbb92b5`.
Every final Rust source is byte-identical to the compiled/tested source preserved
in [final-source](remote/final-source). The exact bindings, commands, Cargo lock
and dependency graph are in the [final validation receipt](remote/validation-v2/FINAL_SOURCE_AND_VALIDATION.json).

## Meaningful negative controls

The [full original results](remote/campaign-v3/RESULTS.json) include:

- Exhaust all four assignments of the original two-row/two-action bare label
  hash and find a unique match. This demonstrates the old dictionary exposure;
  it does not claim to break the new secret-blinded hash construction.
- Positive, negative, zero, and retention-failure arithmetic through the actual
  native process. No outcome authorizes useful work or payment.
- Actual process exits at Reserved, Running, Computed, Complete and Retired,
  followed by cold reopen; none obtains a new grade or another worker attempt.
- A second SQLite connection revokes before entry and after each of those five
  boundaries. No post-revocation grade is released; performed work remains cost.
- Budget, dispute deadline, fee schedule, claim and operation substitutions,
  plus retained label/exposure replacement. Each refuses before another worker.
- Separately restore the panel, target, or Node/M12 state. The untouched other
  once fences block a new grade. Restoring all fences or the full host is not
  covered.

## Validation: passed gates and preserved limitations

On the final Rust source, the actual Linux example built with locked offline
dependencies. Full `cargo metadata --locked --offline --format-version 1`
succeeded. The original example suite reports **40 passed, 0 failed, 1 ignored**;
that ignored entry is the child-only helper invoked by the actual process-exit
test. Strict Clippy (`-D warnings`), the six-file rustfmt check, 43 negative
source-integrity tests and `git diff --check` passed. The normal/refusal final
wire executions also passed.

The general `check_repository.py` gate **failed**, first on the absent
`evidence/pon-v1/README.md`. The inherited sparse checkout omits 880 already
tracked Markdown files and 519 link targets; the read-only inventory found all
519 in the base Git tree. The untouched original checkout has the same missing
evidence/workflow material. We did not change the checker or create placeholders.
This is not a claim that the entire repository/link gate passed. New delivery
links are checked separately against their actual local targets.

An earlier local source-integrity invocation ran 43 tests with 16 import errors
because its sparse checkout omitted `formal/pon-nakamoto-v1/bounded_process.py`.
Adding `scripts` to PYTHONPATH did not fix it; the original diagnostic guess is
explicitly corrected in [the retained local failure receipt](local-validation/PRIOR_INVOCATION_FAILURE.json).
The complete relevant source on ai395 subsequently passed all 43 actual tests.

Other original failures remain visible: the first large source-transfer launch
was `launch_unknown`; the runtime subsequently fenced that exact original job
without claiming historical nonexecution or reverting any effect. The
[retirement receipt](control-plane/launch_unknown_retirement.json) keeps
`historical_execution_outcome=unknown`, and the original identity must never be
replayed. The first successful transfer's build then failed because Cargo could
not find rustc on PATH. The next build used the installed toolchain directory.
A later validation start with relative `python3` was rejected before a job was
launched; its absolute executable retry has a separate recorded identity.

## Cost observations and their limits

The [cost summary](remote/OBSERVED_COSTS_AND_SCOPE.json) retains every campaign's
command walls and all distinct original process cost receipts, including work
whose grade was withheld by a crash or revocation. For campaign v3, 15 distinct
retained process receipts sum to **6.519430 seconds of owned collector CPU**.
The 27 target preparations sum to 349.292 seconds of command wall time, and
27 panel preparations sum to 167.312 seconds. These totals show why head-only
CPU cannot be substituted for the entire workflow cost. They are not a
training-speed or throughput benchmark; command walls can overlap and wall time
is a different unit from CPU time.

The CPU scope is collector wait4 plus reaped descendants. Caller preparation,
training, candidate search, network, GPU and unobserved historical launch cost
are not certified complete. Unknown costs remain unknown, not zero. The raw
failed `HEAD_LIVE_FILE_ALIAS` command cost and `WRITER_BUSY` observations remain
in campaigns v1/v2. The synthetic fixture provides no independent demand,
cross-user utility, Sybil resistance or model generalization evidence.

## Evidence layout and reproduction

[MANIFEST.json](remote/MANIFEST.json) binds every copied remote file. The archived
document source is retained as `.md.txt` so its historical relative links are
not treated as new live documentation; its bytes are unchanged and the original
transfer manifest is retained alongside the storage-path mapping. The transfer
archive was 562,687 bytes with SHA256
`a74aa9c6b8e929fe3cfe584d2b41466aa07e1b1c402ae7d6775f15490fe7d201`;
all 465 indexed contents were verified after transfer. It excludes private label
SQLite databases and their blinding secrets. Those databases remain in the
recorded isolated host experiment directories; no live-user material was used.

[The owner contract](../../docs/development/HEPTA_HEAD_RETAINED_PANEL_V1.md)
describes the private state machine, exact binding and reproduction commands.
[SOURCE_REVIEW.md](SOURCE_REVIEW.md) records the limited root-agent source review.
No hosted CI, merged source, deployed activation, complete-repository semantic
audit or independent economic acceptance is inferred from these local results.
