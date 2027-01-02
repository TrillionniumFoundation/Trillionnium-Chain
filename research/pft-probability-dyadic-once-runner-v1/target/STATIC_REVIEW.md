# Source/static review record

## Recorded activity

- Read the 141-line dyadic simplex theorem and pinned its exact SHA256 in SPEC.md.
- Checked applicable ancestor locations before writing; no ancestor AGENTS.md exists
  for this new sibling directory. Chain/AGENTS.md belongs to a separate child tree.
- Created only this new probability_dyadic_simplex_v1 directory's files.
- Parsed Python ASTs without importing them. The metadata report records exact results.
- No quantizer, reader, serializer, tests, model, dataset, solver or timing experiment ran.
- No Git branch/ref update is part of this source delivery.
- Original Stage1 thirteen files and legacy nine product files were not edited by this work.

## Static mathematical checks

- Ceil lower bounds inherit integer capacity from a feasible grid anchor.
- S=0, S'=0, V=1 and R=0 have explicit code paths.
- Writer sorts exact remainders with ascending index ties; reader uses independent
  selected/unselected pairwise inequalities and 0/1 increment checks.
- Writer uses sum((x-ell)*(g-min g)); reader uses g*x minus the exact minimum linear
  value over the lower-bounded simplex. Both use the actual saved x.
- The p2 theorem example is hand-checked as eta=1/2; the p4 example has constant
  gradient and eta=0. These are static expected results, not program observations.
- Coefficients are explicitly bound; count provenance and extra coefficient rounding
  error remain the bridge's responsibility.
- The reader and writer share Fraction, bounded input/arithmetic infrastructure and
  exact z. This shared dependency limits independence and is not hidden.
- Host profile and exact rational/hex roundtrip checks are explicit. General addition
  order follows the theorem; runtime examples check only two orders.
- Normalized fraction, temporary integer, category, record and dimension limits
  cause classified refusal; no limit is silently relaxed.

## Limitations and unresolved execution status

- Four new Python files and six fixed synthetic test groups are authored; no group
  has a runtime result yet. Syntax parsing is not a functional test.
- This package does not establish full Gaussian reference accuracy, count provenance,
  global convergence execution, model quality, deployed native ABI or economics.
- Helper counts are not CPU/time/usefulness units. Writer-reported history is not
  independently authenticated by the reader.
- A valid input may exhaust a normalized working-bit budget. Fixed p<=53 can also be
  insufficient for a later chosen epsilon, which must be handled by the bridge.
- A separate frozen once-only audit runner is needed before any first execution
  if complete invocation/cost evidence is required; it is not fabricated here.

## Independent mathematical review scope

The fbsde_theory agent statically read the initial three numerical sources and
reported no substantive mathematical or arithmetic-budget issue, with no execution.
That read covered common SHA256 9a2ead380efda45291d28c0754da5d37494f6dc1252ef278f7f6dddbc97b35ea,
writer ccc63ba58abd21bc7d3cde62de079b192b15bbce5edd61b9948b2c4cf7dd2a82,
and verifier 6610d30c8fe0f4639dddaacd6d60e308688832eeb65075ba72245152d38c8383.
Before freeze, common was tightened to precompute bounded JSON byte size before
whole-record encoding; rational mathematics and writer/verifier sources were unchanged.
The final common identity is recorded in SOURCE_FREEZE.json for root's review.
