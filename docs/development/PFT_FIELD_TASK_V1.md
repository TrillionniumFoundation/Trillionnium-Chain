# Bounded FieldTask application interface V1

This interface executes registered numerical work and independently reads its
results. It has no native adoption, customer-use, payment or consensus authority.
Its fresh schemas do not replace existing PFT, native-loader or service schemas.

## Components and discriminated tasks

| Component | Responsibility |
| --- | --- |
| [Contract](../../scripts/pft_field_contract_v1.py) | Exact manifest/payload types, source pins, domains and budgets |
| [Fixed numerics](../../scripts/pft_fixed_numeric_v1.py) | Cholesky work, exact-sum inference and independent rational residual |
| [Gaussian scalar reader](../../scripts/pft_gaussian_scalar_v1.py) | Point values, protection, stationarity and feedback coefficients; no producer import |
| [Producer adapter](../../scripts/pft_gaussian_adapter_v1.py) | Explicit source-pinned constructor/evaluate/fit calls |
| [Task API and CLI](../../scripts/pft_field_task_v1.py) | Execute, independently verify, preserve receipts and separate effect states |

The [frozen profile](../../config/pon/pft-field-task-profile-v1.json) has SHA-256
`d7c243e310c784dac0a06bc613490580db8e18af41ecc015e6a26a0ab8db81b9`.
Tests check its exact bytes.

| Family | Kind | Exact payload names | Actual work |
| --- | --- | --- | --- |
| `fixed-head-quadratic-v1` | `FieldSolve` | `problem` | Finite symmetric `A W=B` solve and independent residual |
| Same | `FieldEvaluate` | `field`, `query` | Rounded-products, exact-sum `X W` |
| Same | `FieldUpdate` | `parent`, `pairs` | Direct ridge-to-parent solve |
| `gaussian-mixture-analytic-fbsde-v1` | `FieldSolve` | `problem`, `query` | Construct registered analytic field and evaluate declared points |
| Same | `FieldEvaluate` | `field`, `query` | Cold-load field, evaluate and independently read it |
| Same | `FieldUpdate` | `parent`, `pairs`, `query` | Actual weighted ridge SVD, with optional declared anchor protection |
| `gaussian-analytic-semantic-feedback-fbsde-v1` | All three | Same names as the corresponding Gaussian kind | Separate matched-feedback family; check fixed matrix, changed drift and generator |

Only updates require paired data and a parent. Pure solves do not fabricate a
dataset. Gaussian solve queries are mathematical verification points, not labels
or training examples. Unsupported kind/family/profile combinations refuse.

## Exact manifest and resource admission

A `trnm.pft.field-task-manifest.v1` contains exactly `schema`,
`protocol_sha256`, `task_id`, `task_kind`, `family`, `numeric_profile`, `domain`,
`input_semantics`, `output_semantics`, `objective`, `bindings`, `budget`.
`task_id` is a caller-supplied 64-character lowercase hexadecimal commission ID.
`domain` fixes state/output dimensions; Gaussian also fixes `time_interval:[0,T]`.
`bindings` maps exact payload names to SHA-256. `budget` contains `max_rows`,
`max_parameters`, `max_work_terms`. The permitted objective and input/output
semantics are registered per discriminant in `CONTRACTS`.

Gaussian manifests also require `producer_code_sha256` for the reviewed base
producer. Feedback additionally requires `feedback_code_sha256` for the wrapper.
Execution receives explicit source paths, checks their bytes, and resolves the
wrapper import to that exact pinned base module. Missing modules/dependencies
refuse; there is no fallback implementation. Production uses NumPy/SciPy;
independent readback uses Python's standard library only.

The caller supplies an independently retained expected manifest digest to
`validate_task`. A producer-selected self-hash is not an independent expectation.
Pins bind original bytes. JSON duplicates, nonfinite numbers, nonzero literals
underflowing to zero, boolean numbers and integers outside the exactly represented
binary64 integer range refuse. Validated tasks retain immutable bytes and are
rechecked on execution/readback entry. A source digest does not authenticate
data origin, user identity or physical execution.

| Bound | Fixed head | Either Gaussian family |
| --- | --- | --- |
| State/output dimensions | 64 / 32 | 32 / 32 |
| Basis count | State dimension | 256 |
| Rows | 256 | 1024 |
| Field parameters | 4096 | 32768, including feedback entries |
| Work terms | 2,000,000 | 64,000,000 |
| Each payload and result | 2 MiB | 2 MiB |

