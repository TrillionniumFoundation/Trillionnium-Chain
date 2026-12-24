# Follow-up V3F finite-population protocol

This is a prospective synthetic follow-up to the observed V3 drift counterexample. Freeze this file before computing its outcomes. Leave the conditional-mean V3 results unchanged. No historical tasks or users are admitted and no new budget is assigned to their lineage. Use a separate synthetic history only. There is no authority to adopt, reward, pay, or change consensus.

## Common target

The population in each stratum has a fixed, positive size N and fixed bounded pairs of losses for a candidate and two references. Commit all identities, population order, group-level outcome commitments and the scoring task before looking at outcomes or drawing any slot. One round covers one gain group and one retention group. Each group reveals both reference losses and the shared candidate loss atomically. Use the same four strict floors, ppm scale, owner caps, historical deny list and spending schedule as V3. Commit one mode in advance. Never choose between the modes after observing results. Preserve external head, exposure and attempted-candidate history. A local consistency check cannot establish the provenance of a commitment, unobserved outcomes or random draws.

The four targets are the actual full-population means, tested against the fixed floors. At any prefix with t pairs observed for one comparison, sum S and floor f, the final sum lies in [S − (N − t), S + (N − t)] in normalized units. Certify a strict positive if the lower endpoint exceeds N f. Certify impossibility if the upper endpoint is at most N f. In the default fixed-order mode these exhaustive bounds are the only early rules. At the final unit they are exact. No independence, exchangeability or randomness is needed. Any one impossible comparison rules out the conjunction. All four certified comparisons suffice for it.

The optional random mode requires the next slot to be conditionally uniform among the remaining groups of its stratum given the entire revealed history, with the pair of references revealed together. Precommitted values must be fixed before the draw. For r = N − t compute m = (N f − S)/r before drawing. Under the fixed-population null the conditional mean is at most m. If −1 < m < 1 apply the V3 eight factors at this dynamic m with exact or enclosing arithmetic and the same strict reciprocal-alpha comparison. If m ≥ 1 or m = −1 skip the bet. If m < −1 the lower endpoint already certifies the target. Use the deterministic endpoints in both modes. Record the first evidence crossing, first certified or impossible time, and first joint signal as prefix events. A later impossible comparison suppresses the current signal. Never use a future observation to change a previously recorded stopping event. Stop reading at the supplied prefix.

## Frozen checks

1. For the fixed-order mode use N = 32,713. Both gain references share +40,000 ppm for 16,356 rounds, −40,000 ppm for 16,356 rounds and a final zero. Retention is always zero. Repeat with the first 16,356 gain values unchanged and all subsequent gain values −1,000,000 ppm, then with all subsequent gain values +1,000,000 ppm. Also check positive gains +50,000 throughout with retention −60,000 throughout. Record the first decisive rounds and full sums separately.
2. Under a randomized single-arm gain null with N = 16, eight +1 and eight −1, exhaust all 12,870 distinct sign orders at every prefix. Use the V3 trial-one allocation 1/160. Compare exact rational and streaming first crossings. Report the probability of any crossing and the effect of sorting positives first. Check repeated or reversed signs in the other gain arm. This is an exact design calculation, not an empirical claim.
3. For N = 1,000 simulate 512 random permutations per fixed population. Use NumPy Generator(PCG64(2026122500 + index)), zero-based in table order. In each path permute the original paired gains together once. Start each arm with positives, then negatives, for the stated counts. Reversed arms use the reverse of that original sequence. Retention is constant zero. Report the earliest joint signal by round 500, by round 900 and by the full horizon, any true-null gain crossing, and the 95% Wilson interval for each Monte Carlo proportion. Record fixed-order bounds on the same prefixes for comparison. Report biased positive-first order as an invalid randomization control, separately from random-order frequencies.

| Index | Gain support in ppm | Parent positive count | Other reference |
| --- | --- | ---: | --- |
| 0 | ±500,000 | 500 | shared |
| 1 | ±500,000 | 500 | reversed |
| 2 | ±500,000 | 550 | shared |
| 3 | ±40,000 | 575 | shared |
| 4 | ±500,000 | 550 | reversed |

The computational experiment is conditional on the listed synthetic populations. Uniformity cannot be inferred from a permutation alone. Show refusal of reordered or repeated groups, changed commitments, unpinned draw history, unpaired observations, stale prior state and repeated exposure. Demonstrate that a stopped prefix needs no outcomes from its unobserved tail.
