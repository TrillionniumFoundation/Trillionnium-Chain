# Frozen expert coverage experiment

This is a new retrospective trial after the routed model and its error ceilings were seen. The goal is to increase the number of files on which at least one expert can correct an error of a fixed single-model anchor, then learn a router that realizes such corrections. The registered primary outcome is the number of those files for the main A panel. Keep B and consumer separate. A positive result for opportunity alone cannot establish realized improvement. Preserve the historical comparison, the original E3 gates and every adverse result.

Run the main and three numbered historical splits as four separate experiments. Reuse the prior source reader, file folds, public data, parent, original optimizer, family and all four E3 controls. All full classifiers start at the ordinary seed. All five fold fits start at zero. Do not fit across trials or merge panels. Every fold holds out entire files. Only train and calibration data enter fitting. Pin the resulting choices before reading evaluation panels for this trial.

## Budget and expert pool

A unit is 120 full-batch steps on the training rows. The pool contains eight classifiers in the following order. Always retain all rows. The original class-frequency normalization applies before the additional row weights.

* Index 0 reproduces the previous main calibration-selected single. Weight classes 0 and 2 by eight and class 1 by one. Use the same fixed rule in each numbered cycle. The fixed comparison is exact across studies only on the main split.
* Index 1 is the standard pooled model. Indices 2 to 4 multiply examples of their respective class 0 to 2 by four.
* Index 5 equalizes file mass within each class by multiplying by the class row count divided by its file count and the source file size.
* Index 6 gives eightfold weight to every error of the local fitted anchor and unit weight otherwise. Index 7 multiplies the same error weights by the file equalizer. On a fold only its training files may affect its anchor and residual weights.

Each pool member uses one full fit and five additional fits on the complements of the five disjoint folds. The complements cost four units together. This gives 40 units. Add five 120-step routing fits for 45 total. Fit a separate single pooled model for 45 units from the same seed. It has no role in selecting experts or routes. Record example-step costs. No claim of wall-clock, resource or energy equivalence.

## Pair selection

Keep expert 0 and rank every pair of the seven remaining experts. Compute two panels for selection only. One consists of out-of-fold predictions on training rows. The other uses full fits on calibration. Measure the fraction of anchor-error files with at least one recoverable anchor error and the file-weighted recoverable accuracy mass. Use fraction one if the anchor has no error files. Compare pairs lexicographically by the smaller file coverage fraction across both panels, sum of fractions, smaller recoverable mass, sum of masses, then lexicographically earlier pair. Carry only the winning pair into the routers. Retain every pair's counts. All rows sharing a file keep that file's total weight fixed.

## Routing decisions

Use out-of-fold predictions to define the target expert per training row. Route to the anchor whenever correct or no specialist succeeds. Otherwise choose the first correct specialist. Train five original optimizer fits from zero with these additional weights, in order.

1. Keep the trainer's equal-target weighting.
2. Multiply by the count of the row's target to give equal weight per row.
3. As in the second rule, multiply again by four on specialist targets.
4. As in the second rule, divide by source file size.
5. As in the fourth rule, multiply again by four on specialist targets.

Include six fixed additional routing choices. Use the positive and negative full logits of the anchor and each of the two specialists, in that order. For each of these six choices assign the three expert rows using the permutation with highest calibration macro accuracy. Break ties by first lexical permutation. Permute router rows before argmax so lowest-index tie handling remains exact. None of these choices retrains the experts.

Choose the final router by the highest calibration file accuracy, then more files improved against the fixed anchor, then fewer files regressed against that anchor, then earlier router. Always report every router's calibration statistics. Recommend further research only for a strict calibration gain over the best original control, all eight static pool members and the equal-budget pooled control, with at least two occupied expert slots. No recommendation grants a release.

## Evaluation

Rebuild a complete frozen bundle for the chosen candidate and run every original E3 evaluation and expert removal. Check active expert predictions and gains independently. Retain the original calibration-selected reference even if it differs from the anchor. Compare also against all fixed pool members, the same-budget single and the previous study. Include both the realized per-file outcomes and the maximum possible file gains of a free choice among the three experts relative to each comparison. For a reference outside the three experts, account for unavoidable losses. This is an upper bound with label access and never a service score. Do not change or reselect parameters on the evaluation data.
