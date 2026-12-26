# Why free proxies cannot remove the paid terminal observations

This is a necessary cost for the [random audit problem](randomized_audit.md). We require false enable at most 0.001 under p=q and correct enable at least 0.95 under p=a. Just the full view of one direction is enough to get a lower bound. No additional factor for withdrawal is claimed. Public conclusions refer to synthetic outcomes, with no payment authority.

## Indistinguishable unlabelled trials

Put r=(a+q)/2, g=(a−q)/2. Under both worlds W is Bernoulli(r). When no proxy accuracy guarantee is made, take X independent of W with the specified marginal. Otherwise fix g<η<1−r, and write u=(η+g)/2, v=(η−g)/2. For the null set

$$P(X=1|W=0)=v/(1-r),\qquad P(X=1|W=1)=1-u/r.$$

Interchange u and v for the alternative. The X marginal changes from q to a. The total error is η in either world. Sample fresh independent pairs. Their proxy-only streams have exactly the same law. If 2η<a−q, the corresponding proxy mean intervals are disjoint, and this construction does not apply.

## Information in a transcript

Let d(x,y) be Bernoulli relative entropy with natural logarithms and I₀,I₁ the conditional dissimilarities d(alternative,null) for X at each W. Whatever computation and coins are used, an audit policy sees no information from a new unlabelled proxy or a deterministic function of the transcript. In a bounded experiment the chain rule therefore bounds the expected log likelihood ratio by the expected number of new audited labels times max(I₀,I₁), even if the policy selects which W to pay for. A directly observed X costs a label as well, with d(a,q) at most (1−r)I₀+rI₁ by marginalization.

For blind sampling, whether to buy a label is independent of that pair given the past. In this case the tighter coefficient (1−r)I₀+rI₁ applies. This includes sampling by a fresh independent coin at a predictable rate. Choosing a label later based on information about its W would invalidate the tighter step. Replaying a known label gives no new divergence. The stopping transcript includes the stopping rule, which sees only these data. No informative extra side channels or externally supplied model of the hidden world are allowed.

Mapping the complete transcript to its enable bit can only reduce relative entropy. Monotonicity in the two probabilities gives a required divergence at least d(0.95,0.001)>6.3639. Dividing by the corresponding coefficient bounds expected label count under the strong alternative. The code uses the earlier outward log intervals and rounds the quotient down. Reported figures are expectations, so rounding them up would be incorrect.

|Disagreement model|Blind lower bound|Adaptive lower bound|
|---|---:|---:|
|No bound|23,682.55|23,682.55|
|0.004|508.29|79.76|
|0.010|2,129.74|431.20|
|0.050|9,935.43|2,041.65|

These are separate hard instances, with entries rounded down. They do not prove that selective sampling attains the adaptive bound. At 0.004 the existing blind certificate guarantees at most 15,634 expected audits, leaving a substantial gap. A single realized sample count is not a statistical certificate. Nothing in this argument makes a particular source independent or an unobserved user outcome verifiable.

[Exact input ratios and rounded bounds](audit_floor.json) · [calculator](audit_floor.py). After preflight in this directory run

~~~sh
python3 -B audit_floor.py | cmp - audit_floor.json
python3 -B -m unittest test_audit_floor test_randomized_audit
~~~
