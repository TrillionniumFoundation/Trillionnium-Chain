# How many independent sources are indispensable?

For the [bounded latent shifts](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/afb1a9107b10e0c4b83dacb06eda564b4482ebee/qualification/trajectory-useful-learning/circuit_transfer/WINDOW_BOUND.md), even infinitely many observations from four independent sources can guarantee at most **91.837%** detection at size 0.001. Five sources suffice in principle. The [finite construction](persistent_sources.json) is expensive. This is a limit on sources of independent variation. It gives no reason to expect that five distinct devices are independent.

For one direction let $q=243934234/277063967$, $a=293/330$, $d=1/250$. Source i has a latent success rate $X_i$ with mean p and support in $[p-d,p+d]$ intersected with the unit interval. The sources are independent, with possibly different distributions. Each rate persists across all devices and times in that source. Conditional observations are independent Bernoulli draws. Assignment, count and source identity do not carry extra information about p. The rejection target is $p\le q$, the power target is $p\ge a$. There is no adaptive sampling of fresh sources here.

## Exact minimax power when rates are revealed

Suppose all m latent rates can be read exactly. This oracle can also simulate any observation-only learner with those sources, even if it chooses where to sample next. For a randomized positive decision of size $\alpha$, consider an ambiguous vector with every $x_i\in[a-d,q+d]$. Set $u_i=1+(x_i-q)/d$ and $v_i=1+(a-x_i)/d$. The following two distributions can produce exactly that same vector.

* At q choose $x_i$ with probability $1/u_i$, otherwise $q-d$.
* At a choose $x_i$ with probability $1/v_i$, otherwise $a+d$.

The probability of a positive decision at x can therefore be no more than $\min(1,\alpha\prod u_i)$. This implies a worst-case miss probability of at least

$$
C=\max_x \frac{(1-\alpha\prod u_i)_+}{\prod v_i}.
$$

The bound is tight. Accept for any coordinate above $q+d$. Otherwise accept with probability $\min(1,\alpha\prod (u_i)_+)$. Under the null each positive part has expectation at most one by translating its centered variable to q. Independence gives size at most $\alpha$. At a, pointwise miss is at most $C\prod v_i$ throughout the support, also where a coordinate is above the ambiguous interval. Its expectation is at most C. For larger p translate the centered variables down to a and use monotonicity.

For each coordinate separately the unclipped ratio is fractional linear with a positive denominator, so the maximum occurs at an endpoint. By symmetry only m+1 values remain. With $g=(a-q)/d$ and j upper endpoints they are $(1-\alpha 2^j g^{m-j})_+/(g^j 2^{m-j})$. The [verifier](persistent_sources.py) uses rational arithmetic. At one, four, five and twelve sources the optimal powers are approximately 0.46438, 0.91836, 0.95690 and 1. The oracle is only a benchmark. It never estimates an unknown latent rate from one observation.

## A finite gate with the same minimum source count

Fix 15 participants and b observations per participant per source. In each retained version of 14 participants a direction triggers when any source reaches $\lceil n(q+d+z)\rceil$, $n=14b$. For the full version scale this integer by 15/14 and round up. If all retained versions trigger on a common source, the full version also triggers. A full trigger implies some retained trigger by averaging. Opposite triggers cancel. This version uses no pilot.

Let $V=(q+d)(1-q-d)$ and $E(t)=(1/2.718)^t$. Bernstein's bounded-sum inequality gives a single upper tail at most E(t) when $n\ge2t(V+z/3)/z^2$. We dominate the null by the binomial at $q+d$. The finite series through degree six shows $e>2.718$. Over both directions, all retained versions and m sources charge $F=30m E(t)$. This controls any invalid direction including a withdrawal chosen after the outcomes.

Under the alternative the chance no rate reaches $q+d+z+y$ is at most $[d/(a-q-z-y)]^m$, by applying Markov to $p+d-X_i$ independently. Given the rates, use only the first qualifying source for the success proof. Its variance is at most V. The probability any retained version falls short there is at most $15E(u)$ when $n\ge2u(V+y/3)/y^2$. Subtract both terms and F from one to include conflicts. No independence of overlapping withdrawals is used.

| Independent sources | Observations per participant per source | Total observations |
|---:|---:|---:|
| 5 | 35,313,734 | 2,648,530,050 |
| 6 | 1,007,320 | 90,658,800 |
| 8 | 276,490 | 33,178,800 |
| 12 | 137,193 | 24,694,740 |
| 16 | 110,710 | 26,570,400 |

These are sufficient budgets calculated by inequalities. No such observation volume was executed. This gate is conservative, particularly at five sources. Nothing here certifies the source partition, authorizes an update or prices a reward.

After repository preflight, run from this directory.

~~~sh
python -B persistent_sources.py | cmp - persistent_sources.json
python -B -m unittest test_persistent_sources
~~~