Work terms are conservative admission expressions, not measured FLOPs, energy,
time or fees. Semantic queries use posterior/readout cost, not full Hessian cost.
Before execution, output size is bounded by 32 bytes per numeric value plus
8192 fixed bytes. Some dimension/row combinations still refuse work or result
budgets. Large updates can use a bounded actual batch; rows are never dropped
silently. Inputs are supplied expanded features or identity Euclidean states.
No tokenizer, encoder, feature program or decoder executes here.

## Fixed-head mathematics and native compatibility

`problem` is `trnm.pft.spd-quadratic.v1` with `schema,a,b`, for objective
`0.5 tr(W' A W)-tr(B' W)`. Exact symmetry and positive finite binary64 Cholesky
pivots are required. This is numerical admissibility, not an exact
positive-definiteness certificate near degeneracy. Independent readback computes
the matrix residual from exact rational representations of supplied floats and
requires scaled backward error at most `1e-10`; it does not reuse solver factors.

Fields use `trnm.pft.fixed-head-field.v1` with
`schema,family,numeric_profile,weight`. Queries use `trnm.pft.fixed-head-query.v1`
with `schema,x`. Inference rounds each binary64 product, sums those products
exactly, then rounds once to nearest even. Unsupported subnormals, nonzero
underflow and overflow refuse; arbitrary BLAS dot is not a substitute.

Paired data use `trnm.pft.paired-readout-data.v1` with
`schema,source_sha256,sample_ids,x,y,ridge`. IDs must be unique and ridge positive.
Update minimizes `0.5 ||X W-Y||_F^2+0.5 lambda ||W-W_parent||_F^2` using declared
rounded equations `A=X'X+lambda I`, `B=X'Y+lambda W_parent`.

The inference arithmetic relates to native `hcsn-pft-readout-research-v1`, but
the new wrapper is not its single-file candidate/aggregate-head schema.
`native_loader_wire_compatible` stays false. No old head or permission is invented.

## Gaussian artifacts and coupled semantics

The base artifact uses `hepta.gaussian-decoupling-field.v1`, family
`gaussian-mixture-analytic-fbsde-v1`, profile `numpy-binary64-logsumexp-v1`, with
`centers[K,d],masses[K],readout[K,m],ell2,sigma,nu,T`. Scalars are positive and
`T` is strictly positive. Masses are finite, nonnegative with positive total,
and need not arrive normalized. For `lambda=sigma^2/nu`, `w=ell2+sigma^2(T-t)`,

\[
p_j\propto m_j e^{-\lVert x-c_j\rVert^2/(2w)},\quad
Y_c=(\lambda/w)(x-E_p[c]),\quad Y_s=E_p[\mathrm{readout}].
\]

The base drift is `-nu Y_c`. Updating semantic readout leaves that control/drift
fixed. This is a structured analytic family, not a general arbitrary-FBSDE or
full-Transformer solver. A query is `trnm.pft.gaussian-query.v1` with `schema,t,x`,
`0<=t<=T`. Semantic output is `semantic_u[N,m]`; full output additionally returns
`potential[N],control_u[N,d],drift[N,d],control_z[N,d,d],semantic_z[N,m,d]`.

Scalar readback directly computes requested components, checks finite values and
posterior normalization, and compares with absolute tolerance `1e-11` plus
relative tolerance `1e-10`. It neither imports the producer nor certifies an
entire unbounded domain from finitely many points. NumPy output is not claimed
bit-identical across BLAS implementations. No sampled path is returned.

Gaussian paired data add `fit_time:0`,
`fit_policy:weighted-ridge-fixed-basis-with-declared-protection-v1`,
`sample_weights`, `protected_x`. Weights may be null for equal weights, or finite
nonnegative values with positive total. Protection may be null or a supplied
anchor matrix. With `Phi=p(0,x)`, normalized weights `alpha` and anchor features
`H_a`, the producer's actual SVD solves

\[
\min_B\tfrac12\sum_i\alpha_i\lVert\Phi_iB-Y_i\rVert^2+
\tfrac\lambda2\lVert B-B_0\rVert_F^2,\quad H_a(B-B_0)=0.
\]

Readback independently reconstructs features, checks fixed basis/parameters and
anchor changes, and checks the gradient projected off the anchor row space.
Stationarity tolerance is `1e-10+1e-9*scale`, with scale equal to the sum of
maximum absolute data-gradient and regularizer contributions. Twice-reorthogonalized
scalar rows use rank threshold `1e-12`; residual norms within a factor of ten
refuse as ambiguous. Independent and producer-reported protected ranks must
agree. Full protection can correctly return the unchanged parent. Protection
is not inferred for undeclared inputs. The actual producer report and candidate
are retained; reported zero backward/optimizer steps are not execution attestation.

