# Deciding when a new head may replace a legacy action

[Order statistics](overlay_cut.py) · [Enumeration](test_overlay_cut.py)

Take an independently fitted selector. At each fixed observed position it proposes a new action and a scalar score. Above a global cut the new action replaces the legacy output. At equality, keep the legacy action. The action sets are disjoint. An **old trace** has only old targets. Give it one score, the maximum over all of its positions, including any positions where the old model already failed.

## Predictive interpretation

Use n old calibration traces and a target rate q with 0 ≤ q < 1. Take the order statistic with one-based index k = ceil((n+1)(1−q)). If k exceeds n, disable replacement. Otherwise fire only for scores strictly above this statistic.

Assume the n calibration trace scores and one new old-trace score are exchangeable conditional on all previous fitting decisions. In any sorted multiset of n+1 scores, leaving out a score that will fire requires it to be strictly larger than at least k others. There are at most n+1−k such indices, including when ties occur. By symmetry the probability is at most (n+1−k)/(n+1) ≤ q. The bound controls one whole trace, without independent positions. Taking separate position quantiles does not in general do this. Failure of a previously correct trace requires a replacement, so its **unconditional** loss probability among old traces has the same upper bound. This does not control conditional risk given that a trace was previously correct. Nor is it a simultaneous guarantee after choosing among selectors or rates on those calibration records. Distribution shift, repeated tuning and different arrival rules need separate evidence.

## A retrospective ceiling independent of exchangeability

Fix a scored panel. Each previously correct old trace is lost exactly when its maximum score exceeds the cut. An already incorrect old trace cannot become fully correct by predicting a disjoint new action. Hence a cap of B lost old traces means at most B of the protected maxima may lie strictly above the cut. If B is smaller than the protected count, take the (B+1)st **largest** protected maximum. This cut satisfies the cap, and every strictly smaller cut loses at least B+1. New target positions that are correctly ranked are gained monotonically as the cut falls. Counting those strictly above this cut gives their exact maximum under the cap. Ties on either side are never split. If B covers every protected trace, all new proposals can be accepted. The returned all_allowed flag distinguishes that case from a disabled predictive overlay.

This optimization counts correct new actions. It does not maximize completed mixed traces or deduct additional false actions. Neither a test-panel cut nor labels used only for the ceiling should be routed back into the deployed selector. With interactive tools the outputs can change subsequent inputs. The fixed history proof does not evaluate those effects.

The test exhausts all 1,092 score vectors of lengths one through six over three distinct values at four rates. It also exhausts 729 six-score configurations with three protected maxima and three positive scores at five budgets. The direct comparison tries every possible interval of integer cuts.

~~~sh
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python -B -m unittest test_overlay_cut test_abstention_edit
~~~
