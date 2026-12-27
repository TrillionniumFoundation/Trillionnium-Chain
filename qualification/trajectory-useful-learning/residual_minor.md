# Exact lower bound for a fixed-head residual update

This offline test accepts caller-pinned rational data only. For a proposed update to a rank r residual branch with a fixed linear head and fixed bias, subtract the unchanged skip and bias contribution from the requested score table. Denote the result by M. The candidate residual table has rank at most r, even if both factors change.

Use [residual_minor.py](residual_minor.py) to check one square submatrix H of M with order r+1, selected by distinct row and column indices. The caller also supplies matching nonnegative per-entry error budgets E. If H is invertible, the returned bound is the largest row sum of the product of the entrywise absolute inverse and E. With any allowed perturbation D of the submatrix, the infinity operator norm of the inverse times D is at most that bound. If it is strictly below one, a nonzero null vector of H+D would have norm strictly smaller than itself. Thus every allowed submatrix is nonsingular. Even one such witness rules out the entire rank r proposal.

At equality the conclusion fails. For H the order-five identity and E constant 1/5, subtract the constant matrix and the row sums vanish. A singular minor or a large bound gives unknown. It cannot establish feasibility. Only the selected entries are read. The caller must validate the complete data contract, alignment and permitted error model elsewhere.

The argument applies to real linear operators. Actual reduced-precision evaluation needs a separate rounding bound or a direct replay. It does not confer training credit, model acceptance, execution authority or payment. This implementation uses bounded inputs and small fractions for local research only. It is outside consensus. No training examples or weights are needed to run the [tests](test_residual_minor.py).

~~~sh
python -B -m unittest test_residual_minor test_abstention_edit test_useful_learning_gate
~~~
