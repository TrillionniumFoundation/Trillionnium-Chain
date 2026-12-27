# Can a trained router add value over one fixed expert?

**Yes on two exposed panels for the locked second model. No candidate earned an E3 primary score.** On the main consumer panel the chosen router reached 82.178% equal-file accuracy. Its three experts run separately scored 80.415%, 80.579% and 78.504%. The best of all 21 individual training choices on that same panel reached 82.633%. The distinction matters when deciding whether another training run is worthwhile.

The [previous attribution study](../v10b_utility_controls/README.md) found that a model with a fixed router could agree with its own strongest comparator for every possible input. Here actual training produces nonconstant routing and outcomes that sometimes improve on every constituent. This is a local development study on public Rust owner classification. All examples are retrospective. None are independent prospective tests or Hepta user tasks.

## Frozen training and a separate follow-up

[The original plan](DESIGN.md) covers six arms and their costs. We fitted them using only training, calibration and the existing seeds. All four trial choices missed at least one calibration requirement. [A second design](FOLLOWUP.md) used that result to change how we allocate experts to routes. It was specified separately before the panel replay. [Both choices](LOCK.md) were frozen before running any evaluation of the new candidates. The earlier utility study had already inspected the main evaluation panels. Local files and digests enable deterministic replay. They cannot certify chronology or data independence.

All trials use the [original V10b public inputs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/evidence/pon-native-node-v1/model-current) and the [original model family and trainer](../../../formal/pon-nakamoto-v1/experiments/model_loop.py). The ordinary split has 1,005 training and 321 calibration rows. Each [numbered learning cycle](../../../formal/pon-nakamoto-v1/experiments/learning_cycles.py) supplies a different training and calibration pair, with 332/135, 391/76 and 379/148 rows. These cycle fitting sets had not been fitted by the prior utility replay. They are historical data used elsewhere in the project. No rows, fitted weights, score or choice transfer between trials. All cycles use their existing common bootstrap.

The three cycles share zero source files, row IDs and exact content with one another across their recorded partitions. Their respective overlaps with the ordinary split are 82 files each and 581, 523 and 652 exact content records. Their outcomes must stay separate. A second archive under pon-evaluation-bundle-v1 has the same 1,005 and 321 pieces of training and calibration content as the main split. It contributes no new observations.

## How the candidate is constructed

For one unit of training, run the original inverse-class-weighted full-batch optimizer for 120 steps over n training rows. Keep the parent fixed. Materialize integer deltas and router coordinates using the ordinary quantizer. The pooled classifier after one unit is the exact archived control in every trial.

For a row x the first router chooses the lowest pooled logit. The hypothesis is that the remaining pair of classes needs the most discrimination. All three experts train on every row. The selected class gets less relative weight under the pair rule. The context rule gives extra weight to rows assigned to this route by a pooled teacher trained without their file. Five class-stratified file folds produce those training assignments. The file-context rule additionally equalizes the pre-context mass of each source file within its class. Each rule uses strengths 2 and 8. [The fitter](fit.py) retains all six models in fixed order.

For the follow-up, collect the 18 specialists and the pooled classifiers trained for 1, 8 and 23 units. Each must fit the original parent-plus-delta representation exactly. Use the negative and positive pooled matrices at those checkpoints as six possible routers. For each route independently find the most accurate expert on that part of calibration. Expert reuse is allowed.

For a fixed router g, file f with n_f total calibration rows, and F files, define

\[
M_{jk}=\sum_{i:g(x_i)=j}\frac{1[\hat y_k(x_i)=y_i]}{F n_{f(i)}}.
\]

The denominator counts the **whole file**, including its rows on other routes. A choice of experts k(j) has macro accuracy equal to the sum of M over its three selected entries. There is no constraint coupling the choices. Thus selecting a maximum independently in each row attains the optimum. Using one expert on every route is always feasible, so the optimum cannot trail the best uniform member of the pool on calibration. Strict improvement occurs exactly when no single expert simultaneously maximizes every occupied route. There is no corresponding guarantee on another panel.

