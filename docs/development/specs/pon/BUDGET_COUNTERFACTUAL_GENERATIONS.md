# Budget component counterfactual generations and source identities

This is an ordinary, nondeployment component-control continuation, not a service
campaign, throughput measurement, full-chain acceptance, or production activation.
It preserves the separation introduced in the original
[2026-11-29 dual-generation source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/88d8c306c6edff9a843850113d617b879e02f219).
The original observations (including failures), old source map, and nondeployable
counterfactual production snapshots remain bound to their original Git ancestry.
Their raw artifacts are not reproduced in this continuation.

## Three distinct controls

- **Historical V2:** `pon-budget-controls.yml` keeps the three original negative
  subjects `89fb2269b0dd306fbd32c36f464842c3d7daee2b`,
  `84e68b4f7a9b2f48f9c47ed05c9a44229d186e30`, and
  `ae657e262278ae4a058220f66a6a0495721eb9ad`. The exact historical comparison
  driver is `5c9f04b048f05d2fb913c4c2a00d0049e752e481` (tree
  `fabf47e992da991dc9534d3c68d5d730c6bc20db`), not the latest event head.
- **Frozen 2026-11-29 V3:** `pon-budget-counterfactuals-v3.yml` is manual-only.
  It invokes the exact original V3 driver `88d8c306c6edff9a843850113d617b879e02f219`
  (tree `bb0ac632a5bf188ef03d9d62547dd4c300db8770`) with three explicit
  nondeployable subjects: budget `5a3543fdb332f0c5d6c54f58968ab1227ca4fb24`
  (tree `8aaedd754add07c6c10668cbac0a4c16f0925315`), pool
  `a6125015af22c43b0883e07783889cf119c35803` (tree
  `619160c1d6f320532fe641c574d295dee3fc2d10`), and scan
  `dfeb13521a88ba6d01794e2a96360c66450c6e46` (tree
  `5e22043264cf22e9b6dac0744e683f9d41d3fd58`). The manual workflow refuses
  any different driver, mode or subject before checkout and records the real
  workflow event head, workflow SHA, comparison driver and subject separately.
- **Current fixed:** the original fourth V2 lane continues to use the actual
  event head for both driver and independent subject. Its strengthened current
  legacy reader, 21 component controls and 10 integration controls remain
  separate from archived V2 or V3 negative results. The additive current
  Python control checks are not a substitute for that native lane.

The original V3 snapshots reintroduced production faults solely to exercise
counterfactual detectors. These subjects must never be integrated as production
code. This continuation changes no Rust implementation, fault snapshot or native
qualification receipt. Native or hosted runs still require the actual separately
identified runner, source, binary, inputs, outputs and terminal status.

## Why the frozen subjects cannot follow the latest event head

The source-only audit at current base
`696d1bb5cf60fad2ae66951587a3a9849ec6c214` compared the exact common-build and
assigned test blobs of all six subjects against their independently frozen
drivers. All 32 pairs match their original drivers (16 per generation). Against
that current base, 10 of the V2 pairs and six of the V3 pairs differ: the
historical V2 graph differs at the workspace manifest, lockfile and node
manifest, and its History group also differs at the History test source. For
all three frozen V3 subjects the current workspace manifest and lockfile are
not the frozen inputs. These 16 differences are source observations, not runs.
The original reader's `IDENTICAL_GROUP_TESTS_LOCK_AND_PROFILE_REQUIRED` gate
is unchanged. No lockfile, fixture, release profile or tested source has been
substituted to make a stale comparison pass.

## Reader-only reproduction

The original V3 runner remains byte-identical at
`scripts/ci/run_pon_budget_counterfactuals_v3.py`. The exact old test module and
two original workflow source files are retained as explicit source fixtures at
`scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8`; they are not
active GitHub workflows and their old action pins are not current policy.

On current source, execute:

```sh
python3 -B scripts/ci/test_pon_budget_controls.py -v
python3 -B scripts/ci/test_pon_budget_counterfactuals_v3.py -v
```

The current test wrapper runs all 14 original V3 methods: 13 reader tests against
the same original reader and compatible current legacy helpers, and the original
workflow-literal test against its exact historical source fixtures. Five further
current controls check the frozen source fixtures, the historical/current-fixed
V2 split, the current manual workflow, its actual dispatch shell refusals and
its original reader's input-equality refusal before any build. The input-refusal
unit test explicitly supplies synthetic local files and Git/preflight test
doubles; it makes no claim about native execution. The original 14-method
suite can separately be reproduced unchanged in the original pinned driver.
These reader controls do not execute GitHub Actions or any native subject.
