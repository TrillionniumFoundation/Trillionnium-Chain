# Cohort protection under arbitrary arrival order

[Scope](ROLLOUT_PLAN.md) · [Solver](rollout.mjs) · [Independent check](test_rollout.mjs)

Call `qualify([null, ...rows], nested)` with one vector per nonempty mask in increasing order. Keep each cohort denominator fixed. Counts are nonnegative integers up to one billion. At most 128 columns and four contributors keep sums exact in binary64. Run `node test_rollout.mjs`. The exported audit routine retains every feasible score pair and is intended for small tables.

The solver reports policy count, maximum total over availability sets, minimum worst shortfall and an efficient frontier of [worst shortfall, total]. At equal primary objective prefer the better secondary objective, then keep the first policy in lexicographic order. Shortfall compares against deploying all available contributions at the same mask. It is zero at the full mask.

Every immediate predecessor removes one bit and has smaller index. Each edge is checked at its upper end. Every proper subset pair is joined by such edges, so transitivity yields all pairwise constraints. A choice exceeding the terminal vector in any coordinate cannot pass. All other candidates are tested once per partial assignment. The independent check instead enumerates the Cartesian product and compares every subset pair. Four contributors give 3⁶ × 7⁴ = 1,750,329 assignments before filtering.

Under nesting, each i in S must belong to f(S) since its singleton can only use itself. Availability also requires f(S) to be contained in S. Hence f(S)=S everywhere. Such a policy exists exactly when every raw addition edge is coordinatewise nondecreasing and is then unique. This argument requires all singleton starts and one policy covering all arrival orders.

Free reselection permits suspending a contribution. A cohort may improve even as individual tasks lose. A held table selected after inspection is diagnostic only. The solver makes no claim on consent, identity, cost, future value or payment and does not change any protocol.
