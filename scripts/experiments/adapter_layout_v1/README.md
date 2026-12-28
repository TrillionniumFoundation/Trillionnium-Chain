# How one fitted adapter changes the storage workload

This synthetic probe follows the [shared-base accounting boundary](../../../docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md).
It checks the single-change premise of the [outer erasure experiment](../cell_outer_recovery_v1/README.md)
against actual fitted parameters. It has no connection to a live Hepta task,
selection authority, external operator, payment or work admission.

## Inputs and fixed decisions

The [input generator](factor_train.py) makes 16 pairs of 512-dimensional
linear regression tasks. Each pair shares inputs, noise and an immutable
base. In the shifted task the residual is a rank-four linear map plus
noise. In the stationary task it is noise. Fit the residual on 1,024 rows.
The selection rule requires a 5% relative reduction in mean square error
on the next 256 rows. Evaluate both alternatives on a final 256 unused
rows, including declined candidates. The rows come from a common synthetic
generator. The two folds are distinct. Their operator is the same.

The [CPU solver](projection.py) archives both FP32 factors, the training
minimum and the decision for every candidate in [projection.json](projection.json).
Each pair is a fresh start. No adaptive sequence, multiple-comparison
claim or language-model benefit is inferred. The separate T4 Adam route
in the input module has no measurement here. The original cloud request
had an unconfirmed allocation with no observed kernel submission. Every
number below comes from NumPy CPU execution.

## Why a rank-four solution is computable here

For full-column-rank inputs take the thin decomposition X = QR. For any
residual map M of rank at most four, orthogonality gives

```math
\|Y-XM\|_F^2=\|(I-QQ^T)Y\|_F^2+\|Q^TY-RM\|_F^2.
```

R is invertible, so the admissible RM are exactly the matrices of rank at
most four. By the Eckart–Young theorem the truncated SVD of the projection
solves the second term. For the retained SVD components solve
RA = U sqrt(S) and set B = sqrt(S) Vᵀ. The minimum squared residual is the
squared norm of Y minus the four largest squared singular values of QᵀY.
This total is divided by the scalar response count. The implementation
checks full rank and compares each FP32-serialized fit against the
binary64 minimum to 1e−12 absolute MSE. It assumes one linear map, a
frozen base, observed labels and quadratic loss. Full-batch QR and SVD
have real costs. No nonlinear optimization or universal training-time
result follows.

## Readback

The [CPU reader](readback.py) regenerates inputs, decodes every saved
factor pair and evaluates X(AB) in binary64. The fitter used (XA)B.
The [tests](test_layout.py) check a hand-computable residual, roster,
decisions, archive and accounting. Use Python 3 and NumPy 2.3.5.
Run `OPENBLAS_NUM_THREADS=1 python3 -OB test_layout.py` and
`OPENBLAS_NUM_THREADS=1 python3 -B readback.py` in this directory.
For a fresh fit run the absolute path of projection.py from a new empty
directory, then readback.py with `--fresh projection.json`. Factors can
differ across numerical libraries, especially signs and basis choices.

| Condition | Median train MSE, parent to fitted | Median selection MSE | Median held-out MSE | Adopt | NoUpdate | Lower held-out error |
| --- | --- | --- | --- | ---: | ---: | ---: |
| Shift | .034940 → .003876 | .034383 → .003950 | .034832 → .003951 | 16 | 0 | 16/16 |
| Stationary | .003906 → .003848 | .003906 → .004020 | .003906 → .004022 | 0 | 16 | 0/16 |

The stationary fits improve training loss yet make every held-out score
worse. A training transcript alone cannot justify using that update.

## Exact-byte consequences

The row-major 512 × 512 FP32 base occupies 64 aligned 16 KiB blocks.
A 512 × 4 and 4 × 512 FP32 factor pair fits in one additional block.
Both representations have the same 65-block budget with a zero slot for
the base or folded model. The readback compares each candidate chunk
against the complete existing parent content set. It counts only new
payload blocks before any network, manifests, replication or parity.

| Cohort offered to an evaluator | Base plus factors | Folded dense matrix |
| --- | ---: | ---: |
| 16 shifted candidates | 16 blocks | 1,024 blocks |
| 16 stationary candidates | 16 blocks | 1,024 blocks |

Every trial requires one new block in the factored layout and 64 in
the folded layout. Counting only accepted candidates omits half the
candidate payload offered for evaluation in this experiment. Totals
assume each trial starts from its parent. These are conditional costs
under each layout, without cross-trial reuse or a measured transfer.

The additional FP32 control compares X(W₀ + AB) with XW₀ + (XA)B on the
same complete inputs. At least one scalar differs in each of 32 trials.
The largest absolute difference in the recorded CPU run was about
2.86e−6. Exact output identity cannot be inferred from the algebraic
identity. A loader must pin the representation, computation order,
numeric policy and dependencies before claiming reproducible outputs.

A [bounded native TCP replay](tcp/README.md) measures delivery and cold
readback of all 32 pairs using these saved factor bytes.

## Evaluation cost

The [sequential allocation study](selection/README.md) independently
solves an idealized decision problem for binary paired outcomes. The
loss-based decisions archived here are unchanged. Row win probability
and average loss improvement answer different questions.
