# Native COST JSON qualification at 53b82cb0

The two original feature lanes completed successfully in
[run 46619122002](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46619122002),
attempt 1, on source
[`53b82cb0bf1b56b433e751fcfc8f180acd68f925`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/53b82cb0bf1b56b433e751fcfc8f180acd68f925)
and tree `c9a6b8df1b1f5a3c1c3801a96303565eca8e0fa1`.
The COST parser bytes are unchanged from d64; the follow-up corrects the runner's
shared-target executable reuse and excludes worktrees/build outputs from the
uploaded observation directory. This directory records that exact source's
results. A later evidence commit does not transfer them to a different source.

## Actual native results

| Feature | Job | Original ad2732 baseline control | Candidate complete integration target |
| --- | --- | --- | --- |
| `default` | [142543892592](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46619122002/job/142543892592) | 1 passed, 0 failed, 0 ignored, 21 filtered; exit 0 | 18 passed, 0 failed, original 8 ignored, 0 filtered |
| `arbitrary_precision` | [142543892003](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46619122002/job/142543892003) | 0 passed, 1 failed, 0 ignored, 21 filtered; expected exit 101 | 18 passed, 0 failed, original 8 ignored, 0 filtered |

The original arbitrary-precision baseline panic identifies the accepted input
`{"x":1e999}`. Its assertion condition and test inputs were unchanged; only the
panic diagnostic was instrumented. The complete baseline source was restored
and verified after the observation. This expected original failure is retained.

Both candidates enumerate the exact same **26 names**, with list SHA-256
`bb0384627096de73565823110455c9a14b4e463c44ad3fb496189c05ecd7a218`.
This differs from the original 22-name list
`a79fa2622510d6a0f00a530d80f4153ab3533a94ea58049a91ee5124089f57c8`.
Each of the four added controls actually reports `ok` in both raw stdout files:

- `strict_json_retains_original_container_and_input_bounds`
- `strict_numeric_overflow_and_framing_are_refused_at_every_depth`
- `strict_numeric_private_objects_and_strings_cannot_impersonate_costs`
- `strict_numeric_tokens_keep_their_types_with_unified_features`

These are the full `native_task_operation_v2` integration target's ordinary
test executions, not all tests in every workspace crate. The original eight
ignored tests remain ignored, with exactly their original identities. They were
not executed by this qualification:

| Original ignored test (module omitted only where repeated) | Required external input or environment |
| --- | --- |
| `circuit_evaluation::funded_bound_paired_loop_reopens_paid_native_operation` | Independently pinned loop identity, original released pair and offline Linux Python |
| `circuit_evaluation::funded_circuit_coordinated_cost_refuses_raw_timeval_before_native_charge` | Original pinned Circuit and offline Python |
| `circuit_evaluation::funded_circuit_model_mismatch_refuses_before_owned_dispatch` | Original pinned Circuit material and Python environment; local development reservation |
| `circuit_evaluation::funded_circuit_rehashed_cost_refuses_before_native_charge` | Original pinned Circuit and offline Python |
| `circuit_evaluation::funded_historical_a_replay_reopens_paid_native_operation` | Pinned public historical material and offline Python |
| `circuit_evaluation::funded_offline_circuit_evaluation_reopens_paid_native_operation` | Pinned local Hepta material, Linux user/network namespaces and offline Python |
| `circuit_evaluation::funded_plain_paired_intake_reopens_paid_native_operation` | Released paired request, local frozen weights and offline Linux Python |
| `learning_contract::supplied_learning_contract_replays_on_isolated_dev_ledger` | Caller-supplied local development replay input |

## Source, compiler and original gates

The two modes each use separate baseline and candidate target directories whose
paths include their exact source commits. Both Cargo native compiler-artifact
messages have `fresh=false`, which means the executables were rebuilt. The
original compiler JSON binds the test source path, feature set and executable
path to the retained compiled-identity records. The original lock remains
`a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`.

