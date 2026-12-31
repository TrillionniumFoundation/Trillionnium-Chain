# What the head-edit solve establishes

Let `X` contain the 32 frozen last-head features and a constant bias column,
`T` contain transformed residual targets from the **original** four-step
autoregressive rollout, and `W0` be the original final affine head. All matrices
in this derivation refer to that fixed design. The experiment minimizes

`J(Delta) = ||X (W0 + Delta) - T||_F^2 / n + lambda ||Delta||_F^2`.

Every coordinate, including the bias row, receives the same positive penalty.
Writing `G = X'X/n`, `C = X'T/n` and `A = G + lambda I`, differentiation gives
`A Delta = C - G W0`. Since `G` is positive semidefinite and `lambda > 0`,
`A` is positive definite. Consequently the real-arithmetic stationary point
`Delta* = A^(-1) (C - G W0)` exists, is unique and minimizes this quadratic.
The implementation uses a linear solve, not an explicit matrix inverse.

For any real scalar alpha, expansion around zero gives

`J(alpha Delta*) - J(0) = -(2 alpha - alpha^2) tr(Delta*' A Delta*)`.

Thus all preregistered alphas in {0.25, 0.5, 1} cannot increase this exact
fixed-design surrogate in real arithmetic. This statement includes the penalty
on the *change* from the original head; it is not a penalty on absolute `W`.

## Numerical and rollout limits

The program accumulates normalized Gram and cross matrices in F64, records the
condition number and the relative linear-system residual, then rounds the
candidate head back to F32. The proof does not assert exactness of those finite
precision operations. An independent 16-case comparison with augmented
QR/lstsq included ordinary, rank deficient, constant and tiny features; its
largest coefficient difference was approximately 5.02e-12. That is a solver
check, not evidence about any video's prediction quality.

For the actual two training checkpoints, the lowest-ridge system condition
numbers were approximately 45,518 and 30,460. Relative solve residuals were
3.54e-15 and 4.17e-15. These observations support numerical accuracy for these
small systems; they are not universal conditioning guarantees.

The surrogate targets apply `atanh(clip((future - original_last)/0.1, -.95, .95))`.
The original rollout, the clipping, and the transformation all matter. The
edited model changes its future recurrent state and its future input images.
Its features therefore cease to equal the fixed design at later rollout steps.
Minimizing `J` does **not** minimize nonlinear closed-loop pixel MSE, and does
not prove improved generalization. The original target clipping fractions are
retained in the experimental result, not hidden as exact reachable targets.

## What validation guarantees

Each seed evaluates 13 actual nonlinear autoregressive candidates, including
the unchanged original, on the same frozen seven validation captures. The
selection key is `(mean capture MSE, candidate index)`. It therefore guarantees
that the *measured validation score* of the selected candidate does not exceed
the original candidate's measured score, with deterministic tie breaking. It
does not eliminate validation selection bias or establish a population risk
bound. The two seeds are model replications, not independent environments.

The original science pass retained all 26 candidates' capture and horizon
aggregates, solver diagnostics and selected weight identities. It did not
persist validation window-level errors. The external-only wrapper was enhanced
before its first invocation to retain `WINDOW_SCORES.json`; this is output
retention, not a second round of model or hyperparameter selection.

## Independent external outcome

Both seeds were selected and sealed before any KTH pixel decoding. The decoder
binds that seal and the completed selection result before launching a decoder.
The evaluation-only program verifies all six model digests against the same
seal, verifies the external manifest's seal binding, and has no training,
candidate creation or selection path.

The 612 KTH windows overlap within 36 captures. Six people occur in each of six
action categories. Seed averaging precedes capture, category and person
aggregation. Neither the windows nor the seeds are treated as independent
environmental trials. A descriptive improvement or regression on these fixed
captures is a finite observed result. It is not a full source-by-category
Cartesian test, a stable deployment qualification, or a guarantee on a newly
drawn source or person.
