# Randomly verified outcomes instead of an assumed control calibration

The [paired control](paired_control.md) is useful only if it tracks the same disturbance. Here a proxy may be biased, uninformative or even reversed. The guarantee requires access to a real, independently sampled terminal result. The [reference calculator](randomized_audit.py) separates error control from the cost of finding an answer.

## What must be true

Five fixed reporters and the six views (all and each single omission) have access to fresh trials. All views must be supplied the necessary observations. At each trial, conditional on everything previously observed, X is a binary terminal result of mean p. The target is the original direction, with 1−X for the reverse. A cheap binary report W may depend on X and on the past. The pair must be fixed before an independent coin B of rate 1/m determines whether X will be revealed. The reporter cannot reject a draw, selectively lose a bad result, or change either outcome after the audit choice. Outcomes need not be independent across views. Fixed slots, truthful counts, terminal validity, and the conditional law remain requirements.

Observe the corrected score

$$Y=W+m B(X-W).$$

Unaudited cases need only W. Its conditional expectation over the coin alone equals X. The four possible values in increasing order are 1−m, 0, 1, m. Flipping both bits reverses this list. Separately retain the two counts of the audited X values. For the default design m=64. The first stage ends at n=199,249 proxies per reporter or h=26,668 real audits on that reporter, whichever occurs first.

For each direction and view run two pairs of products initialized to one, on the corrected scores and on the audited outcomes alone. Each pair uses an enable factor 1+λ(Y−q) and a close factor 1+(a−Y)/(2m). The clean pair substitutes X and m=1, with its own λ. Here q=243934234/277063967 and a=293/330. A crossing by either enable product wins, otherwise either close product closes that direction. Freeze the first decision. Opposed enables cancel. If any direction remains unresolved in any view, fill **every** reporter to exactly h clean outcomes with fresh directly observed trials. Keep the original audited observations in that total. Do not rescore the proxy on the extra trials. At the second check an unresolved direction is inactive. The number of clean labels never exceeds 133,340. The public interface accepts two checkpoints. It does not certify the supplied reports or choose a proxy.

## Size and power without proxy accuracy

All factors are strictly positive. Under p≤q the enable product is a nonnegative supermartingale. Under p≥a the close product is one. For a clean-only product a skipped observation contributes one. Conditional independence of the coin ensures this argument with audit sampling. Phase two directly observes X. At any stopping rule, the probability of ever reaching 24,000 under the respective null is at most 1/24,000 by stopping at the first crossing. This holds for each predetermined retained set even when the ultimate choice of view depends on the reports.

Charge 6×2×2 thresholds for any false enable (0.001) and 6×2 for early closure of the true strong direction (0.0005). For the latter consider a potential continuation even if all decisions froze early. In the clean stream the next selected X still has conditional mean p before revealing either current bit. Equivalently, at each opportunity integrate the independent coin first and skip the unselected outcome. There are finitely many opportunities and exactly h selected trials per reporter in the completed continuation. No independence of a final sample count and its values is needed.

Use the integer log construction in [paired_control.py](paired_control.py), scale S=10⁹, inverse power ρ=3/4, upward threshold L. A stored weight never exceeds the scaled log and loses at most two ticks. If M bounds the conditional mean of the factor raised to −ρ, the probability of being below L after k selected increments is at most

$$\exp\{\rho L/S-k(1-M-2\rho/S)\}.$$

This follows by taking the inverse-power product, dividing each selected step by M and applying Markov's inequality. Each retained clean view has at least 106,672 labels. The [certificate](randomized_audit.json) requires 106,671 to bound the miss by 0.0485/6. Adding all three error charges leaves at least 95% probability of the correct direction simultaneously in every view whenever p≥a or 1−p≥a. This proof uses a fixed p, or the corresponding uniform one-sided conditional bounds. It gives no forced choice inside the gap.

## Accuracy affects the expected audit bill

For this part only, suppose the probability of disagreement between W and X conditional on the past is at most η. For either tested factor let R(y) denote its inverse power rounded upward. With disagreement probabilities d₀ for (X,W)=(0,1) and d₁ for (1,0), the conditional moment is at most

$$
(1-p)R(0)+pR(1)+d_0[(1-1/m)R(1)+R(1-m)/m-R(0)]
+d_1[(1-1/m)R(0)+R(m)/m-R(1)].
$$

The calculator uses η times the larger positive bracket, or zero when neither is positive. It evaluates the first two terms at a for the strong enable and 1−a for the opposite close. The schedule makes the union of these twelve terminal proxy misses at most 1/2,000 on the full hypothetical fixed-length stream. The probability that any reporter reaches h early is bounded by 5(1+1/m)^n 2^(−h) using the binomial generating function. When this is at most 10⁻⁶, expected clean outcomes under a strong direction are at most

$$5n/m + 5h(1/2000+10^{-6}).$$

The uncapped potential first stage has expected audit count 5n/m. If neither exceptional event occurs all directions have frozen and no top-up is needed. Otherwise charge a full additional budget. No independence of the exceptions is required.

|m|η|Maximum proxy labels|Upper bound on expected clean labels|
|---:|---:|---:|---:|
|4|0.004|215,600|53,967|
|16|0.004|351,845|22,058|
|64|0.004|996,245|15,634|
|64|0.010|1,746,895|27,363|
|64|0.050|6,475,205|133,340|

The last row uses the hard cap. Comparing the third row with always collecting the full 133,340 direct labels gives a sufficient proxy price below 117,706/996,245 of a direct label, before orchestration. This comparison does not establish an advantage over a direct sequential test that stops early. If no trusted outcome can be obtained, the procedure cannot be used. Corrupting the audit choice, controlling when a terminal result is returned or selecting a favorable design after seeing its performance voids the interpretation.

After project preflight run these checks here. The regression for an unresolved view includes an extreme reporting process. A preliminary test used 7/8 positive scores, which already closes the direction. Both that closed case and a genuinely unresolved case are retained.

~~~sh
python3 -B randomized_audit.py | cmp - randomized_audit.json
python3 -B -m unittest test_randomized_audit
~~~
