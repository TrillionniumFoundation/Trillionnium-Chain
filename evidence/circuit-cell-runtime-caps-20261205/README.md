# Circuit Cell runtime contract: audited repair and complete source check

Date: 2026-12-05 (America/New_York).
Parent: `d078e4effd39192d3193688c43840a9d37f4509d`, branch
`fix/chain-learning-boundary-audit-20261204-5362`.

## Result

The retained Circuit reader previously accepted model limits inconsistent with
the frozen per-cell runtime, as long as the broader Circuit ceiling allowed the
claimed count. It also accepted an empty input although the producer requires at
least one input token. Self-consistent recomputed hashes did not fix these
semantic contradictions.

The repair requires the frozen `native_chat_v2` protocol, exact positive integer
model caps within Circuit caps, and actual input/output counts within each model's
own caps. Input count must be at least one; output count may remain zero. Existing
EOS/PAD behavior is preserved because the archived generation profile does not
fully specify all relevant strategies.

Final evidence:

- Twenty-five original structural negative subcases and one publication-boundary
  counterexample are retained in the original before logs.
- Two additional empty-input negative subcases fail before the lower-bound repair;
  the empty-output positive control stays valid.
- Forty focused test methods pass in the final shared checkout, zero skipped,
  0.227 seconds. The earlier 38-method results retain their earlier identities.
- Real-checkout preflight passes with 26 packages.
- Eighteen current-source negative controls pass.
- The original full source checker verifies all 2,650 declared paths on the final
  composition, exits zero, and reports `current_source_correspondence_checked=true`.
- The source-check result still reports `HOLD`, `source_revision_bound=false` and
  `production_activation=false`. Frozen inputs and path rosters remain unchanged.

The test runner is `run-focused.py REPO_ROOT`; it executes the selected engineering
tests from that checkout. Mock worker/policy/cost boundaries are explicit. No new
model inference, training, native payment, learning reward, consensus credit or
production activation occurred in this qualification.

## Original refusal and final restoration

The initial sparse checkout could not run the complete source check and returned
REFUSE. This failure is preserved. The follow-up restored the exact 1,498 missing
paths from the pinned commit, verifying every byte length and Git blob. Of the
188,251,456 restored file-content bytes, 186,517,614 were downloaded and 1,733,842
already existed in local Git. The restoration did not change the five repair,
plan and checker files. The final source check then passed without weakening its
roster, qualification flags or behavior.

`SOURCE_MAP_FOLLOWUP.md` gives the full history, independent producer review and
final identities. `FINAL_HANDOFF.json` binds the five final source hashes and the
final regression/checker outcomes. `final-five-files.patch` is the complete
reviewable change; original failures and later passes remain separate files.

## Counterpart and adoption

Producer counterpart: [Hepta PR #8045](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8045),
commit `b3b74814f230134bcce7b977cac0790c38be8e37`.

Hepta's execution binding includes producer source identity. Adoption of that
repair requires a newly frozen bundle through the existing admission path;
historical bundles must keep their original identity. This consumer fix does not
issue execution or settlement authority.

`CHAIN_AUDIT.md` is the broader repository assessment. Its initial handoff section
records the state when that audit was first written; the final continuation in
`SOURCE_MAP_FOLLOWUP.md` and this README state the completed integration scope.
