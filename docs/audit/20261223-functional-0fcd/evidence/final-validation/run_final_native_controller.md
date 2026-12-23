# Final Native controller — preparation only

`run_final_native_controller.py` is ready for invocation after fresh emission, installation of the four generated publication files, and a code commit. Preparation ran Python syntax compilation only. It did not run either qualifier, Cargo, a Native test, or lint.

## Invocation

```text
python3 run_final_native_controller.py ROOT OUT FINAL_SOURCE_MANIFEST SETTINGS_JSON
```

`OUT` must be a fresh, canonical directory outside `ROOT`. All new controller outputs and both qualification output directories remain under `OUT`. The explicit external Cargo cache is `cargo_target_root`; the previously completed emission is read from `emission_dir`.

The source manifest must have `files: [{"path": "...", "sha256": "...", ...}]`. It must include the eight current HIA source changes and all four newly emitted manifest/binding files. Optional `bytes` values are also checked. The number of manifest entries is recorded; 23 is expected for the present source pack, without making unrelated future entries silently acceptable substitutes for the required twelve paths.

Settings must contain exactly these seven keys, all using actual canonical absolute paths:

```json
{
  "home": "ACTUAL_ABSOLUTE_HOME",
  "cargo_home": "ACTUAL_ABSOLUTE_CARGO_HOME",
  "rust_bin": "ACTUAL_ABSOLUTE_RUST_TOOLCHAIN_BIN",
  "hia_compiler": "ACTUAL_ABSOLUTE_HIA_COMPILER",
  "hia_toolchain_root": "ACTUAL_ABSOLUTE_HIA_TOOLCHAIN_ROOT",
  "emission_dir": "ACTUAL_ABSOLUTE_COMPLETED_DIRECTORY_SYNC_EMISSION",
  "cargo_target_root": "ACTUAL_ABSOLUTE_DEDICATED_CARGO_TARGET_ROOT"
}
```

Only the first five keys are passed to the unchanged frozen `qualification_common.environment`. Its existing Rust, debug, incremental, offline, and native-profile settings remain intact.

## Eighteen controller stages

| Stages | Work |
| --- | --- |
| 1 | Project preflight |
| 2–3 | Full workspace formatting check; locked offline no-deps metadata, exactly 29 members |
| 4 | Current standalone `qualify.py`: 8 Rust tests, 14 current source controls, 2 exact historical source tests; original pure checks also retained |
| 5 | Original-scope `qualify_node.py`: six final ELF artifacts across default/selected, five original initialization methods per profile, original strict Clippy, eight CLI invocations |
| 6–11 | Six direct invocations of the default mode's actual captured unit/integration ELF: 15 + 1 + 1 + 1 + 1 + 2 methods |
| 12–17 | The identical 21-method selection on the selected mode's actual captured ELF |
| 18 | Broader default `cargo clippy --locked --offline -p trnm-pon-node --lib --tests -- -D warnings`, using the original default/clippy Cargo namespace |

Stage 5 keeps the original ignored-child roster and parent-driven child execution unchanged. The twelve added ELF invocations require their exact method names and exact successful counts, with zero failures, ignores, or measured tests. They do not invoke Cargo. The two original qualifiers keep their own internal budgets; the controller adds no aggregate timeout around them. Added ELF invocations use the original qualifier's 300-second per-invocation test allowance.

## Input and artifact binding

Before stage 1, the controller captures all 2,220 embedded inputs, changed manifest sources, eight HIA files, ten pinned historical inputs, both machine-code hex files, four generated publications, Cargo inputs, and the original binary fixtures. Every captured repository file must equal its committed stage-0 Git blob. Tracked working state must be clean. The two hex files must also retain their exact original Git blobs from `8089632b9307882fdade69e20d951bcdcf6d3d15`.

Each stage checks source bytes, HEAD, semantic index contents, final manifest, settings, controller, and emission artifacts before and afterward. Stage 5's genuine `result.json` supplies all six ELF paths and identities. Both the captured ELF and its Cargo counterpart are checked before and after every subsequent stage, including the broader lint. Rust/HIA compiler and tooling bytes are captured before execution and rechecked at completion.

The controller preserves each command's raw stdout, stderr, command JSON, and independent stage result. It stops at the first failed stage, writes a failure summary, and retains all earlier successes and failed observations. Nested qualifier outputs remain in their original layouts. `summary.json` never promotes this bounded evidence into whole-chain qualification or production activation.
