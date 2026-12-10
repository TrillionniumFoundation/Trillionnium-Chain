# Sharper conditional credit-mean bound for the fixed half-space target profile

This is an algebraic refinement under an assumed conditional Bernoulli ticket model. It is not a proof that the implemented ticket has that distribution, a physical resource-cost lower bound, an accepted/delivered honest-progress theorem, or a quantum reduction. No qualification flag is changed.

## General statement and proof

Suppose 0 < p <= p_max <= 1, and let W = floor(1/p), mu = p W. Set m = floor(1/p_max). Then

    mu > m/(m+1),  and therefore mu >= a := m/(m+1).

Proof: W >= m >= 1. From W <= 1/p < W+1, one has p > 1/(W+1). Consequently mu > W/(W+1) >= m/(m+1). The strict inequality can safely be relaxed to the displayed deterministic lower bound. No independence between different attempts is used by this algebra. To identify mu with a conditional mean, the success probability p must actually be conditional on the full preceding history, and the target must be predictable.

This is stronger than the earlier convenient a = max(1/2, 1-p_max). It still does not supply the distributional premise.

## Fixed Trillionnium-Chain scope

Read-only source at commit da605300b1c8c6810b27805236e3aedb00a3c519 was rechecked; no local diff was present in the cited files.

- config/pon/joint-consensus-qualification-v1.json fixes both initial_target_hex and pow_limit_hex to 7f followed by 31 ff bytes, i.e. 2^255 - 1.
- trillionnium/crates/trnm-pon-node/src/consensus.rs::required_work, lines 141–147, computes floor(2^256/(T+1)) and rejects T=0. This helper does not itself enforce the profile's pow_limit, so the stronger bound must not be claimed for arbitrary calls to it.
- consensus.rs::retarget, lines 188–212, requires a nonzero parent <= pow_limit and clamps the adjusted target to [1,pow_limit].
- The two storage owners retain or retarget a selected-parent validated ancestry: store.rs::target_from_recent around lines 4185–4207 and store/growth.rs::target_from_recent around lines 635–655. Their genesis history entries use initial_target_hex around store.rs 4134–4138 and store/growth.rs 606–610.

Under this fixed profile and its target-history invariant, T <= 2^255 - 1 implies p = (T+1)/2^256 <= 1/2. Hence m=2 and the conditional mean credit satisfies mu > 2/3. This does not transfer automatically to a different profile, an unverified ancestry, arbitrary externally supplied targets, or another ticket distribution.

For the exact finite grid N=2^256, d=T+1, 2 <= d <= N/2, the arithmetic minimum over all target integers is

    min [ floor(N/d) * d/N ] = 2(N+2)/(3N) > 2/3.

Reason: when W=2, the smallest admissible integer d is floor(N/3)+1 = (N+2)/3, since N ≡ 1 mod 3. It attains the stated value. When W>=3, the general inequality gives mu>3/4, which is larger because N>16. This minimization over integers does not assert that every such target is reachable from the actual retarget state machine.

## Conditional tail use and its limits

In the same classical conditional-Bernoulli model as the previously derived martingale argument, the lower-tail bound may take a=2/3 for this fixed target profile:

    P(S_n <= (2/3-epsilon)n) <=
        exp(-epsilon^2*n / [2*(b+epsilon/3)])

provided n is fixed, 0<epsilon<2/3, the conditional variance V_n <= n b holds almost surely, and all the previous filtration/conditional-distribution conditions hold. This is only a generated-credit statement.

An optional sharper variance cap follows if every W_i <= b and the same p_i<=1/2 invariant holds. Here W_i>=2, mu_i<=1, and

    Var(Y_i | past) = mu_i W_i - mu_i^2 <= W_i - 1 <= b - 1.

For fixed W>=2 the function mu W - mu^2 is nondecreasing on 0<=mu<=1, so its maximum there is W-1. Thus V_n <= n(b-1) can replace n b in that special case. This small constant refinement does not make a huge W_max useful and does not establish any missing budget-to-attempt bound.

In particular, the possible target-floor correction is not the resource efficiency ratio Gamma. Honest/strategic physical resource use, preprocessing, hardware, fresh opportunities, publication, delivery and acceptance remain separate obligations. No independence, timing, finality, 128-bit QROM, or network-security claim follows from these inequalities.
