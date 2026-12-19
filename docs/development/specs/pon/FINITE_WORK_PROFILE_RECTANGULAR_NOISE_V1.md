# Exact rectangular product noise and the sharp support criterion

This mathematical review is subordinate to the
[sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It refines the whole-matrix support observation in the
[December 17 system review](ADVERSARIAL_SYSTEM_REVIEW_20261217.md), while preserving
the distinct [square-tile theorem](FINITE_WORK_PROFILE_EXACT_NOISE_V1.md).
Those two reviewed predecessors state, respectively, a conservative whole-matrix
lower bound and an exact square marginal; neither states the theorem below.
No historical statement or evidence is overwritten.

The proof concerns an abstract finite probability law. This increment preserves
the production generator, work relation, protocol inputs, verifier, admission
rules, resource assumptions, CI hooks and qualification flags. The new research
artifacts are explicitly bound by the current corpus; no historical source map
or qualification is relabelled.

## Domain and notation

Let `q >= 2` be a prime power, `m,n >= 1` be integers, and
`0 <= r <= min(m,n)`. Let

\[
L\in\mathbb F_q^{m\times r},\qquad
R\in\mathbb F_q^{r\times n}
\]

be independent and uniform over their respective complete matrix spaces. Write
`P` for the law of `X=LR` and `U` for the uniform law on all `m x n` matrices.
Define

\[
\mathcal S_r=\{M:\operatorname{rank}M\le r\},\qquad
\phi_r(q)=\prod_{j=1}^r(1-q^{-j}),\qquad
D=(m-r)(n-r),
\]

with empty products equal to one. In particular, `r=0` gives a single zero
product and `phi_0=1`; it is included. Zero outer dimensions and non-field
cardinalities are outside this statement.

For `0 <= k <= min(m,n)`, let

\[
N_{m,n}(k)=
\prod_{i=0}^{k-1}
\frac{(q^m-q^i)(q^n-q^i)}{q^k-q^i}.
\tag{1}
\]

Then `N_(m,n)(k)` is the number of rank-`k` matrices and `N_(m,n)(0)=1`.

## Main theorem

The product distribution has support exactly `S_r`. Its minimum point
probability on that support is

\[
\min_{M\in\mathcal S_r}P(M)
=\frac{|\operatorname{GL}_r(\mathbb F_q)|}{q^{r(m+n)}}
=q^{r^2-r(m+n)}\phi_r(q),
\tag{2}
\]

and every rank-`r` matrix attains this minimum. Consequently the following
condition is necessary and sufficient for the exact support-complement formula:

\[
\boxed{\quad
d_{\mathrm{TV}}(P,U)
=1-q^{-mn}\sum_{k=0}^{r}N_{m,n}(k)
\quad\Longleftrightarrow\quad
q^D\phi_r(q)\ge1.
\quad}
\tag{3}
\]

When the condition fails, the rank-`r` points have an additional deficit inside
the support. Total variation is then **strictly larger** than the uniform mass
outside the support. Merely knowing the support does not generally determine
total variation; equation (2) supplies the needed pointwise information.

## Proof

### 1. Support and the exact minimum number of factorizations

Every product has rank at most `r`. Conversely, for a matrix `M` of rank at most
`r`, choose an `r`-dimensional subspace `W` of `F_q^m` containing `im(M)`.
Such a subspace exists because `r <= m`. Choose an ordered basis of `W` as the
columns of `L`. Since `L` is injective with image `W`, each column of `M` has a
unique coordinate vector in that basis. Those vectors form a unique `R` with
`LR=M`. This proves full support on `S_r`, including the zero-dimensional case.

For one fixed `W`, its ordered bases number

\[
|\operatorname{GL}_r(\mathbb F_q)|
=\prod_{i=0}^{r-1}(q^r-q^i)=q^{r^2}\phi_r(q).
\]

Each basis yields a distinct factor pair, so every support point has at least
this many factorizations. If `rank(M)=r`, any factorization must have
`rank(L)=r` and `im(L)=im(M)`; thus this is the only possible `W`, and `R` is
uniquely determined once its ordered basis is selected. The number of
factorizations is therefore exactly `|GL_r|` at rank `r`.

There are `q^(r(m+n))` equally likely ordered factor pairs. Dividing their
counts proves equation (2). No independence among the entries of `LR` is used
or asserted.

### 2. Rank-stratum cardinality

A full-column-rank `m x k` matrix has `product(i=0..k-1)(q^m-q^i)` possible
ordered columns. A full-row-rank `k x n` matrix has the corresponding count
with `n` in place of `m`. Their product has rank `k`.

For a fixed rank-`k` matrix, every such factorization chooses an ordered basis
of its image, and the other factor is then uniquely determined. There are
exactly `|GL_k|` choices. Counting these pairs in the two ways gives equation
(1). This argument also proves that the displayed rational product is an
integer. At `k=0`, both factors and the zero product are unique.

An alternative count chooses the `k`-dimensional image first and then a
surjection from `F_q^n` onto that image:

\[
N_{m,n}(k)={m\brack k}_q\prod_{i=0}^{k-1}(q^n-q^i).
\tag{4}
\]

The Gaussian coefficients in the reference are obtained independently by the
integer recurrence
`G(a,b)=G(a-1,b)+q^(a-b)G(a-1,b-1)` with the usual zero/endpoint conditions.

### 3. Total variation and sharpness

For finite distributions, total variation is the sum of probability deficits
relative to `U`. Since `P` vanishes outside `S_r`,

\[
d_{\mathrm{TV}}(P,U)
=U(\mathcal S_r^c)
+\sum_{M\in\mathcal S_r}\max\{0,U(M)-P(M)\}.
\tag{5}
\]

Thus it equals the support-complement mass exactly when every support point
has probability at least `q^(-mn)`. By equation (2), the minimum relative
density is

\[
\min_{M\in\mathcal S_r}\frac{P(M)}{U(M)}
=q^{mn-r(m+n)+r^2}\phi_r(q)=q^D\phi_r(q).
\]

This proves both directions of equation (3). If the quantity is less than one,
rank-`r` matrices exist and have a strict deficit; their positive contribution
in equation (5) proves the strict inequality claimed above.

## Complete elementary classification of the criterion

The following covers every parameter in the stated domain.

| Case | Does equation (3)'s equality hold? | Reason |
| --- | --- | --- |
| `r=0` | Yes | The single supported point has probability one |
| `r>=1`, `D=0` | No | `phi_r<1`; at least one outer dimension equals `r` |
| `q>=3`, `D>=1` | Yes, with strict pointwise surplus | `q^D phi_r > 1` |
| `q=2`, `D>=2` | Yes, with strict pointwise surplus | `phi_r>1/4` |
| `q=2`, `D=1`, `r=1` | Yes, at the minimum-density equality boundary | Necessarily `m=n=2`; `2 phi_1=1` |
| `q=2`, `D=1`, `r>=2` | No | Necessarily `m=n=r+1`; `2 phi_r<=3/4<1` |

For the third row, the finite product inequality gives

\[
\phi_r\ge1-\sum_{j=1}^r q^{-j}
>\frac{q-2}{q-1}.
\]

Multiplying by `q^D >= q`, and using `q(q-2)/(q-1)>1` for `q>=3`, suffices.
For the fourth row, `phi_1=1/2`; for `r>=2`, the same finite product inequality
applied after its first factor gives

\[
\phi_r\ge\frac12\left(1-\sum_{j=2}^r2^{-j}\right)
=\frac14+2^{-r-1}>\frac14.
\]

For the last row, `phi_r<=phi_2=3/8`. These arguments do not use an asymptotic
approximation, and retain the binary equality case instead of silently
discarding it.

## The simpler square sufficient condition

Set `m=n=N`. If `2Nr <= N^2`, each supported point has at least one factor
pair and hence

\[
P(M)\ge q^{-2Nr}\ge q^{-N^2}=U(M).
\]

Equations (1) and (5) alone therefore yield

\[
d_{\mathrm{TV}}(LR,U_{N\times N})
=1-q^{-N^2}\sum_{k=0}^{r}
\prod_{i=0}^{k-1}\frac{(q^N-q^i)^2}{q^k-q^i}.
\tag{6}
\]

This short proof is valid, including `r=0` and `2Nr=N^2`. The stronger theorem
shows that its condition is sufficient but far from necessary. For example,
over any field of order at least three, every strict inner dimension
`r<min(m,n)` meets the sharp criterion, even when `r(m+n)>mn`.

## Exact rank-stratified arithmetic independent of the support proof

For a fixed rank-`k` target matrix, an alternative count classifies the left
factor by its rank `s`. Choose its image containing the target's image, choose
a surjection onto that image, and then lift all `n` target columns. The number
of complete factorizations of each rank-`k` target is

\[
t_k=\sum_{s=k}^{r}
{m-k\brack s-k}_q
\left(\prod_{i=0}^{s-1}(q^r-q^i)\right)
q^{n(r-s)}.
\tag{7}
\]

Each column has `q^(r-s)` preimages, explaining the final factor. This supplies
the full point-probability law, `P(M)=t_k/q^(r(m+n))`, and the exact general
distance even when equation (3)'s equality fails:

\[
d_{\mathrm{TV}}(P,U)
=1-\frac{\sum_{k=0}^rN_{m,n}(k)}{q^{mn}}
+\sum_{k=0}^rN_{m,n}(k)
\max\left\{0,q^{-mn}-\frac{t_k}{q^{r(m+n)}}\right\}.
\tag{8}
\]

The reference checks normalization
`sum_(k=0)^r N_(m,n)(k) t_k = q^(r(m+n))`, both transposed forms of the counts,
the exact minimum `t_r=|GL_r|`, rank-density monotonicity, and the sharp
criterion against equation (8). This is a combinatorial probability check;
it is not independent execution of a protocol.

| `q,m,n,r` | Support points | Uniform mass outside support | Additional internal deficit | Exact TV |
| --- | ---: | ---: | ---: | ---: |
| `2,2,2,1` | 10 | `3/8` | `0` | `3/8` |
| `3,2,2,1` | 33 | `16/27` | `0` | `16/27` |
| `2,3,3,2` | 344 | `21/64` | `147/1024` | `483/1024` |
| `2,4,4,3` | 45,376 | `315/1024` | `51975/262144` | `132615/262144` |
| `2,1,1,1` | 2 | `0` | `1/4` | `1/4` |

The scalar last row has full support but nonzero distance. It directly
illustrates why an unqualified support-only equality would be false.

## The N64/R8 abstract full-matrix law

At `N=64`, `r=8`, `q=4294967291`, the sharp criterion is satisfied. Equation
(6) is the exact distance for the specified independent uniform factor law.
The earlier `1-q^-3072` lower bound remains true, but is not exact.

Writing `epsilon=1-d_TV`, the exact support fraction is

\[
\epsilon=q^{-4096}\sum_{k=0}^{8}N_{64,64}(k).
\]

The rank-eight stratum has dimension `8(128-8)=960`, so its ambient codimension
is `4096-960=3136`. More explicitly,

\[
\epsilon=
\sum_{k=0}^{8}
q^{-(64-k)^2}
\frac{\prod_{j=64-k+1}^{64}(1-q^{-j})^2}{\phi_k(q)}.
\tag{9}
\]

For fixed dimensions and `q` tending to infinity, this is asymptotic to
`q^-3136`; the next rank stratum's exponent is 3249, a difference of 113.
This is a statement about a finite distribution's support mass, not security
bits, attack cost or a claimed protocol reduction error.

The executed exact-rational reference, followed by 90-digit Decimal rendering,
gives

\[
\epsilon\approx
1.0911305455896113827757116837478579756570617171164
\times10^{-30209},
\]

and

\[
q^{3136}\epsilon\approx
1.0000000002328306440333403898820217280674347083968.
\]

These are approximations of the exact rational in the retained output. The
reference stores exact large numerators and denominators in hexadecimal and
does not round `d_TV` to one and then subtract, which would erase the small
complement.

## Actual mathematical checks and evidence

The standalone `rectangular_noise_rank_reference.py` uses only the Python
standard library and imports no repository/runtime module. It executed once
over the fixed 2,680-case grid: field orders
`2,3,4,5,7,8,9,11,16,4294967291`, both outer dimensions `1..8`, and every
`r=0..min(m,n)`. All exact arithmetic checks passed:

- 2,034 cases satisfy the exact support-complement equality.
- 646 cases have a strict additional internal deficit.
- Exactly one grid case has minimum relative density equal to one:
  `q=2,m=n=2,r=1`.
- The additional N64/R8 case has an exact normalized product law over its
  support. Its 65 ambient rank strata were not separately normalized in this
  run; that omission does not affect the support/rank-zero-through-eight
  normalization actually checked.
- Four invalid mathematical domains are rejected: non-prime-power order six,
  zero outer dimension, negative inner dimension and an excessive inner
  dimension. No direct matrix pairs are enumerated by this reference; an
  separate explicit finite-field method is recorded below.

The observed execution returned zero in 1.368234388 seconds, with the reference
source unchanged. This runtime is a local arithmetic observation, not a
throughput threshold. Artifact identities are:

| Artifact | SHA-256 |
| --- | --- |
| Reference source | `cabb1ceb11bc61857d0733e2f1c2836a8a1859ce41376cdb93a22da45f732994` |
| Exact result JSON | `a8ebe2287520071d9c03261ef791b93d45a80d6a5acbf69c5e92857bc6ce9808` |

The reference is retained at
[`scripts/pon_rectangular_noise_rank_reference_v1.py`](../../../../scripts/pon_rectangular_noise_rank_reference_v1.py)
with exactly the executed source bytes. The [evidence directory](../../../../evidence/rectangular-noise-20261218/README.md)
retains the complete result, receipt, different direct-enumeration method and
independent readback. With distinct fresh paths outside frozen evidence,
reproduction uses:

```sh
python3 -I -B scripts/pon_rectangular_noise_rank_reference_v1.py \
  --output /tmp/rectangular-rank-new-result.json \
  --receipt /tmp/rectangular-rank-new-receipt.json
```

Outputs are create-only. All 2,680 exact case objects and the large-parameter
case are retained; the summary does not replace them. This standalone research
reference is not inserted into a production verifier or promoted to CI/security
qualification.

The second method explicitly multiplied all **619,265 factor pairs** in 13
small-prime-field cases, counted output matrices, used Gaussian elimination to
assign ranks, and computed TV from absolute histogram deviations. It completed
in 23.395050262 seconds. All 13 retained cases exactly match the rank-stratified
method in support counts, per-rank fiber counts, minimum density and TV,
including strict internal-deficit cases. The distinct distribution construction
is an algorithmic cross-check; its shared closed-form assertions do not make all
mathematical assumptions or execution operators independent.

A separate reviewer checked the proof, original artifact hashes and the retained
results in **175 readback checks**, without rerunning either experiment. The
review also confirmed primality of `4294967291` by checking every integer divisor
from 2 through 65,535. The reviewed draft, its original manifest and review record
remain byte-for-byte evidence; this publication adds locations and observed
cross-check results without changing equations (1)--(9). This is an ordinary
proof/source review, not a machine-checked proof or an independent protocol run.

## Scope for the work profile

Applying this law to a generator requires the full factors to be independent
and uniform in a stated model. Ideal fresh domain-separated random-oracle
outputs and successful canonical rejection sampling may justify that premise
only with their own explicit argument. Challenge, tile and observation
selection must remain fixed independently of the factor outcomes. A selected
winning nonce, adaptive conditioning, shared queries or additional revealed
transcript require separate analysis.

The theorem makes no information-theoretic uniformity claim about a fixed
deterministic SHA expansion of a finite seed. It compares the complete matrix
law with a uniform ambient matrix; it does not establish the joint law of all
public protocol observations. Large distance from ambient uniform noise does
not refute a hardness assumption formulated directly for correlated low-rank
factors. No forgery, exploit, profitable shortcut, work-cost lower bound, quantum
security level, model-quality improvement or whole-chain safety qualification
is established or attempted by this mathematical refinement.
