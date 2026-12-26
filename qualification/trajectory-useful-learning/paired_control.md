# A synchronized control for persistent bias

One shared source cannot support the [unpaired guarantee](persistent_sources.md). An extra observation with a calibrated response to the *same* shift changes identifiability. For a reference success probability of 0.99 and differential bias at most 0.0005, the [integer gate](paired_control.py) uses at most **229,035 pairs**. It controls both directions and every possible single removal at every registered checkpoint. There are two outcomes per pair. Counting reference outcomes doubles the observation count.

## Information that must be supplied

At step t, condition on the full past and the nuisance state just before the pair. Observe two bits X and Y together. Their conditional means are $p+z_t$ and $c+z_t+e_t$, with $|z_t|\le d=0.004$ and $|e_t|\le b$. These means must be legal probabilities. The common shift may persist or change adaptively. It need not be centered. Dependence within the pair is unrestricted. Commit to the pair before seeing either bit. The conditional requirement applies at each step, including between different reporters. Repeating an already known outcome or choosing which pairs to keep after observing the first outcome can violate it.

The reference c and tolerance b are assumptions requiring external calibration. For example, a random independent coin with known rate c would usually fail to track the shared shift. An unrelated teacher, self-grade or counterfactual label does not automatically qualify. No real source has been certified by this study.

For the direct orientation write $Z=c+X-Y$. For the reverse use $1-c,1-X,1-Y$ throughout, so the corrected score becomes $1-Z$. In either orientation the target mean and conditional mean of the score differ by at most b. Each member reports counts in the three cells $X-Y=-1,0,1$.

## Decisions that remain valid at intervening checks

Let $q=243934234/277063967$, $a=293/330$. Consider one orientation and one of 16 versions, either all 15 members or any fixed 14. Keep two products initialized at one, using the respective factors

$$
f=1+\lambda(Z-q-b),\qquad g=1+(a-b-Z)/2.
$$

Factors are strictly positive on all three outcomes for each published design. At a true rate at most q the conditional expectation of f is at most one. At a true rate at least a the same holds for g. Skipping the excluded reporter at fixed positions preserves both properties. Stopping a nonnegative supermartingale at its first crossing of 32,000 and bounding its expectation gives crossing probability at most 1/32,000. This holds for arbitrary intermediate checks. For each version and orientation, freeze the first observed crossing, with f taking priority at a tie. A g crossing closes that orientation. No crossing by the cap also closes it. Opposing enables cancel.

A union bound charges 32/32,000 for enabling an invalid direction, and 16/32,000 for premature closure of a true strong direction. No independence is claimed across versions. A party may pick the removal after seeing all results. The cap is sized for a potential stream even if the run finishes early. All versions that still have an unresolved orientation must continue together. Dropping a reporter before the necessary observations exist is outside this calculation.

## A finite cap with outward rounding

Use $\rho=3/4$. At a strong direction maximize $E f^{-\rho}$ conditionally. Moving X down or Y up by a coupling can only increase it. Thus take $u=a+z$, $v=c+z+b$. Given these marginals, the smallest possible probability of two successes is $h=\max(0,u+v-1)$. This maximizes the convex expectation, since lowering h moves equal mass from zero difference to each extreme. The masses are $(v-h,1-u-v+2h,u-h)$. As z varies, their mean difference stays fixed. The most dispersed case is attained by clipping $(1-a-c-b)/2$ to the allowed shift interval. The code computes an upper bound M on this moment by integer fourth roots. It selects a rational bet from 600 candidates solely from the assumed rates.

Each factor contributes a signed integer w obeying $\log f-2/S\le w/S\le\log f$ at $S=10^9$. Range reduction and the odd series for twice the inverse hyperbolic tangent give both endpoints, including the geometric remainder. The cut L rounds $S\log(32000)$ up. The same rounding applies to g. A crossing of the integer score therefore implies a true product crossing. Conditional iteration and Markov's inequality at n retained observations bound a missed f crossing by

$$
\exp\{\rho L/S-n(1-M-2\rho/S)\}.
$$

The solver checks this is at most $(0.05-0.001-0.0005)/16$. Reaching the full cap gives at least n observations in every version. Subtracting all three charges guarantees 95% simultaneous correct selection for either strong orientation. Cumulative reporter counts at each checkpoint permit recomputation from retained members only. A frozen decision depends on its checkpoint history.

For a fair direction use g instead, $u=1/2+z$, $v=c+z-b$. The same extremal coupling applies. Choose the first checkpoint so the union bound for any of 32 g scores still short is at most $10^{-6}$. If all these latent scores have crossed by then, every orientation is already frozen or can be closed. For the reference design check after 20 pairs per member. Counting the whole remaining cap on the exceptional event gives **at most 301 expected pairs** at p=1/2.

| c | b | Maximum pairs | First check per member |
|---:|---:|---:|---:|
| 0.50 | 0.0005 | 768,180 | 341 |
| 0.90 | 0.0005 | 622,350 | 32 |
| 0.99 | 0 | 170,700 | 20 |
| 0.99 | 0.0005 | 229,035 | 20 |
| 0.99 | 0.001 | 322,575 | 20 |
| 0.99 | 0.002 | 813,420 | 21 |
| 0.99 | 0.003 | 4,644,690 | 21 |

## An obstruction at larger differential bias

At $b\ge(a-q)/2$, a null with persistent $z=(a-q)/2$ and an alternative with $z=-(a-q)/2$ can each take $e=-z$. Both produce X of mean $(a+q)/2$ and Y of mean c. Pick independent draws with these identical probabilities. No algorithm on those observations can separate the two distributions. This is why merely adding more controls without checking their response cannot close the evidence gap.

The [certificate](paired_control.json) has no settlement or deployment authority. After repository preflight run in this directory.

~~~sh
python -B paired_control.py | cmp - paired_control.json
python -B -m unittest test_persistent_sources test_paired_control
~~~
