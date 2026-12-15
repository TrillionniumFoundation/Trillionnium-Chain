# Actual Rust head fitting to HIA QRR1 residual execution

The [probe](hia_residual_probe.py) executes the new Hepta Rust head fitter, compiles
the existing HIA candidate's unmodified residual kernel with its pinned native
compiler, and compares all signed residual bytes against independent Python integer
arithmetic. The [recorded result](HIA_BRIDGE_RESULT.json) is `PASS`: 14 local
numerical controls produced their expected results. This is a small numerical
interoperability result, not a model-quality or training-speed result.

## Sources and execution

| Input | Exact identity |
|---|---|
| Mainline audit baseline | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` |
| HIA candidate source | `f11f84e83efb62e46dd8e1b23fc58fb041af00ec` |
| Kernel | `hia/src/verification/q24_ridge_residual.hepta` |
| Kernel Git blob | `24b06341ac255eba900059876580e3827e7fa537` |
| Kernel SHA256 | `119ad27b202b264a6ff0cc2c236219e77bed7246e11b3db910f7c3d080837fba` |
| Hepta toolchain revision | `f33d8da316de8fdf27b504371f1a5310997ff548` |
| Native compiler SHA256 | `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54` |
| Executed Rust fitter SHA256 | `30fbed017c3c83873294988a7373eeb8f33b3cc2060c6adf6d3923d8b3a7e8d5` |
| Executed HIA shared object SHA256 | `a5e9815120abff630c894bd7b543906ab5d86860c48f9b0f8fb4218c5e87d5eb` |

The toolchain was restored from the existing local
`chain-hia-acc7-toolchain.tar.xz`, SHA256
`9e3f152c1b84af9cd0fd12ddd97d3ff7d792002581fdb84f726cc8d45d3c3918`.
The 2,245,220-byte archive contained 5,874,588 bytes of regular files. Its regular
file archive omitted Git's empty `refs` directory; recreating that empty directory
made the original detached checkout usable. Its recorded HEAD and tracked-clean
state were then checked. No toolchain source was changed or revision invented.

Python hosts source admission, canonical assembly rendering, fixture generation,
the exact oracle and subprocess orchestration. The pinned native compiler emits
the actual kernel object; GNU ld links the shared object. There is no Python
machine-emitter fallback. Only the backend's original `selfhost_elf` output-profile
selection changes the module name; source functions, signatures and effects remain
unchanged. The build records Core, compiler-wire, object, shared-object and linker
hashes. This does not rerun the candidate's complete compiler qualification.

The kernel runs in a fresh standard-library-only child process. That child loads
the captured, sealed shared-object bytes and invokes its exported `f0`; no Hepta
interpreter or compiler module is loaded in that process. Each call checks the
input, output suffix, scratch and buffer guards. No real user trajectory, external
service, network peer or production owner is involved.

## Exact input layout

All fields are little-endian. Every call supplies exactly 96 input bytes.

| Offset | Bytes | Meaning |
|---:|---:|---|
| 0 | 4 | Magic `QRR1` |
| 4 | 4 | Unsigned coordinate index, 0 through 3 |
| 8 | 16 | Four signed 32-bit Q24 coefficients |
| 24 | 32 | Four signed 64-bit Q48 entries of one Gram column |
| 56 | 8 | Unsigned Q24 ridge coefficient |
| 64 | 4 | Signed Q24 prior coefficient for this coordinate |
| 68 | 4 | Reserved zero |
| 72 | 8 | Signed Q48 RHS entry for this coordinate |
| 80 | 16 | Claimed signed 128-bit Q72 residual |

The existing contract bounds every weight and prior by `8 * 2^24` in absolute
value, every Gram/RHS entry by `2^62`, and ridge by
`1 <= L_q24 <= 1,000,000 * 2^24`. The output needs at least 16 bytes. Kernel status
0 returns the exact signed residual; 103 means the residual declaration differs
from the calculated value. The complete framing/range/error contract remains the
[original candidate documentation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f11f84e83efb62e46dd8e1b23fc58fb041af00ec/hia/src/verification/Q24_RIDGE_RESIDUAL.md).
This continuation exercises the regular layout and arithmetic declarations; it
does not claim to rerun all original numerical/ABI qualification cases.

## Same Q48 statistics and Q72 equation

For augmented Q24 features `x = (feature_0, feature_1, feature_2, 2^24)`, the
reference constructs the exact full Gram and RHS:

\[
G_{ij}^{48}=\sum_n x_{n,i}^{24}x_{n,j}^{24},\qquad
b_{a,i}^{48}=\sum_n x_{n,i}^{24}y_{n,a}^{24}.
\]

For each action and coordinate, it checks

\[
R_{a,i}^{72}=\sum_jG_{ij}^{48}w_{a,j}^{24}
+L^{24}\,2^{24}(w_{a,i}^{24}-p_{a,i}^{24})
-b_{a,i}^{48}2^{24}.
\]

This is exactly the new `HeadStatisticsV1` / `fit_cell_head_ridge_v1` residual
formula. The probe uses all entries of a dense, nondiagonal 4 by 4 Gram, including
feature/bias cross terms. It does not convert Q48 moments to Q24 or discard cross
terms. The two actions are checked independently and all eight action-major
coordinates match the Rust fitter's emitted decimal strings and HIA's actual
128-bit output.

There are 12 synthetic rows split across two disjoint shards. The Rust fitter
constructs and merges the actual head statistics before fitting. Value and
uncertainty rows remain equal to their prior values. Independent exact rational
elimination, using the same positive-ridge objective, gives a maximum fitted
coefficient error of `380118 / 1047331`, or approximately 0.362939701 Q24 units.
This is below half of one Q24 step.

For the sum of squared losses plus `lambda * ||w-prior||^2`, let
`A = X^T X + lambda I` and `r = A w - b`. Since `lambda = 1 > 0`,

\[
F(w)-F(w^*)=r^T A^{-1}r\le\|r\|_2^2/\lambda.
\]

The exact rational objective gap for both actions is
`101202995 / 8254329127333745655808`, approximately `1.2260596038613482e-14`.
The exact residual-based upper bound is `8675 / 72057594037927936`, approximately
`1.203898092327904e-13`. The probe checks the inequality using `Fraction` arithmetic.
The Rust output's floating representation of that upper bound is also retained.

| Control | Count | Observed result |
|---|---:|---|
| Actual fitted Rust head, nonzero quantization residuals | 8 | HIA status 0; exact Q72 bytes match Rust and Python |
| Separately constructed exact solutions | 4 | HIA status 0; every residual is zero |
| Truthful residual for a deliberately unsolved equation | 1 | HIA status 0; residual is large and nonzero |
| Incorrect zero declaration for that same equation | 1 | HIA status 103; output remains unchanged |

The truthful unsolved case makes the logical boundary explicit: accepting a
residual declaration establishes arithmetic consistency. It does not establish
that the residual is small or that a solver succeeded. A solver certificate also
needs the pinned complete Gram/RHS, positive-definiteness assumptions and an
approved norm/tolerance or objective-gap criterion.

## Dimension and ownership boundaries

The existing kernel directly verifies residual coordinates for a full head with
**three features plus bias**, subject to its numeric bounds. It does not directly accept the new Rust fitter's
general maximum of 64 features plus bias, or the experiment's 12-feature head.
A wider HIA verifier needs an explicitly versioned matrix extent, complete
coordinate coverage, checked accumulator/range bounds, and tests against the full
native statistics. Truncating a larger Gram, ignoring off-diagonal blocks or simply
repeating this four-coordinate equation does not establish the full residual.

Multiple actions can share a Gram, but their head roots, RHS, prior, ridge, action
order and complete coordinate coverage must be bound by an actual verifier. This
probe checks two actions. It does not implement production batching, durable
owner admission, authenticated moment collection, private evaluation, usefulness
rewards or model publication. No claim about training time, end-to-end energy,
WAN throughput or foundation-model capability follows from this finite result.

## Reproduction

Run from the Chain repository root after providing the exact original candidate
objects, a clean pinned Hepta toolchain, its bound compiler and the new research
head-fitter executable:

```sh
bash scripts/project-preflight.sh
PYTHONDONTWRITEBYTECODE=1 python3 qualification/trajectory-useful-learning/hia_residual_probe.py \
  --candidate-repository "$CANDIDATE_CHECKOUT" \
  --toolchain-root "$HIA_TOOLCHAIN_ROOT" \
  --compiler "$HIA_NATIVE_COMPILER" \
  --head-fitter "$HEAD_RIDGE_FITTER" \
  --head-source-manifest "$HEAD_SOURCE_MANIFEST" \
  --output /tmp/qrr1-bridge-new-observation.json
```

All inputs, outputs, original-source pins, build pins and the harness hash are in
the committed result. The optional source manifest preserves the supplied Rust
build record; a source map alone is not proof that a compiler emitted a binary.
The script refuses to overwrite a previous observation and records failures as
failures. Temporary compiled objects are removed after execution.
