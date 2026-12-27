# Checking a lossy routing index with integer arithmetic

[Checker](quadratic_bound.mjs) · [Synthetic tests](test_quadratic_bound.mjs)

A coordinator that can independently reconstruct a symmetric integer residual E can certify a uniform bound on its quadratic form. The residual can be for a single score or for a difference of two scores. This is an offline qualification check. No production dispatch, consensus or payment path changes.

For each sign take an integer matrix B with denominator d > 0. It may come from a rounded floating factorization. Given a nonnegative integer guess n, compute

$$R=d^2(n I \pm E)-BB^T.$$

For each row compute the sum of absolute off-diagonal entries minus its diagonal entry. Set h to the ceiling of the largest nonnegative shortfall over both signs and all rows divided by d². Then R + h d² I is symmetric with nonnegative diagonal at least the absolute off-diagonal row sum. Its quadratic form is nonnegative by bounding each cross term with the sum of the two squares times the coefficient magnitude. Adding back the Gram term and dividing by d² proves

$$|x^T E x| \leq (n+h) x^T x.$$

The maximum absolute row sum of E is also sufficient. Taking the smaller of these two certified bounds remains valid. The factors can be poor or rank deficient. Both signs must be checked. Inputs are dense local BigInt arrays of order 1 through 64, each magnitude below 2⁶⁴. The caller must separately check whether the result fits its storage and score format.

For two approximate scores a and b, let the omitted difference have absolute value at most g times the certified radius, where g is nonnegative. Discard a only if a plus that margin is strictly smaller than b. Equalities remain eligible. This rule cannot validate the source of E, honest evaluation, consent, utility, or demand. Witness transmission costs belong to any protocol that sends the factors across machines.

Run `node test_quadratic_bound.mjs` from this directory. Node 22.24.0 checked both signs using principal minors for 1,029 two-dimensional matrix and witness combinations, plus exact examples, large integer products, invalid shapes, invalid signs and tie controls.
