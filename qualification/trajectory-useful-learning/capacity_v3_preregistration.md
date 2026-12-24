# Capacity V3 frozen synthetic protocol

Freeze this protocol and the prior-exposure commitments before generating any simulated outcome. The previous finite-panel replay and all of its negative results stand. No historical accuracy, task or user may be counted as a new observation. This is a separate synthetic study with no authority. It cannot obtain a new budget for the earlier lineage. Deviations, if any, must be recorded against this file.

## Owner and arithmetic

- Use the V2 Plan, Proposal, Group, exposure, trial and digest rules. Bind the study, candidate and both references before disclosing results. Preserve a single external owner history across attempts, including cancellations, known training and calibration material, every disclosed group and every update alias. Never accept a missing or substituted prior head. The read-only research calculation does not certify durable custody, enrollment or uniqueness of that history.
- The prior deny list is derived solely from the source and group identities already disclosed by the historical panel with canonical digest `06c71ef75ca75dd7593a7263d5c3db45caa6656e292266ab6dffaed77cbe8128`. Store only domain-separated hashes of those identities. Reserve 109 training identities plus 55 pairs of source and group identities. With no further prior exposures, the V2 limits of 131,072 identities and 65,536 groups allow at most 65,426 additional groups. The simulated design uses one gain group and one retention group per round, hence 32,713 rounds. This upper bound ignores tighter physical object and runtime limits.
- Set synthetic study alpha to 50,000 ppm. Trial t gets per-comparison alpha 0.05 / (4 t (t+1)), including incomplete attempts. Trial one uses 1/160. No study may spend the same owner allocation twice. Four one-sided comparisons use two references (parent and strong control) in each of two strata. Floors in ppm are 0 for gain and −50,000 for retention. Losses are bounded integer ppm. D = reference loss minus candidate loss, scaled to [−1,1].
- For each comparison form eight accounts with b in (1, 2, 4, 8, 16, 32, 64, 128). Each starts at 1 and multiplies by 1 + (D − floor) / (b (1 + floor)) using normalized units. Latch the first strict crossing of their arithmetic mean above the reciprocal alpha. A tie is insufficient. A joint statistical indication needs all four latches, possibly at different times. Do not let this diagnostic change an original V2 result, issue credit, authorize adoption, or make a payment. Missing measurements never become zero.
- The null for a given comparison bounds the conditional mean by its floor before every next observation given all prior observations, routing, previous trials and selections. The choice of unit, task assignment, comparison and whether to observe must precede the outcome. There is no promise for a fixed full-window average alone. No independence between reference arms is assumed for the proof.
- Compare to V2 Hoeffding at each **separate fixed horizon** under the same alpha and paired differences. Never combine V2 and V3 by choosing the more favorable one. Compare the V3 indication by that horizon. No multiple V2 looks are used for its positive decision.

## Registered synthetic campaign

Use 16,384 paths per scenario. Python NumPy Generator(PCG64(2026122400 + scenario index)), with zero-based indices in table order. At successive round numbers 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32713 draw independent binomial counts for each increment. Process random arms in gain parent, gain reference, retain parent, retain reference order, skipping constants and duplicate draws for shared arms. Observations within each block are exchangeable independent binary samples given the specified arm model, except for the two deliberately invalid stress cases. No extra groups are counted for two references. Report joint indications, any individual false crossing among true nulls, Monte Carlo proportions and two-sided 95% Wilson intervals at each horizon. Report deterministic stress probabilities exactly when available. The grid measures a particular stopping policy. It does not simulate all possible intermediate stopping times.

| Index | Label | Gain differences in ppm | Retention differences in ppm |
| --- | --- | --- | --- |
| 0 | all_null | Two independent ±500,000, p(+) = 0.5 | Two independent −50,000 ±450,000, p(+) = 0.5 |
| 1 | one_null | Parent +100,000, reference ±500,000, p(+) = 0.5 | Both zero |
| 2 | shared_null | One shared ±1,000,000, p(+) = 0.5 | Both zero |
| 3 | weak_low_variance | Two independent ±40,000, p(+) = 0.575 | Both zero |
| 4 | weak_high_variance | Two independent ±500,000, p(+) = 0.506 | Both zero |
| 5 | stronger | Two independent ±500,000, p(+) = 0.55 | Both zero |
| 6 | retention_failure | Same law as stronger | Both −60,000 |
| 7 | dependent_stress | One shared fair sign times 1,000,000 fixed for the entire path | Both zero |
| 8 | drift_stress | Both +40,000 for 16,356 rounds then −40,000 for 16,356 rounds then zero | Both zero |

The two weak alternatives both have a 6,000 ppm expected gain. The stress cases break the conditional-null interpretation and are excluded from valid error-rate claims. For the constant-sign stress draw one Bernoulli per path. For the drift stress compute the path deterministically. Synthetic comparisons are signed differences realizable by bounded losses, including shared candidate losses for both references. No synthetic result is a claim about the historical action data.

## Independent cross-checks

Exhaust all 4,096 length-12 paths with gain ±1 and equal probability, using all twelve stopping points and exact rational products. Cross-check the finite-horizon crossing probability and strict inequalities. Check integer or rational boundary comparisons against an independent direct implementation, verify repeated exposure and stale-head refusals, cross-trial budget accounting and known-source retention. The executable read-only profile and simulated study share the same rule. Publish the reproducible script, aggregate counts, conditions, refusals and counterexamples with the final interpretation.
