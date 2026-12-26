# Retained historical budget-control reader v4

This versioned source-only fixture preserves the exact original v4 reader,
test, workflow and required offline source fixtures from [f0d83857515d28cfb158426523d47f4753d8b8ea](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/f0d83857515d28cfb158426523d47f4753d8b8ea).
The workflow is inert evidence under this directory, not an active GitHub
Actions workflow. Original controlled subject identities and exact source
modes, Git blob IDs, SHA-256 digests and byte lengths are retained in
[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json).

The later v4 reader distinguishes the controlled **post-COMMIT** refusal
from the earlier historical pre-COMMIT refusal. It requires the exact
current-native-completion test transcript, two original packet identities,
actual refusal at the original assertion and an entirely unstarted successor.
A failed or missing arbitrary native outcome is never a passing negative
control. Its fixed and controlled subjects belong to their original driver
graph and are not current ordinary-source qualification.

To repeat only the deterministic reader/runner controls from this retained
source fixture (no Cargo build, no native subject run, no deployed workflow):

```sh
python -B source-tree/scripts/ci/test_pon_budget_controls.py
```

The exact retained fixture passed 46 local controls. The original native
receipts remain in their original history; the native controlled subjects
were not rerun, and this fixture does not assert that the current ordinary
source or its required budget gate passed. No pressure-window, throughput,
service, production, or current authority claim changes. The original
required current workflow and source remain unchanged.
