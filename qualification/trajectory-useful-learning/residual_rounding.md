# From a real rank constraint to an ordered binary32 score test

[Code](residual_rounding.py) · [Tests](test_residual_rounding.py) · [Rational minor](residual_minor.md)

This is an offline sufficient bound for a fixed input width of 384, a four-unit residual bottleneck, a skip addition, a 384-element linear readout and one bias addition. Treat one output coordinate at a time. All inputs and coefficients are the exact reals represented by their binary32 words. The caller verifies norm caps and dimensions. There is no settlement or execution path here.

Assume ordinary left-to-right products and sums with round-to-nearest, gradual underflow and no overflow, intermediate truncation, flushing or reassociation. Write $u=2^{-24}$ and $\eta=2^{-149}$. Each rounded scalar operation has a representation $z(1+\delta)+e$, with $|\delta|\le u$ and $|e|\le\eta$. Each term of a width n dot product passes through at most $n+1$ roundings. For depth k, expanding absolute products bounds the deviation from one by $(1+u)^k-1\le ku/(1-ku)=\gamma_k$ when $ku<1$. Each of at most 2n absolute errors per row is amplified by no more than $1+\gamma_{n+1}$.

For an m by n matrix of Frobenius norm at most F acting on an exact vector of norm at most R, the norm of the local rounding error therefore satisfies

$$E(n,m,F,R)=\gamma_{n+1}FR+2nm\eta(1+\gamma_{n+1}).$$

Cauchy–Schwarz in each row and the sum of squared row norms give the first term. The second uses $m\ge\sqrt m$. A preexisting input error of norm e contributes at most Fe in addition, and the local E must use the norm of the already rounded operand. Addition to the skip vector adds at most $u(\|x\|+\|\widehat t\|)+384\eta$. Apply the same scalar estimate to the final bias. The implementation composes these inequalities over exact fractions. With every supplied norm at most 1024 and these fixed dimensions, partial dot products stay far below binary32 overflow by the same absolute-product bound on each prefix.

For example, for Frobenius caps 16 on each bottleneck matrix, input norm at most 1.001, readout row norm at most 7 and absolute bias at most 1, the absolute score error is below 0.084. This conservative bound covers every parameter choice inside the caps. To exclude all such implementations, enlarge the caller's per-score acceptance radius by this amount and any reference discrepancy, then require a strict minor obstruction. Failure to exclude means unknown. Numerical conformity of a different candidate still requires its own test.

Run the standard library tests from this directory.

~~~sh
python -B -m unittest test_residual_rounding test_residual_minor
~~~
