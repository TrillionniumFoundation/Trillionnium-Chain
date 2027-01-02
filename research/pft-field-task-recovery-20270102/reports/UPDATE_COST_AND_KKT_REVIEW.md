# Update cost and the boundary of a no-SVD KKT reader

## What the source and measurements establish

The 1,000-row unprotected vector Update already performs **zero SVDs**. The protected 64-row case performs one thin SVD of a **2 by 128** anchor-feature matrix per readback, then applies a row-space projector. It does not construct the producer's full nullspace. The producer performs one design SVD for an unprotected fit, and an anchor SVD plus a reduced-design SVD for a protected fit. The frozen scalar reader uses two-pass row orthogonalization instead. [1–3]

Both production and readback invoke `contract.unpack`: it calls the full `validate_task`, which decodes its inputs, and then decodes the manifest and every payload again. Vector Update additionally repeats some artifact/matrix validation in normalization, `paired_data` and `_state`. The full training gradient is recomputed on every supplied row; it is not supplied by the producer or sampled. Full point-value validation walks 5,676 output numbers for the four base queries. [2,4]

The reader does not reimport NumPy or producer code on each warm readback. The producer adapter does read/hash/compile/execute its pinned source each call; warm dependency imports resolve already loaded libraries. Producer `evaluate` and `noise_fields` recompute query posterior features separately; vector readback computes each required query/train/anchor block once. [1,5]

An authorized diagnostic executed exactly one original-vector readback of each frozen Update, with no fit and no new data. The two complete calls took 0.496812339 s and 0.074784399 s. Exact repeated-byte decoding took 0.109871345 s and 0.009346789 s, respectively: **20.8570 percent combined**, passing a predeclared 10 percent gate. Each call made nine decode requests, of which four repeated previously parsed bytes. The protected SVD took 0.000586151 s in that single diagnostic call. Full records are under `context_readback_study_v1/diagnostic_v1` in the subsequent evidence package.

For the 1,000-row diagnostic, exclusive admission and JSON-decode groups were 0.170834666 s and 0.197784442 s; posterior preparation was 0.054915702 s, and update algebra plus remaining checks was 0.005632089 s. These are **instrumented single-call observations**, not stable performance percentages. The prior five-sample wall-time ranges were wide. They support investigating duplicate decoding first, not attributing Update cost to SVD or claiming an unmeasured speedup from removing it.

The separately authorized context reader changes only reuse of identical decoded bytes within the current call after the original strict validator succeeds. It retains all matrix, numerical, rank, point and binding checks. It is a separate research profile, not a change to frozen v1. Its performance comparison has its own preregistered budget and receipts; no KKT witness is implemented by that optimization.

## Exact-arithmetic feasibility of a multiplier witness

Let `Phi` be independently reconstructed train features, `A` anchor features, `B0` the bound parent readout, `B` the candidate, `alpha_i=weight_i/sum(weight)` and `rho>0` the existing ridge value. The declared problem is

$$F(B)=\tfrac12\sum_i\alpha_i\|(\Phi B)_i-Y_i\|_2^2+\tfrac\rho2\|B-B_0\|_F^2,\qquad A(B-B_0)=0.$$

Its full gradient is `G=Phi.T @ (alpha*(Phi@B-Y)) + rho*(B-B0)`. A candidate could provide a multiplier `Lambda` of shape `(anchor_rows, outputs)`. An independent reader would still reconstruct every feature/gradient row and check

$$R_p=A(B-B_0),\qquad R_d=G+A^\top\Lambda.$$

In exact arithmetic, `R_p=R_d=0` suffices for the unique constrained optimum: curvature is at least `rho I`, and for any feasible displacement `D`, the multiplier term is `-<Lambda,A D>=0`. This sufficiency does not require independent anchor rows; dependent constraints can make multipliers nonunique. The reader need not compute rank, nullspace, normal-equation factors or SVD merely to verify these residuals. This specializes convex KKT sufficiency to the fixed readout objective; it is not a general nonlinear-FBSDE training theorem. [6]

The producer's existing protected-fit anchor SVD already supplies `A=U Sigma V.T`. Retaining those factors would allow `Lambda=-U_r Sigma_r^{-1} V_r.T G` without another anchor SVD. The present producer does not emit that witness and overwrites `singular`/`vt` during the design SVD. An explicit sidecar adapter would need retained factors, a full-gradient calculation and recorded witness-generation cost; that work cannot be called free. [1]