[The allocation program](allocate.py) checks all 6 × 21³ = 55,566 assignments in each trial with exact integer file masses. The search uses predictions already computed per expert. It does not train 55,566 models. An independent [small enumeration](finite_assignments.py) directly scores 55,296 predictions of complete assignments over 6,912 cases with unequal file sizes. In 1,248 cases the best combination improved on either fixed expert.

| Trial | First choice | First calibration | Second assignment | Second calibration | Best fixed of 21 | Original controls for second | 45-unit single | Second recommendation |
|---|---|---:|---|---:|---:|---:|---:|---|
| Main | Context 2 | 75.350% | 4, 0, 8 | 86.121% | 83.179% | 83.179% | 77.879% | Yes |
| Cycle 1 | File-context 8 | 88.430% | 14, 4, 14 | 95.455% | 92.831% | 92.831% | 83.617% | Yes |
| Cycle 2 | File-context 2 | 87.407% | 19, 15, 15 | 87.937% | 87.672% | 88.360% | 86.508% | No |
| Cycle 3 | Pair 2 | 81.515% | 1, 2, 8 | 84.612% | 82.143% | 82.372% | 79.443% | Yes |

These recommendations are internal research decisions to inspect an arm further. We preserve the first choice and every rejected alternative. In cycle 2 the second allocation beats all individual calibration choices but falls behind the original mean merge. All four trials therefore keep the full calibration comparisons.

## Panel outcomes

Each new candidate gets its own four controls from the unmodified [control builder and evaluator](../../../formal/pon-nakamoto-v1/evaluation_bundle.py). The original calibration and panel manifests, parent, source context, integer inference, directional test and marginal comparisons remain intact. We also re-evaluate the archived model separately and check its recorded result. No archived report is reassigned to a new candidate.

The last four columns are **percentage-point gains of the second candidate**. E3 uses the strongest original control chosen on calibration. Own three compares with the most accurate single constituent on each evaluated panel. All 21 compares with the most accurate uniform choice from the larger pool on that same panel. The 45-unit column compares with the separate equal-example-step pooled fit. Both panel maxima are retrospective diagnostics.

| Trial and panel | Rows / files | First choice | Second choice | E3 | Own three | All 21 | 45 units |
|---|---:|---:|---:|---:|---:|---:|---:|
| Main A | 170 / 25 | 74.663% | 76.787% | +4.414 | −1.648 | −6.293 | −6.793 |
| Main B | 184 / 27 | 78.448% | 82.105% | +5.748 | −0.906 | −1.677 | +0.315 |
| Main consumer | 213 / 27 | 79.240% | 82.178% | +1.763 | **+1.599** | −0.455 | +0.742 |
| Cycle 1 | 114 / 21 | 83.681% | 80.214% | −4.891 | −5.500 | −11.097 | −7.318 |
| Cycle 2 | 56 / 21 | 93.838% | 93.838% | −0.560 | −3.221 | −3.782 | −1.751 |
| Cycle 3 | 125 / 21 | 70.145% | 75.449% | +7.178 | **+0.512** | −4.250 | +2.011 |

In the main trial, best_single wins calibration among the original four controls. The second candidate scores 2.854, 4.927 and 3.082 points above the historical routed model on A, B and consumer respectively. On the consumer panel its three routes receive 68, 117 and 28 rows. Relative to the calibration-selected single, the second route corrects 9 predictions and loses 3. The third corrects 18 and loses none. The first makes no change. Equal-file weighting gives 1.763 points overall. The best constituent selected **after** that panel is a different expert, leaving 1.599 points of measured complementarity.

Cycle 1 is a caution about transfer. The second route took 21 of 135 calibration rows and 68 of 114 evaluation rows. Its evaluation contribution against the locked single was 12 corrections and 55 regressions. The entire 4.891-point loss came from that route. Choosing by calibration cannot guarantee improvement under a changed workload.