| Mode | Baseline executable SHA-256 | Candidate executable SHA-256 |
| --- | --- | --- |
| `default` | `06ab5a1b1e7504dc5f2e3ea2e1c4dd9540f14904a54b4bd20480a43ceb906707` | `98cb928eae44d17f9d69bcfb65e35bc6dfee54bf77bdbca87e4852fd95423598` |
| `arbitrary_precision` | `cd0a1f062aa687672c03fb83857acd5b6971854d4a5aba67e1d38aef7dc98c83` | `730730bd271306c89782fef1e1acab3a5bf8d2fbca22db215bd5c3d581285702` |

The candidate guard SHA-256 is
`e878cb17c783563e23c1838bdba1a76a2d63ec02f65748a4390ae4f33ff371a6`
in both modes. The original Rust 1.95 workflow, workspace formatting, all 18
negative/current-source controls, embedded inventory, repository/link check and
CI contract completed successfully. The arbitrary-precision lane also passed
the original strict Clippy command for the entire workspace, all targets and
all features. Clippy compilation is not a claim that every workspace test ran.

Each candidate's source-before and source-after records verify all **42,522
tracked entries and 4,036,327,921 bytes** against the stated commit and tree.
The baseline records separately verify and restore ad2732 and tree
`8039b13098f3ae31446b95df487b328d466d63f1`. These are actual hosted full-checkout
records. The earlier sparse local preparation did not supply this full-byte gate.

The archives retain runtime executable digests and compiler records, **not the
executable bytes themselves**. No independent executable-archive custody or
compiler authentication claim is made.

## Complete retained artifacts and independent readback

| Original provider ZIP | Artifact ID | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| [default ZIP](original/owned-cost-json-default-53b82cb0.zip) | 15471049382 | 46,085 | `b8eb876e9dae58cdbae57e93ba9fe9128855701ee299ded3ce40264092e8bc9b` |
| [arbitrary-precision ZIP](original/owned-cost-json-arbitrary-precision-53b82cb0.zip) | 15473705613 | 48,537 | `c222171de7ae870f6ed05b0b4a0bb0d1623a952ac2cee85dc457e728e358d19f` |

Both complete ZIPs were downloaded and matched their provider size and digest.
All 67 default and 68 arbitrary-precision members were read, checked by ZIP CRC,
and individually inventoried by SHA-256. The complete decoded job logs are also
retained without text edits:

- [default job log](original/job-142543892592.log): 62,614 UTF-8 bytes,
  SHA-256 `d9436a7401c63fc63981129aa076a265323fbc5343d07f19b663045f47c966fb`.
- [arbitrary-precision job log](original/job-142543892003.log): 80,537 UTF-8 bytes,
  SHA-256 `781db96ff51dca314d8dc6a90c2f3aa0372a7050912b9807e720df0b955f981b`.

[PROVIDER_TERMINAL.json](original/PROVIDER_TERMINAL.json) preserves the actual
run, jobs and artifact metadata. [READBACK.json](READBACK.json) binds the source
records, exact test lists, four actual new successes, original ignored names,
compiler identities, every archive member and all 13 native command records per
mode to their matching entries in the complete job logs.

The independent [reader](read_qualification.py) performs no native or model
execution. Its actual [readback](readback.log) passed for both complete artifacts.
From this repository it can be reproduced with:

```sh
python3 -B evidence/owned-cost-json-feature-20261201-fadf/qualified-53b/read_qualification.py --source-repo . --out /tmp/cost-53b-readback.json
```

The output is create-only. This re-reads already retained unit evidence; it does
not start a workflow or rerun the native integration target.

## Scope that remains open

The [first failed qualification](../first-native/README.md), its two complete
decoded logs and the proven stale 22-name executable roster remain unchanged.
Its approximately 2.386 GB provider ZIPs were not recovered and remain outside
the prior artifact reader's 512 MiB limit. The smaller new archives do not
retroactively supply custody of those unread old members.

This result qualifies the COST JSON guard and its narrow runner on the stated
candidate. It is not current-main integration, the eight ignored external-input
tests, authenticated physical or GPU costs, final consumer use, beneficial model
learning, useful-work reward authorization, the original 4-second pressure
gate, or production acceptance. `paid_execution_qualified` and
`production_activation` remain `false`. No pressure or scheduling work was
resumed, and no production service or consensus authority was changed.
