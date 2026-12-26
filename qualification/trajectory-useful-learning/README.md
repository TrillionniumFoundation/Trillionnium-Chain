# Trajectory learning — current-compatible research source only

This directory retains the **ordinary source and test slice** of original Chain
`feature/chain-trace-useful-learning-20261214` commit
`f1c354e86cd016b27ef607189ad21142ce8a0ef1`. The merge keeps that original source
in its ancestry. At the original ancestry merge, the fourteen Python
source/test files and one legacy transport source fixture were byte-exact to
that original tree. The separately qualified successor below changes only
the exposure-set computation in `useful_learning_gate.py`; all other selected
original source/fixture bytes are unchanged. This is a reproducible research
component, **not** an active Chain learner or an owner-authority grant.

The reference implements bounded paired-episode statistical transitions and an
optional immutable object representation using the existing native checkpoint
CAS. The existing owner must establish actual disclosure, model execution,
independence, measurement authenticity, acceptance, selection, installation and
withdrawal separately. Synthetic G4 facts/meters exercise binding and native
checkpoint transitions, not actual Hepta model training, fitting or deployment.
There is no second mutable HEAD, new reward/payment authority, model registry,
consensus-work admission or production activation.

## Actual current-source check

The original source slice was independently executed on Pocket4, Linux
x86_64, Rust 1.95, using current Chain workspace source (base
`6b9de63e890dee32e15f284adfe3bd02fa6da7b0`, exact current
`trillionnium` tree `89c741596ee60b756f1c65fc5a8cdb2fbd5f4754`,
workspace lock `9667aa9eb8b35cab0a810675b18e46efaef24028`), not a mock CAS.

- Current native checkpoint-store all-target/all-feature optimized locked
  tests: **77 passed**, 0 failed/ignored/filtered.
- Original ordinary research controls: **90 passed**, 0 failed/skipped
  (52 pure/local controls, 38 actual native CAS owner/close/shared-history/G4
  synthetic fact controls). Runtime 11.177 seconds; physical durable job
  `1a2b054e546-d253-2b9d4` exit 0.
- Current native package rustfmt and strict all-target/all-feature Clippy pass.
- Current real checkpoint executable SHA-256:
  `57492d94ed8ceea17d24d6ac5aaca9e2a86158be7eaf1cf855df718a29bbdd28`.
- Native test log SHA-256:
  `0b2eca2f42dc411b3d7f0150259051113271678ea104355dcdd3e5b54a91411f`.
- Original 90-control log SHA-256:
  `eb156c311d69e295c16d8430840ceaf5344da6cd886c4f088a5f886590eba56a`.
- Strict Clippy log SHA-256:
  `ede5ef28e30444131356ca550c63318926d62e5b72f6b1a96703389f8188f019`.

This actually reruns the original ordinary controls against the current native
component. It does not use an old 90-control outcome as evidence of a new run.
The one retained `durable_owner_evidence/run_002/checkpoint_transport.py.source`
file is source-only, fixed SHA-256
`54f79e2cf54d424b914dacc81fc08dcd02dc0235930a3fb24ee1d14701bdeb02`;
the original tests execute its pure V1 transport definitions to establish
refusal by the V2 profile. No V1 ledger is migrated or reinitialized.

## Reviewed ordinary research successor

Original Cell-utility branch tip `81e71b4ab99606a5aff45c1aeb971f53c381f94d`
is preserved by a separate normal ancestry merge. The one active learning
source change hoists the unchanged union of exposed, training and calibration
roots outside the challenge group loop:
`useful_learning_gate.py` original Git blob
`874493d788e764ee424b13b06ae39f28b0d3598a` →
`ebce7b5e4cd81be01aae27430dae160630812974`.
No exposure identity, set membership, budget, refusal or authority rule changes.

- Latest exact pure exposure/budget gate 22/22, 0 failed/skipped:
  SHA-256 `2eb87003a21dcfc61735b90351166df82417293bc6eaa87e96adf7530b862212`.
- Whole original 90 research tests rerun with **only** that source change and
  the same exact current native checkpoint executable above: **90/90**,
  0 failed/skipped, 18.615 seconds, Pocket4 durable job
  `1a2b060941d-d253-2bb55` exit 0 (one CPU quota, 1 GiB memory, no swap).
  SHA-256 `06ec034944eec5c357a8cf6de6bfdb4927fdba3f26f9abd1f8ba7377150dd87d`.

The same successor retains the original source/test/doc of the independent
[selected-coalition attribution research](../../formal/pon-nakamoto-v1/ADOPTED_ATTRIBUTION.md).
Its current exact formal source/schema dependencies match the donor and all
94 original selected attribution, model attribution, service settlement and
reward-budget **synthetic research** controls passed independently
(SHA-256 `51385ed3b9586c6dc6360f07a4b124e7fbf6fcb179fa2d95bebed82cec6f3e5b`).
The signed marginal values and dimensionless diagnostics do not establish actual
adoption, authority, payment or production qualification. The historical
panel descriptions and unqualified source inputs referenced by the original
research note remain in their original ancestry; they are not active data here.

No additional historical proof/model artifacts, research result packages,
branch-specific hosted workflow, private raw data or HIA material are activated
by this successor.

## Reproduce in a disposable checkout

```sh
cargo +1.95.0 test --release --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-checkpoint-store --all-targets --all-features
cargo +1.95.0 build --release --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-checkpoint-store --bin trnm-external-node-checkpoint-v2
export TRNM_CHECKPOINT_BIN="$(pwd)/trillionnium/target/release/trnm-external-node-checkpoint-v2"
cd qualification/trajectory-useful-learning
python3 -B -m unittest -v test_useful_learning_gate test_checkpoint_transport \
  test_checkpoint_owner test_checkpoint_completion test_checkpoint_shared_history \
  test_hepta_g4_trial_bridge test_hepta_g4_trial_native_owner
```

Use the exact real current executable; the native tests fail rather than skip
when it is absent. The tests use disposable fixtures, not actual production
owner state or private source trajectories.

The original historical qualification packages, reports, raw observations,
saved native wire data and HIA-specific source/artifacts remain historical
ancestry only. They are not part of this active research source slice; no old
proof, installation, ownership or execution authority is rebound to a new
source identity. The original research TTL fixture diagnosis remains a
separate ordinary discovery-test qualification concern, not a claim of these
90 checkpoint/learning controls.
