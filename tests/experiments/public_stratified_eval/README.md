# When paired evaluation can skip model calls

On this synthetic population, a precomputed stratum flag can avoid seven of eight paired evaluations **if equality outside the target stratum is guaranteed**. The same shortcut without evidence of equality can promote a zero-gain candidate almost every time. This experiment measures both effects under a common cap on independent units.

Everything is generated from a finite probability table. No trained model, network, remote service or external data is used.

## Reproduce

Run with Python 3.10 or later and the standard library.

```sh
python3 -B demo.py > replay.json
cmp replay.json results.json
python3 -B test_paired_cost.py -v
python3 -B bench.py
```

[paired_cost.py](paired_cost.py) implements the streaming statistic, exact path counting and resource ledger. [results.json](results.json) records decimal displays after rational calculation. A displayed probability of 1 can be rounded. The complementary probability is also included. [test_paired_cost.py](test_paired_cost.py) checks 590,490 complete ternary paths and boundary cases. [bench.py](bench.py) is optional. Its timing varies with the host.

## Estimand and sampling contract

One independent unit is a complete user or world. For a paired draw the reference and trial receive the same unit. Each yields one binary score, with equal serving charges in this example. Multiple correlated traces within that unit do not create additional independent draws. A pre-outcome flag H is available with known population mass \(p=1/8\). Other units form stratum C. Let \(X\) be trial score minus reference score.

| Stratum | Conditional outcomes (reference, trial) | Conditional probabilities |
|---|---|---|
| H | (0,1), (1,0) | \(q,1-q\) |
| C | (0,0), (1,1), (1,0) | \((1-c)/2,(1-c)/2,c\) |

The target is strict positive population gain \(G=p(2q-1)-(1-p)c\). All methods use this same target. The example compares a single candidate with one-sided error budget \(1/40\). Choose one method in advance. Running several and accepting the most favorable result requires a separate multiplicity plan.

- `independent` uses the two marginal score distributions on independent units, two units per comparison. `paired` evaluates both systems on one full-population draw. Each comparison costs two model calls.
- `screen_equal` inspects each flag and evaluates only H. Its null update on C is valid under verified equality. `focus_equal` draws directly from H using a genuine independent conditional sampler. Both require evidence that C contributes zero. Matched outputs on a small validation sample do not establish equality.
- `screen_bound` and `focus_bound` allow \(\mathbb E[X\mid C]\ge-b\), with \(b=1/28\). This bound must be supplied independently. Write \(d=(1-p)b/p\). Positive \(\mathbb E[X\mid H]-d\) suffices for positive G. On H use normalized score \(Y=(X-d)/(1+d)\). On screened C units use zero. The favorable and unfavorable updates on H use \(3/5\) and \(-1\).
- `focus_audit` first checks up to 102 new independent C units and keeps the reference on the first adverse outcome. Otherwise it runs the same adjusted H test on fresh conditional units. The audit units and costs count against the same cap. If \(\mathbb E[X\mid C]<-b\) for a difference in \([-1,1]\), the adverse probability exceeds b. Thus the chance of seeing none is at most \((1-b)^{102}\le1/40\). If the C bound holds and G is nonpositive, the H test controls erroneous acceptance instead. Both gates are required, so one false component is sufficient to bound the error. This proof applies to one fixed joint decision.

The conditional sampler must draw from the specified stratum without selecting on unobserved outcomes. If it is implemented by rejection sampling, count every inspected unit and use the screening calculation. If p is estimated, account for its uncertainty separately. When \(d\ge1\), even a perfect H result cannot prove strict gain with this bound.

## Anytime-valid comparison

With \(Y=X\) for the ordinary methods and the specified normalized score otherwise, each relevant null gives \(\mathbb E[Y_i\mid\text{past}]\le0\) and \(Y_i\ge-1\). Define

\[
 M_n=\tfrac13\sum_{\rho\in\{1/2,1/4,1/8\}}\prod_{i=1}^n(1+\rho Y_i).
\]

Each product is nonnegative and its next conditional mean is at most its current value. The mixture inherits this property and starts at 1. Its expectation at the first crossing of 40 stopped at any finite cap is at most 1. Therefore the chance of crossing under the null is at most \(1/40\). Accept only at a crossing. At the cap keep the reference without claiming equivalence. No additional looks or tuning of the bet grid are needed.

## Exact probabilities and use of resources

All seven comparisons below use \(q=3/4,c=0\), so \(G=1/16\). The cap is 512 independent units. The expected count includes unsuccessful runs up to the cap or an audit failure. The conditional mean counts only successful runs. The last column is the smallest tested cap attaining 80% power, counting both units in an independent comparison and all audit units.

| Method | Power | Mean units | Mean units given pass | Mean model calls | 80% cap |
|---|---:|---:|---:|---:|---:|
| Independent | 12.74% | 481.93 | 276.04 | 481.93 | >512 |
| Paired | 91.46% | 269.69 | 247.06 | 539.39 | 389 |
| Screen with equality | 91.46% | 269.69 | 247.06 | 67.42 | 389 |
| Direct H with equality | >99.99% | 35.10 | 35.10 | 70.20 | 49 |
| Screen with bias bound | 28.28% | 463.54 | 340.63 | 115.89 | >512 |
| Direct H with bias bound | 99.95% | 119.50 | 119.31 | 238.99 | 180 |
| Audit C then direct H | 99.67% | 221.35 | 220.39 | 442.69 | 282 |

