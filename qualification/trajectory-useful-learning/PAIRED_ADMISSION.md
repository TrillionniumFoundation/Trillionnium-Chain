# Paired evidence on a fixed deployment

[Calculator](paired_admission.mjs) · [Tests](test_paired_admission.mjs) · [Finite table search](rollout.mjs)

Use a fixed list of available models and one earlier selection f. Each entry rows[model][question][cohort] is a binary success, or null on a predeclared exclusion shared by the two models. The caller must ensure matching question identities, immutable model artifacts and the same exclusion rule. The program checks shapes, binary values, availability and paired missingness on each deployed edge. It cannot verify those external assumptions.

Require independent identically distributed fresh questions within each cohort, with both outcomes observed for every included pair. Arbitrary dependence across cohorts and edges is allowed. For an edge that changes models, let p and q denote probabilities of improving and losing a binary outcome. The mean change is p−q. Conditional on the number n of discordant pairs, the number W improving is binomial with parameter p/(p+q) if p+q>0. Under p≤q, its upper tail is bounded by that at one half. At n=0 return 1. All arithmetic for this tail and its comparison to 1/20 is exact.

For one fixed policy, require **all** changes to show positive gain in **every** cohort. A policy violating this has at least one true component null. False acceptance implies rejection of that component, an event of probability at most 1/20. This intersection-union test consequently needs no independence between components. Only identical model indices are exempt, which presumes identical behavior in both settings. A different model with equal observed results has no evidence of strict improvement. Non-rejection cannot establish harm.

This stringent gate is for positive gain, a sufficient condition for non-regression. Only accepting or declining the whole fixed policy is covered. Picking a subset of edges, searching candidate policies on this same test, or repeated peeking requires a different analysis. If there are only four discordant pairs even a clean sweep gives 1/16. Five wins without a loss give 1/32. A highly accurate model may have too little disagreement to qualify its successor.

Run `node test_paired_admission.mjs`. The tests include every binary string through length 13, a 4096-pair boundary, equal observations, common and unmatched exclusions, and structurally unchanged edges. Pure-function tests also executed under V8. Offline analysis only. No protocol or accounting actions.
