# Fixed streaming comparison

The previous public study found that a label-aware fixed expert per document almost reached the row-wise upper bound. It also found that the larger menu chosen on calibration lost on five held folds. All historical and transfer outcomes in that study were previously seen. Before the present comparison we knew that 76 of the 150 original training files are singletons and that every archived main file forms one contiguous run. No new blind or externally accepted evidence is claimed.

## Fixed trials

Restore the five whole-file training holdouts and the historical main fit from v10b_route_capacity. Each fold already starts from a new fit-only seed. Reuse only its original construction at index zero, with the original experts, unmodified controls and identical 45-unit single. Reuse the earlier calibration and held groupings. Keep main A, main B, consumer and the V10b shift panel separate. Preserve every first row and every singleton. Score by whole-file macro accuracy.

The **primary development outcome** is the difference between the prior-router rule and the original per-snippet candidate across the combined 150 held files with one held prediction per row. Report the complete paired file outcomes. Keep folds separate for every gate diagnostic. No rule may be selected by those outcomes. Preserve all unsuccessful arms.

## Causal interface

A caller assigns each incoming vector to an isolated, ordered file context. Initialize each state at zero on a new file. The selector never reads the path, class, future vector, total length, eventual score or a different file's state. It has only the transferred model, current 257 integer coordinates, and the cumulative three scores of earlier vectors in the same context. Use archive order, not a presumed network sequence. An ordinary first row and any exact tie for the highest previous score use the original router on the current input. The current snippet's scores become history only after returning the current choice.

* **Prior router.** Choose the highest cumulative previous original router logit. Emit the current base plus that delta on the current vector. Update the state with the original router's three current logits. No extra model.
* **Prior teacher.** Use the original 120-step pooled control as an additional teacher. Its largest previous cumulative logit chooses one of three cells. Lock one action per cell on calibration only, before reading the new outcomes. Compare the ordinary router with each of the three constant slot choices, keep the action with maximum correct calibration mass weighted by complete source file, and prefer the ordinary router on ties, then the lowest slot. Update the prefix with the pooled control's current logits. No guaranteed improvement outside calibration.
* **Causal output averaging.** Independently emit the largest cumulative class logit including the current input for the ordinary candidate, the matched 5,400-step single, the 120-step pooled control and the original locked reference. Only the original candidate's ordinary router is used in its averaging arm. For each baseline use exactly that model's logits. This comparison adds prediction smoothing separately from expert selection. It can emit a label that none of the three experts predicted on the current input.

The reference controls in these fits are either pooled or a static single. Require exact verification against the locked artifacts. The teacher has no access to the original labels at inference. The caller must provide the correct file boundary and order, neither of which is supplied as an input feature by the original evaluator. Never send a streamed prediction as a new E3 candidate. Call the original E3 evaluator only on the unchanged artifact and controls. Report its baseline bill and separate stream recheck work.

## Diagnostic comparisons

For noncausal comparison only, route each row to the largest whole-document original router total after reading the entire file. Use lowest index on ties. This rule sees future inputs. Also compute the unrestricted label-aware maximum with the ordinary first answer held fixed and any expert permitted thereafter. Compare its original primary condition with that of the ordinary baseline, without claiming it can be implemented.

Independently replay all online predictions from the previous-vector sums. Validate expert outputs via each original constant slot variant, compare archive order to round-robin interleaving with one independent context per file, and check digit-exact ties and causal prefixes. Report model-row and matrix work, state, changes by file, corrected and regressed rows, all first answers and full denominators. No throughput, price, reward or release claim is made.
