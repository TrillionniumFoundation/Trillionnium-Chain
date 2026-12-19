# Finite PNW1 cost and noise obligations

This note is subordinate to the [sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md). It refines a fixed research profile; no mining-hardness, model-utility, public-service or production qualification is granted.

## Source

The [PNW1 source](../../../../trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs) is Git blob `5826a6e9a62154af9746b67ccc1a9dd6de041066` at `6cdea8ee23610baa3d9466771ffb578d9f46554a`, with `N=64`, rank parameter `R=8`, and prime `Q=4294967291`. Production code is unchanged.

## Exact matrix-operand counts

These counts exclude index arithmetic, field reductions, hashing, rejection sampling, memory management, serialization, search, authentication and network work.

| Explicit path | Matrix-operand multiplications | Ratio to one plain dense product |
| --- | ---: | ---: |
| Complete successful scalar reference `evaluate` / `prove` | `N^3 + 6 N^2 R = 458752` | 1.75 |
| Complete scalar reference replay with a bad trace, before correction | `N^3 + 2 N^2 R = 327680` | 1.25 |
| `PreparedTask::new`, one-time product setup | `N^3 = 262144` | 1.00 |
| Complete `PreparedTask::prove_with_progress` challenge, excluding setup | `N^3 + 2 N^2 R = 327680` | 1.25 |

The complete reference uses two noise products, the full tiled product, and four correction products. Every thin product costs `N^2 R`. This count requires valid inputs, successful noise expansion and no cancellation. A mismatching trace returns before corrections; other errors need their own path counts. No timing or scalar-reference cost is assigned to the default optimized verifier.

`PreparedTask::prove` delegates to `prove_with_progress`. For one fixed task and `M >= 1` complete challenges, including the cached product setup, the total is `N^3 + M(N^3 + 2 N^2 R)` and the per-challenge arithmetic ratio is `1.25 + 1/M`. These are neither time ratios nor optimal-adversary lower bounds. Repeated challenges of one fixed task do not create `M` distinct mathematical products; useful-update throughput requires separate accounting.

The transcript streams `512` tiles of `64` field values: `131072` value bytes. Adding the 16-byte domain and 32-byte challenge gives `131120` SHA-256 message bytes before padding. Internal hash input is separate from the `49188`-byte PNW1 wire proof, and it need not be materialized as one buffer.

## Finite marginal-noise witness

Assume ideal random-oracle outputs at distinct domain-separated noise queries, a fixed challenge and a tile fixed independently of noise, conditional on successful canonical rejection sampling. Factors `L` of size `64 x 8` and `R` of size `8 x 64` are independent uniform field matrices. The implementation forms `E=L R` without rejecting deficient rank. This is not an information-theoretic claim about a fixed SHA-256 implementation expanding a 256-bit seed.

For fixed eight-row and eight-column sets, `E_tile=L_I R_J` is the product of two independent uniform square matrices. Define

\[\phi_r(q)=\prod_{j=1}^{r}(1-q^{-j}).\]

Counting linearly independent columns gives uniform-square invertibility probability `phi`. A square product is invertible exactly when both factors are invertible, so the product probability is `phi^2`. The difference for this event gives

\[d_{\rm TV}(L_I R_J,U)\geq\phi_r(q)(1-\phi_r(q)),\]

where `U` is uniform square. At the current `q=4294967291, r=8`, the lower bound is approximately `2.328306439249201723179269218994367e-10`, on the scale of `2^-32`. A finite reduction cannot replace the product tile by a perfectly uniform tile without addressing its actual distribution. This lower bound is not a conservative upper bound for a reduction error, a forgery probability, a profitable shortcut, a quantum-hardness level or a whole-chain security-bit estimate.

Accepted values remain uniform conditional on sampler success because a proposal's acceptance indicator is independent of its accepted value. The original 128-block limit and `NoiseBudget` refusal remain. Adaptive challenge selection, rank filtering, a winning-nonce condition and an adversary's full oracle view require separate analysis. Tiles share factors, so marginal statements do not imply joint independence.

## Independent finite checks

The [reference](../../../../scripts/pon_finite_noise_reference_v1.py), with its [fixed preregistration](../../../../config/pon/fixtures/pon-finite-noise-preregistration-v1.json), actually enumerated all `659624` ordered matrix pairs in seven small prime-field/dimension cases. It computed each complete product distribution and checked event probabilities and total variation using exact fractions. An independently implemented rank-stratified count agreed for every case and for the current-parameter event bound.

The inequality need not be equality: at `q=2, r=3`, total variation is `3759/16384`, while the invertibility-event lower bound is `903/4096`. The [evidence summary](../../../../evidence/adversarial-system-audit-20261217/finite-work-profile-review.json) contains the exact small-case results and source/output hashes. Full outputs and independent code are retained in the audit bundle.

Reproduce with a fresh caller-owned output path:

~~~sh
python3 -B scripts/pon_finite_noise_reference_v1.py /tmp/trnm-finite-noise-output.json config/pon/fixtures/pon-finite-noise-preregistration-v1.json
~~~

The output is create-only. This mathematical experiment runs no node, sends no network requests and modifies no production code. Optimal-adversary, adaptive-query, hardware, joint-consensus and useful-model-update obligations remain open.