### Separate semantic-feedback family

The wrapper has schema `hepta.gaussian-feedback-fbsde.v1`, family
`gaussian-analytic-semantic-feedback-fbsde-v1`, profile
`numpy-binary64-compensated-feedback-v1`, and exactly
`schema,family,numeric_profile,base_field,feedback_matrix H[d,m]`.
It retains analytic `Y,Z` and declares matched coefficients

\[
b=-\nu Y_c+HY_s,\qquad f=-ZHY_s/\sigma.
\]

This is a separate registered generator, not an arbitrary force silently added
to the zero-driver family. Full output uses `base_potential` and adds
`driver[N,d+m]`. Scalar readback independently checks force, drift and driver.
Update fixes both parent basis and `H`, fitting only base readout. Changing `H`
refuses. Semantic outputs and drift can change under this matched family.

## Scientific result, consumption and payment stay separate

| Observation | Status supplied here |
| --- | --- |
| Scientific result | Verified only within the explicitly recorded numerical scope |
| Model improvement | `not-evaluated` |
| Actual consumer use | `not-observed-by-this-verifier` |
| Native payment | `not-observed-by-this-verifier` |
| Reference settlement | `not-run` |
| Additional consensus credit | `0` |

Unknown result fields, including producer `paid`, `consumed` or adoption flags,
refuse. A replay issues no credit and dispatches no effects. An exclusive local
receipt preserves an observation, not durable global duplicate settlement.
An interrupted/incomplete receipt is not success.

The chain already has real development funding through
[funded-service-contract-dev-v1](specs/pon/FUNDED_SERVICE_TASK_V1.md) and the
[escrow executor](../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor/funded_service_v1.rs).
It can pay or refund one escrow once; this adapter does not call it. Base-service
and improvement-bonus payments require separate obligations or a new reviewed
multi-obligation protocol, not an assumed partial atomic payout. Executed payment
comes from the existing [native owner](../../trillionnium/crates/trnm-pon-node/src/store/funding/payment.rs),
not reference conditional counters. Improvement and actual use likewise require
their independent evaluation/current-selection/consumer owners.

Private-ci `PftBoundaryBindingV1` has dataset-derived publication and owner/parameter
constraints that do not fit every pure solve/evaluation. Those fields are not
fabricated, and that envelope is not called an existing Chain FBSDE standard.

## Execution, readback and retained tests

Retain reviewed manifest and producer expectations before receiving work:

```bash
python -B scripts/pft_field_task_v1.py execute manifest.json EXPECTED_MANIFEST_SHA256 \
  --payload parent=parent.json --payload pairs=paired-data.json --payload query=query.json \
  --parameter-field-module /path/to/gaussian_decoupling_field.py \
  --result result.json --receipt execution-readback.json

python -B scripts/pft_field_task_v1.py verify manifest.json EXPECTED_MANIFEST_SHA256 \
  --payload parent=parent.json --payload pairs=paired-data.json --payload query=query.json \
  --result result.json --receipt independent-readback.json
```

Feedback execution also requires `--feedback-field-module`. Readback loads
neither producer. `trnm.pft.field-task-result.v1` binds exact manifest/family/kind.
Gaussian Solve/Update return `field,solver_report,point_values`; Evaluate returns
values directly. Python APIs are `validate_task`, `execute_task`, `verify_result`.
The CLI verifies before writing successful output and preserves file collisions.

```bash
bash scripts/project-preflight.sh
PFT_PARAMETER_FIELD_MODULE=/path/to/gaussian_decoupling_field.py \
PFT_FEEDBACK_FIELD_MODULE=/path/to/gaussian_feedback_fbsde.py \
  python -B -m unittest discover -s scripts -p test_pft_field_task_v1.py -v
```

Missing real dependencies fail integration setup rather than being skipped.
Tests retain the original five-row fixture from
[`ee05baf4` raw-statistics tests](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ee05baf402d81619965e53445aac02d212a9b2b1/scripts/test_pft_raw_statistics_readback.py),
single-center analytic expectations, actual producers, protected/full-protection
updates, separate-process readback, matched-driver negatives, bad-result/pin/
profile/range/budget refusals and effect/receipt separation. Synthetic fixtures
are not new customer-training or model-quality evidence.

Local Python observations do not replace whole-source Cargo/lockfile, Clippy,
source-integrity and Markdown gates on the actual integration commit. No native
Rust schema, consensus rule, funding operation or activation is changed here.
