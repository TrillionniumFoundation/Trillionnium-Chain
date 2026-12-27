# Independent check for a minimum-norm linear readout

[Checker](minimum_readout.py) · [Tests](test_minimum_readout.py)

This local numerical check applies to an authorized, ordered set of feature rows and targets. The inputs, labels and coefficients may themselves be sensitive. Keep them inside the authorized evaluation process. No network, transaction, reward or eligibility decision is implemented.

Let \(A\) be an integer matrix, \(s\) a scale exponent, \(X=2^{-s}A\), and \(Y\) an integer label matrix. Suppose a witness contains an integer matrix \(C\) and positive denominator \(d\). Form \(U=CA\). Require

\[
 UA^T=dY^T,\qquad W_*=2^sU/d.
\]

Then \(XW_*^T=Y\). Each row of \(W_*\) belongs to the row span of \(X\). Every difference between two interpolants has its rows in the null space of \(X\). By orthogonality, the squared norm of an alternative equals the squared norm of \(W_*\) plus the squared norm of the difference. Hence the exact minimum Frobenius norm interpolant is unique. This works with dependent rows whenever the check accepts. There may be several witnesses. An absent witness does not establish infeasibility.

The delivered matrix is output-major little-endian binary32. Compare every word to the rational value independently. In units of \(2^{-149}\), the midpoints adjacent to a finite magnitude \(m\) are half the sum of its value and each neighbor. Cross multiply by twice the positive denominator, admitting exact midpoint equality only at even low bits. The formal upper neighbor of the largest finite magnitude is \(2^{128}\). Exact zero requires positive zero. A negative nonzero value that rounds to zero requires negative zero. The check certifies a rounding of the exact minimizer. Subsequent finite-precision products or application-specific decisions require their own test.

Scope is 1–8 rows, 1–384 columns, 1–28 outputs, integer targets of magnitude at most 16, scale 0–40, features in [−1,1], and coefficient and denominator magnitudes below \(2^{1024}\). The caller supplies inputs as bounded tuples of built-in integers. No untrusted decoder or application event is handled. Cost is linear in rows times features times outputs for integer operations with these bounds. It may exceed the cost of an approximate fit.

From the repository root run

~~~sh
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python -B -m unittest test_minimum_readout
~~~

Four tests passed in a local checkout and five isolated project-boundary reproductions. The two-row sweep enumerates all nonsingular matrices over five entry values. A first version of the test generated negative zero by dividing an exact zero by a negative determinant. The test now constructs canonical zero. The rule is unchanged.

The caller must still establish the correct set of retained sources, feature derivation, consent, deletion outside this state, workload, independent downstream use and price. An old matrix can remain correct after deleting a redundant row. Successful verification is evidence of the current numerical solution only.
