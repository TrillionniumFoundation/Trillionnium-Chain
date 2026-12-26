# One irreversible transfer can protect an old policy

[Scorer](first_transfer.py) · [Sequential checks](test_first_transfer.py) · [Old trace calibration](overlay_cut.md)

The decision before the switch is between two disjoint actions. The incumbent always proposes an old action. A challenger proposes a new one with a scalar score. At the first score strictly above the cut, dispatch the new action and transfer control permanently. Starting at the following step a separate policy may emit either type of action. Its behavior after that transfer cannot depend on the cut itself. All inputs to the accounting code follow the reference past, including the post-transfer state updated from the reference actions. Scores may depend on time and previous choices. This code audits traces. It does not select production actions or issue payment.

## First mistake

Consider any deterministic policy on a logged sequence and a simulation with the same initial state and same per-step external observations. In one run update from past reference actions and in the other from past predictions. For this argument both must apply the same state transitions on matching past actions, including the chosen policy after switching. For randomized policies couple the draws by position. As long as predictions match their targets the histories, states and predictions agree by induction. The first mistake, including the mistaken output, is therefore identical. Either both complete the trace or neither does. This says nothing about position accuracy after the first error. In an interactive system an action can alter the later observations. Such a system needs an environment and its own evaluation.

## Exact cuts

Let f be the first position requiring a new action. To complete the trace, the incumbent must be right strictly before f. The challenger must propose the right action at f. The continuation must be right after f, regardless of the other scores after f. With these three conditions met, the necessary and sufficient condition on the cut is

    maximum score strictly before f <= cut < score at f.

For f at the start the left endpoint is negative infinity. For an old trace the incumbent must be right everywhere and there is only the lower bound, the maximum of all scores. The proof follows from disjointness. An earlier switch makes a mistake at an old target. Any later switch has already missed f. If switching exactly at f, the remaining trajectory is the specified continuation. Ties spanning f may make the interval empty. This differs from checking every new score against the cut, which would reject successful continuations.

Only old traces correct before modification count toward the old loss cap. Count an eligible trace on the half-open interval above, group the signed changes at identical scores, and scan in increasing order. Starting with an all-accept sentinel and stopping at the largest endpoint covers every distinct pair of counts. On each feasible segment take the total and the mixed count separately. These maxima need not be attained together. The representative cut chosen for total breaks ties by mixed count then by the latest left endpoint. None in this scorer represents the all-accept sentinel. None in the predictive calibration routine means disabled. Do not interchange these different representations. Running time is linear in positions plus O(n log n) in traces. These bounds assume constant-time numeric operations.

The tests include all 1,364 strings of lengths one through five over a four-action alphabet. Each receives a seeded history-dependent table with scores in three levels. Four cuts per string and 320 sampled panel and budget combinations are compared against sequential execution. Outcomes do not certify other distributions or the value of a new model.

~~~sh
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python -B -m unittest test_first_transfer test_overlay_cut
~~~
