# Node ingress CI context correction

The four mandatory Node ingress jobs now initialize their receipt directory in the runner-executed preparation script, then export that exact path through `GITHUB_ENV` for subsequent bootstrap and qualification steps.

Commit `c2260ab754cea9962b038374e755f89e5f7f308e` placed `runner.temp` in each job's `env` mapping. GitHub's [context availability reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability) does not admit `runner` there. The public API reported two immediate workflow failures with zero jobs: [48036055671](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/48036055671) and [48036074397](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/48036074397). No original platform validation annotation was available; this diagnosis is based on the exact source and the documented context rule.

The correction preserves all four mandatory producer/consumer jobs, original 20-minute limits, source checks, exact source/run/attempt artifact lineage, and unconditional failure evidence. The shared source-binding helper writes its explicit observation path and does not consume the moved variable. The preparation script exports it before the bootstrap and qualifier run.

## Actual validation

The focused suite executes 16 tests, preserving all previous 15 methods. Its new regression checks four unavailable contexts in each of the four job environments, and the exact original invalid workflow is refused. The full selected source/integrity suite executes 145 tests, preserving the preceding 144 methods. Locked offline Cargo metadata, full workspace/all-target/all-feature strict Clippy, formatting, and the same six original package library suites pass: 814 passed, zero failed, and 12 pre-existing ignored tests.

The original Rust subtree and Cargo lockfile remain exactly those of `c2260ab`. The [Node runtime qualification](../node-ingress-integration-20261208/report.json) remains the immutable evidence for that prior source. This CI correction does not re-label those observations as a new hosted run. Hosted admission and execution of the correction must be read from its own commit's actual runs.

## Evidence

[report.json](report.json) records exact source identities and gate results. [members.json](members.json) indexes every file in [raw.tar.xz](raw.tar.xz), including the original invalid workflow, real regression/Cargo streams, source manifests, process results, API observations, and exact launch scripts. Every archive member was read back and hashed after packaging.

The whole-chain scope remains 26 original packages, zero retired packages, nine open gates, and production activation false.
