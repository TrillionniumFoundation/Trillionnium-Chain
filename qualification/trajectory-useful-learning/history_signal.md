# How much is a signal about the evaluation history worth?

A service chooses a policy before a whole batch, under uncertainty about whether
the entire batch uses the demonstrated history or the policy's own history.
Both regimes are counterfactual evaluations of the same benchmark. The regime
is fixed before randomization and the binary signal has a stipulated accuracy
in each regime. This models a choice under uncertainty about evaluation.
If the service knows it will run on its own history, it should use that column
directly. No signal or history detector has been demonstrated here.

The [public input](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b3c33ce2c953b6933046e75b3916f6a1d391c388/qualification/cell-routing-20261226/method_value.json)
has 19 policies including abstention. Charge one each for a false call, miss
and failed dialogue. Charge w for a wrong target. Subtract the least total loss
in each column. For both prices the [program](history_signal.py) checks that
every policy is weakly dominated by either A = bp/bp with regret (0,b) or
B = bp/softmax with regret (a,0). This dominance applies at either signal outcome.

| w | a | b | Best fixed worst regret | Best random worst expected regret | Uniform fee limit at 90% | Optimum with fee 80 |
|---|---:|---:|---:|---:|---:|---:|
|1|205|151|151|30955/356|6191/89|30955/356|
|2|352|360|352|15840/89|12672/89|51040/441|

Fees are in the same units as a whole 4,201-dialogue loss. At fee 80 the first
case ignores the signal. The second buys it with probability 440/441 and otherwise
chooses B. Randomization controls the larger conditional expectation. It does
not bound realized regret in any one draw.

## Tight bound

Let q and r be lower bounds on the probability of a correct signal in the two
regimes, with q+r ≥ 1. Let c and d be nonnegative fees payable only when buying,
possibly different by regime. A decision can ignore the offer, or buy before it
sees the signal. Charge separately for neither subsequent observation nor a
second decision, because neither is allowed in this game.

Without buying, mix A with probability a/(a+b) and B otherwise. This equalizes
the two regrets at R = ab/(a+b). Conversely, with prior mass p = b/(a+b) on
demonstrated history every fixed action costs at least R in expectation.
Buying and following the signal adds point C = (a(1−q)+c, b(1−r)+d), worst at
the two lower accuracies. It strictly improves the minimax value exactly when

**bc + ad < ab(q+r−1).**

Indeed, C lies below the A to B segment exactly then. Mix C with whichever
endpoint balances its larger coordinate. The diagonal crossing is strictly
below R, including the case where C is already balanced. Conversely if the
inequality fails, the preceding prior still certifies R. At the two lower
accuracies a reversed rule costs at least R under that prior, since its weighted
error is R(q+r). A bought constant rule also costs at least R.

For the exact optimum the program intersects each segment of A, B, C with the
diagonal and compares all vertices. These exhaust minima of the maximum of two
coordinates on their convex hull. To certify the lower bound, take a maximizing
prior among the intersections of the three affine expected-cost lines and the
ends of the prior interval. At this prior and the lower accuracies the verifier
checks **all 380** pure rules, including 19×19 choices after buying. Equality of
the two bounds excludes any benefit from other randomized maps. The selected
upper rule never reverses the signal, so better accuracies cannot hurt it.

[Exact results](history_signal.json) include asymmetric examples. All inference
is conditional on the two fixed aggregates. It does not estimate quality on
mixed turns within a dialogue, online adaptation, new samples, fees in currency
or task credit. No production policy is changed.

~~~sh
bash scripts/project-preflight.sh
out=$(mktemp)
git show b3c33ce2c953b6933046e75b3916f6a1d391c388:qualification/cell-routing-20261226/method_value.json >"$out"
cd qualification/trajectory-useful-learning
python -B history_signal.py "$out" | cmp - history_signal.json
python -B -m unittest test_history_signal
~~~
