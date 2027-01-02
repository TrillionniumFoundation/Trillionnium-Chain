# Independent NumPy readback study v1

Status: preregistered before any study measurements or fixture execution.
Target directory: /workspace/scratch/05110bb45cdf/pft_continuation/chain/.recovery/vector_readback_study_v1
Research scope only. The frozen Chain scalar profile and nine product files are unchanged.

## Question

Can a vectorized, algorithmically independent readback of the four already fixed Gaussian FieldTask operations reduce validation cost relative to the existing scalar oracle, without relaxing any numerical comparison tolerance? This study does not grant native execution, HIA, consensus, credit, payment, actual consumption, or model-quality qualification.

## Fixed workload and admission budget

Only the restored task payloads for (1) selected-field evaluation at the first four validation inputs, (2) fixed-basis readout update on the 1,000 already fixed training pairs, (3) compensated-feedback evaluation on those same four inputs, and (4) protected update on the first 64 training pairs with the first two validation inputs as anchors may be measured. Validation labels and final-test labels are outside this study. There is no model selection, encoder fitting, or additional quality evaluation.

The existing strict contract validator admits every task. Its Gaussian limits remain K <= 256, state/output dimension <= 32, rows <= 1,024, parameter count <= 32,768, work terms <= 64,000,000, and 2 MiB per declared payload/result. A result accepted only by this research implementation is not thereby accepted by the frozen scalar verifier. The task manifest, protocol, exact parent, base geometry/masses/scalars, and fixed feedback matrix must remain bound.

The verifier uses one feature evaluation per required input block: the declared query, the declared training pairs for updates, and the declared protection anchors when present. All intermediates must be finite. Point comparison remains absolute 1e-11 plus relative 1e-10; projected stationarity remains absolute 1e-10 plus relative 1e-9. Protection uses the existing point bound. The rank threshold remains 1e-12, with the existing factor-of-ten ambiguity band interpreted in a separate SVD rank-admission profile. SVD rank checks are explicitly distinct from the scalar two-pass modified Gram-Schmidt admission rule and may differ near degeneracy.

## Independent numerical method

Compute logits relative to a deterministic active reference center, using
(x - c_ref) dot (c_j - c_ref) / w - ||c_j - c_ref||^2 / (2w)
plus normalized log masses. Normalize with NumPy max, exp, and sum. Derive potential, control and semantic values, full diffusion fields, drift, and compensated driver from posterior centered moments. Independently verify the normalized weighted-mean ridge gradient relative to the bound parent and its projection into the protection nullspace.

The research verifier must not import production GaussianField, fit_readout, SciPy logsumexp, or the scalar implementation. Contract validation helpers may be imported. NumPy and its numerical libraries are shared infrastructure with the producer; independence is algorithmic and source-level, not implementation diversity of the numerical backend.

## Functional controls before timing

A separate driver may import the scalar oracle and compare small declared mathematical fixtures. Controls include a changed declared point, a nonstationary candidate, a changed fixed feedback matrix, and a candidate that breaks a declared protection anchor. Every control must be rejected for a recorded reason. The vector implementation itself never imports the scalar oracle.

## Measurement protocol

The parent process will measure the producer, existing scalar readback, and research vector readback in the same newly recovered environment, with one recorded warmup and exactly five recorded timed repeats per fixed operation. Warmup time, cost, and operation counts are recorded, but excluded from the five-repeat summary statistics. Record the complete-operation timing boundary, every numerical verification repetition, SVD calls, array shapes, Python/NumPy/BLAS identity, task/source identities, and the inclusion or exclusion of JSON decoding and serialization. Report cold import and JSON boundaries separately from warm complete-operation results. Do not compare an old virtual-machine producer timing with a new virtual-machine verifier timing.

Each verifier measurement validates immutable task bytes and the exact result bytes. Producer and verifier timings are separated and reported both individually and as a pipeline total. No timing result will be claimed as consensus qualification, end-to-end native adoption, a payment, or a gain in scientific quality. Recovery replay cost is recorded separately from the lost original-run observations.

## Reporting and stopping

Report median, range, and all five samples rather than only the fastest sample. A finite or binding failure is a failed operation, not a silently retried success. Do not broaden the workload after observing results. If the independent vector profile disagrees with scalar acceptance, report the specific case and retain the frozen scalar result as the existing contract boundary.

