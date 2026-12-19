# Exact finite product-noise marginal

This specification is subordinate to the [sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
and extends the [finite cost and noise review](FINITE_WORK_PROFILE_COST_AND_NOISE_V1.md).
It proves a precise statement about one probability law. It changes no production
noise generator, work codec, task selection, mining rule or activation flag.

## Domain and result

Let `L,R` be independent uniform `r x r` matrices over a finite field of order
`q`, where `q` is a prime power and `r >= 1`. Let `X=LR` and let `U` be uniform
over the same full matrix space. Define

\[
\phi_r(q)=\prod_{j=1}^{r}(1-q^{-j}).
\]

For every `q >= 3`, the exact total variation distance is

\[
d_{\rm TV}(X,U)=\phi_r(q)(1-\phi_r(q)).
\]

For `q=2`, the exact formula, including the exceptional deficient-rank mass, is

\[
d_{\rm TV}(X,U)=\phi(1-\phi)
+\mu_{r-1}\max(0,1-3\phi),\qquad
\mu_{r-1}=2(1-2^{-r})\phi.
\]

The previous invertibility-event lower bound remains correct. The equality for
`q>=3` is an additional result, and the binary-field correction explains the
previous strict example at `q=2,r=3`.

## Point probabilities and normalization

Fix a matrix `M` of rank `s`. If `L` has rank `k`, the equation `LR=M` is
solvable exactly when `im(M)` is contained in `im(L)`. In that case each of the
`r` columns of `R` has `q^(r-k)` preimages, so its conditional probability is
`q^(-rk)`. The pointwise density relative to the uniform matrix law is therefore

\[
F(M)=q^{r^2}\Pr[LR=M]
=\sum_{L:\,\operatorname{im}(M)\subseteq\operatorname{im}(L)}
q^{-r\operatorname{rank}(L)}.
\]

For each fixed rank-`k` left factor there are `q^(rk)` possible matrices `M`
with columns in its image. Summing the density over all `M` cancels the weight,
giving `sum_M F(M)=q^(r^2)`, as required for normalization.

The density depends only on rank. Choose nested column spaces of dimensions
`s` and `s+1`; the set of compatible left factors shrinks and all summands are
nonnegative. Thus `F_s >= F_(s+1)`. Counting image spaces and surjections gives
the independently checkable formula

\[
F_s=\sum_{k=s}^{r}{r-s\brack k-s}_q
\prod_{i=0}^{k-1}(1-q^{i-r}),
\]

where the brackets denote the Gaussian binomial coefficient and an empty
product is one. The two highest-rank densities and the uniform corank-one mass
are

\[
F_r=\phi,\quad
F_{r-1}=\phi\frac{2q-1}{q-1},\quad
\Pr_U[\operatorname{rank}=r-1]
=\frac{q(1-q^{-r})}{(q-1)^2}\phi.
\]

## Why the lower bound is exact for q at least three

The finite product inequality gives

\[
\phi\ge 1-\sum_{j=1}^{r}q^{-j}>
\frac{q-2}{q-1}.
\]

For `q>=3`,

\[
F_{r-1}>
\frac{(q-2)(2q-1)}{(q-1)^2}
=1+\frac{q^2-3q+1}{(q-1)^2}>1.
\]

By rank monotonicity, every singular matrix has probability above its uniform
mass. Only invertible matrices have a deficit; their density is `phi<1` and
their uniform mass is `phi`. Total variation equals their entire deficit,
which is exactly `phi*(1-phi)`.

An independent proof also bounds
`rho=product(j=2..r)(1-q^(-j)) > 1-1/(q(q-1)) >= 5/6` for `q>=3`.
Then `F_(r-1)=(2-1/q)*rho > 25/18 > 1`. For `r=1`, the empty product
is one, so this argument also includes the scalar boundary.

For `q=2,r>=2`, the next layer is `F_(r-2)=(29/3)*phi`, and
`phi>(1/4)` follows by applying the finite product inequality to `j>=2`.
All lower-rank matrices are therefore surplus points. Only ranks `r` and
`r-1` can contribute a deficit, giving the binary-field correction above.
At `r=1` the two existing rank layers suffice; no negative-rank formula is used.

| Field and dimension | Exact TV | Extra mass beyond the invertibility event |
| --- | --- | --- |
| `q=2,r=1` | `1/4` | `0` |
| `q=2,r=2` | `15/64` | `0` |
| `q=2,r=3` | `3759/16384` | `147/16384` |

## Current PNW1 implication and scope

The unchanged [PNW1 source](../../../../trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs),
Git blob `5826a6e9a62154af9746b67ccc1a9dd6de041066`, uses
`q=4294967291` and rank parameter eight. A fixed eight-row/eight-column tile
of its factor product has the above square-product law under the ideal fresh
random-oracle model and successful canonical rejection sampling. Challenge and
tile selection must be independent of noise outcomes; rank filtering, a selected
winning nonce and other extra conditioning are outside this statement.

Consequently, the exact distance for that single marginal is `phi_8(q)*(1-phi_8(q))`,
whose decimal approximation is
`2.328306439249201723179269218994367e-10`.
The exact formula is both a lower and an upper bound for this specified marginal.
It is not an upper bound on a joint, adaptive or whole-protocol proof-reduction
error. Tiles share factors; the result does not assert their independence or
information-theoretic uniformity of a deterministic SHA-256 expansion.
No forgery, profitable shortcut, work-cost lower bound, quantum-hardness level,
model-quality result or whole-chain security-bit claim follows.

A future security argument can analyze the real product law directly. Changing
the production generator to force one marginal to be uniform would require a
new version and a separate hardness argument, and would still not establish
independent tiles. No such generator change is made here.

## Arithmetic checks and reproduction

One independent implementation checked 96 parameter pairs with field orders
`2,3,4,5,7,8,9,11` and dimensions `1..12`, plus the current large-prime case.
The composite prime powers use finite-field counting identities; arithmetic
modulo a composite integer is not treated as field arithmetic.

A second implementation used the previously independent rank-stratified
factorization counts for 30 pairs: field orders `2,3,5,7,4294967291` and
dimensions `1,2,3,4,8,12`. All normalizations and rank-density identities held,
and all 24 cases with `q>=3` had exact zero difference from `phi*(1-phi)`.
The current large-prime case was compared as a full rational number.
The original seven-case enumeration of 659,624 matrix pairs is preserved and
matches the new formulas; those pairs were not enumerated again.

The [standalone reference](../../../../scripts/pon_finite_noise_rank_reference_v1.py)
packages the second counting method. Its separate execution matches all 30
previous case objects, and is a portability recheck of the same method, not a
third independent mathematical implementation. Full source/output identities
are in the [exact-noise review](../../../../evidence/adversarial-system-audit-20261217/finite-noise-exact-review.json).

With two fresh output paths:

```sh
python3 -I -B scripts/pon_finite_noise_rank_reference_v1.py \
  --output /tmp/trnm-rank-result.json \
  --receipt /tmp/trnm-rank-receipt.json
```

These are finite arithmetic checks supporting a separately stated proof, not
native node, network, service-throughput or production-qualification experiments.