## Boundaries a research implementation must preserve

1. The frozen result schema has no multiplier field. Use a separately bound research sidecar/profile; do not silently add keys to v1 or change its acceptance claim. Preserve parent/basis/masses/scalars, paired data, feedback H, all training rows, protection rows, numerical point checks and all effect gates.

2. KKT residuals do not verify producer-reported rank. Existing readers independently check `protected_rank` and `free_basis_dimension`. A no-SVD profile must explicitly stop asserting those rank claims, or supply a separately justified rank certificate. Exact optimality sufficiency and validation of a numerical-rank report are different requirements.

3. Identical thresholds do not imply identical admission. A componentwise bound `|R_d|<=tau` does not ensure the old projected-gradient maximum is at most `tau`; projection can introduce a `sqrt(k)` norm conversion. In exact arithmetic, a per-output `||R_d[:,o]||_2<=tau` does bound every component of the orthogonally projected gradient by `tau`. Floating-point/rank-rule differences still prevent declaring equivalence to frozen MGS/SVD admission.

4. Near-dependent anchors can require huge multipliers and cancellation. Bound witness bytes and magnitude, keep finite checks and the data-derived stationarity scale, and account for matrix-product roundoff. Do not enlarge tolerance just because `Lambda` or `A.T@Lambda` is large. Reject numerically unresolved cases instead of claiming rigorous accuracy from a small raw floating residual.

5. For an exactly feasible candidate and a certified exact residual bound `r=||R_d||_F`, strong convexity gives `||B-B*||_F<=r/rho` and `F(B)-F(B*)<=r^2/(2rho)`. At `rho=1e-8`, residual-to-solution bounds are sensitive. Current floating observations alone are not rigorous exact-residual bounds.

6. If feasibility is approximate, strong convexity gives `F(B)-F(B*) <= ||R_d||_F^2/(2rho) - <Lambda,R_p>`; replacing the last term by `||Lambda||_F ||R_p||_F` is a safe upper relaxation. It does not establish distance to the feasible optimum. That generally needs constraint-space conditioning information or an independently checked small feasible correction. Tiny protection residual with a huge multiplier is insufficient for an exact-solution claim.

7. NumPy documents SVD through LAPACK `_gesdd`; removing it avoids a reader factorization, but NumPy/BLAS matrix products would still share infrastructure with production. No native/HIA, actual-consumption, payment or consensus authority follows. [7]

The KKT sidecar is mathematically reasonable for bounded equality-constrained readout updates. Current evidence supports neither a guaranteed speed benefit from it nor replacement of the strict product profile. In particular, it cannot remove the already SVD-free unprotected reader's duplicate-decoding cost.

## Primary sources

1. [Pinned producer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/469485c3f54dca0588107ddccf00bd956819f2f1/tools/parameter_field/gaussian_decoupling_field.py), `fit_readout`, `_state`, `evaluate`, `noise_fields`; source SHA256 `a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad`.
2. [Exact original vector reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9019de7b2c895bbe5aa268216347387138a7b535/research/pft-field-task-recovery-20270102/vector_readback_study_v1/vector_readback_v1.py), `_update`, `_state`, `_compare_points`; SHA256 `1abe6707e0c1184888a78001aa7447fa108ce741dba13bfaec3cf08974ea4fc6`.
3. [Frozen scalar reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/881370f8639256a27357b2073c1869d9abf5a7cd/scripts/pft_gaussian_scalar_v1.py), `orthogonal_anchor_rows`, `verify_gaussian_update`.
4. [Frozen contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/881370f8639256a27357b2073c1869d9abf5a7cd/scripts/pft_field_contract_v1.py), `validate_task`, `unpack`, `paired_data`.
5. [Pinned producer adapter](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/881370f8639256a27357b2073c1869d9abf5a7cd/scripts/pft_gaussian_adapter_v1.py), `_load_source`, `execute_gaussian`.
6. Boyd and Vandenberghe, [Convex Optimization](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf), section 5.5.3 / Example 5.1. The specialization and residual bounds here are derived for this declared objective; no passages are reproduced.
7. [NumPy 2.3 SVD documentation](https://numpy.org/doc/2.3/reference/generated/numpy.linalg.svd.html).