The original [file-level gate](../../../formal/pon-nakamoto-v1/evaluation.py) counts improved and regressed files. The main second candidate records 4/1, 5/2 and 6/1 on the three panels. Even 6/1 gives a corrected directional requirement of 80 × 8 ≤ 128, which fails. All 42 new panel primary scores are zero. Of 126 marginal expert scores, 15 are positive. The numbered cycles account for every positive marginal. The second candidate has one in each cycle, with scores 674,815, 741,363 and 449,396 respectively. These distinct trials supply no shared A/B admission. Every main candidate fails the [preliminary filter](../../../formal/pon-nakamoto-v1/experiments/settle_model.py). No settlement ran.

Four of 42 comparisons show strict gains over their own three panel-best constituents with multiple routes active. Two involve the locked second model as shown above. The other two are **unselected** first-stage alternatives, context 8 on cycle 1 and context 2 on cycle 3. None strictly beats the best of the 21 uniform choices on the corresponding panel. Their ingredients and outcomes overlap, so these counts have no sampling-probability interpretation.

## Work and reproduction

The first search uses 1 unit for the pooled router, 4 units for five fold teachers and 18 units for specialists. Continuing that pooled trajectory without rounding between checkpoints costs another 22 units. The follow-up uses all 45 units and a separate 45-unit single model as a diagnostic only. Across four trials this is 11,377,800 fitted example-steps and 11,377,800 diagnostic example-steps for one complete replay. Re-running the experiment incurs the training work again. Choosing a single routed model from this sweep does not reduce the original search bill.

Each original evaluator call predicts eight times the panel size plus four times the calibration size. The seven new arms across the six panel contexts account for 85,288 such model-row predictions. The historical comparison accounts for 12,184 more. These counts exclude extra prediction checks, control construction, optimizing the assignment and all training. No wall time, hardware efficiency, economic unit or useful training TPS follows from these logical counts.

Use Python 3.11 or newer with NumPy and the Python cryptography dependency already needed by the ledger imports. The recorded run used Python 3.12.16 and NumPy 2.3.5. Full reproduction needs the local Git trees and installed formal sources from the pinned V10b or matching main checkout. Run from this directory.

```sh
python3 -B test_routing.py
python3 -B test_routing.py --repo "$REPO"
python3 -B fit.py --repo "$REPO" | cmp - fit.json
python3 -B allocate.py --repo "$REPO" | cmp - allocation.json
python3 -B evaluate.py --repo "$REPO" | cmp - panels.json
```

The first command skips fitting and native Python evaluator replay. The full test re-trains every arm, checks both fitting records byte for byte, and only then loads the evaluation partitions through [the replay program](evaluate.py). Floating-point training is outside the integer acceptance rules. If another numerical stack produces different locked bytes, replay stops. [The selected research model](research-model.json) contains 14,083 exact canonical bytes. Replay it with `python3 -B allocate.py --repo "$REPO" --candidate model | cmp - research-model.json`. Its artifact is `f2111bde21a2c02bca5506b298908386bff600cc2d77d4e962dc55429a076735`.

[The first fits](fit.json), [conditional allocations](allocation.json) and [full panel ledger](panels.json) retain exact numerator/denominator pairs. Arms 0 through 5 are in the frozen first-stage order. Arm 6 is the separate follow-up. The 21-member pool lists the three specialists of each first-stage arm in order, followed by the three pooled checkpoints. Primary and marginal vectors list wins, losses, mean gain, gate bit and integer score. Each contribution lists routed rows, corrections, regressions and equal-file-weighted gain.

Before any future trial, retain the same single-expert, mean, pooled and equal-cost controls. Freeze new source-disjoint files and a genuinely independent scoring window. Check route occupancy and isolated route losses as well as aggregate scores. A calibrated combination is only a research candidate until it clears the original quality and authority requirements.