When C is exactly unchanged, screened equality has the same pathwise crossing time as full pairing on the same sequence. Every scheduled draw has conditional H probability p, so expected model calls are \(2p\,\mathbb E[T]\). This saves work only if the flag costs less than the skipped calls. In the example the break-even flag cost is \(2(1-p)=1.75\) model calls per screened unit. The independent method spends fewer calls than full pairing under the common unit cap, but its power is much lower. Positive outcome correlation creates the advantage of pairing here. Pairing need not help under other couplings.

### Error control and a failed shortcut

The first two columns are erroneous acceptance probabilities under two different zero-gain populations. The last is power under gain \(1/32\). A dagger marks deliberate misuse of an equality assumption.

| Method | \(q=1/2,c=0\) | \(q=5/8,c=1/28\) | \(q=3/4,c=1/28\) |
|---|---:|---:|---:|
| Independent | 1.205% | 1.205% | 4.223% |
| Paired | 0.859% | 0.969% | 20.170% |
| Screen with equality | 0.859% | 25.994% † | 91.459% † |
| Direct H with equality | 1.868% | 99.805% † | >99.99% † |
| Screen with bias bound | 0.003% | 0.663% | 28.278% |
| Direct H with bias bound | 0.003% | 1.767% | 99.953% |
| Audit C then direct H | 0.003% | 0.041% | 2.441% |

The zero-adverse audit is cheap to interpret but sacrifices power when C sometimes deteriorates. A valid external bound can change that tradeoff. A bias allowance chosen after observing the trial does not qualify.

### Counting argument

Let the probabilities of positive, negative and zero updates be \(u/D,v/D,z/D\) with \(u+v+z=D\). Set \(e=u+v\). A zero update leaves the mixture unchanged. Among m nonzero signs, the terminal mixture is monotone in the number of positives. A rolling integer array propagates only paths still below the boundary, multiplying mass by u or v for the new sign. Write \(A_m\) for its total surviving mass. It excludes paths that crossed earlier and later fell below the boundary. At an ordinary horizon n the survival probability is

\[
 D^{-n}\sum_{m=0}^n {n\choose m}z^{n-m} A_m .
\]

For \(K_n\sim\operatorname{Binomial}(n,e/D)\), the expected number of observed comparison steps up to crossing or cap is

\[
 \mathbb E[T\wedge n]=\frac{D}{e}
 \sum_{m=0}^{n-1}\frac{A_m}{e^m}\Pr(K_n>m).
\]

Each path exceeding m informative draws makes exactly one transition from count m to \(m+1\). Each visit at m has transition probability \(e/D\), giving the tail factor. The implementation evaluates this sum backwards with integer numerators. Given a pass, the conditional mean is obtained by removing capped paths. The audit stage is accounted for separately using its truncated geometric law.

### Computation and storage

The online kernel updates three integer products and their common denominator on each nonzero sign. It can discard score histories after each update if a separate audit record is maintained. Four integer magnitudes require at most 839 bytes for 512 ordinary comparisons or 1,408 bytes for the adjusted comparison, excluding language overhead and fixed metadata. This is constant in count of integers and linear in bits with the cap. The example ledger charges a 12-byte synthetic record per unit, including screens. At the common cap this is at most 6,144 bytes. A real identity, provenance and cost ledger may be much larger.

The offline enumerator uses \(O(n^2)\) sign transitions and \(O(n)\) integer entries beyond the threshold search, with growing integer precision. It is separate from live monitoring. In [sample_profile.json](sample_profile.json), a CPython 3.12.16 run with 512 paired observations and 64 nonzero signs used about 205 microseconds of CPU and 1,400 traced peak bytes in the streaming kernel. The offline count for this method used about 117 milliseconds and 211,572 traced peak bytes. These host-dependent measurements exclude model execution, sampling, I/O and data retention.

## Conditional reduction in a worst-case planning bound

For comparison, preplan a single bet \(\rho=h/4\) on a score in \([-1,1]\) with conditional mean at least \(h>0\). Since \(\log(1+\rho Y)\ge\rho Y-\rho^2\), the wealth exceeds 40 once \(nh^2/16\ge\log40\) and the observed average is at least \(h/2\). The chance the latter fails is at most \(\exp(-nh^2/8)\). To see this, the centered log moment generating function has second derivative equal to a tilted variance at most 1, giving an upper bound \(t^2/2\). Apply the resulting conditional exponential bound at \(t=h/2\). Thus \(\lceil64/h^2\rceil\) independent draws suffice for 80% power.

At the same illustrative gain \(1/16\), this sufficient count falls from 16,384 population draws to 256 direct H draws if exact equality on C is known. This is a different, conservative single-bet design. The finite-law table above uses the three-bet mixture and exact distributions. Neither calculation implies a universal sample requirement.

For a pooled nonlinear tail metric, a stratum share cannot simply multiply a conditional tail difference. A possible reduction uses a **fixed** common threshold a with additive support score \(V(a)=R-C-(\beta/\tau)(-R-a)_+-\beta a\). If the objective is \(\sup_t\mathbb E V(t)\) and the reference threshold gap is independently bounded by \(\epsilon\), the true gain is at least \(\mathbb E[V_{\rm trial}(a)-V_{\rm reference}(a)]-\epsilon\). Apply stratification only to that bounded paired difference, include the gap and all differential resource fees, and rederive the scale. No nonlinear population claim follows from this binary experiment alone.
