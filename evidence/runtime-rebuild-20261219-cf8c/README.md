## Why

The original executor qualification entry point used the maintained workspace even though its six retained source pins describe an older Rust tree. Changes to the current lock therefore blocked reproducible preparation of the original input. Compiler selection and the build working directory also needed an explicit recorded identity.

## What

- Reconstruct the complete fixed historical Rust tree from existing Git objects and verify its complete file roster and every blob. Preserve all six historical pins and reject missing or modified original inputs.
- Bind the original build to installed Rust 1.95.0, absolute tools, its frozen workspace, explicit dev profile and a configuration-free Cargo context. Keep NativeModule compilation on its separate receipt. Add the explicit toolchain installation to the native-executor workflow.
- Add a normal Node lifecycle observer for one existing fixed packet: mandatory admission, M06 application, durable commit and activation, duplicate idempotence, and close/reopen readback. Record distinct timings and counters without deriving network TPS.
- Append bounded observations to the sole development plan and update only that plan's current corpus pin. Preserve the other 3,755 pins and all historical sections and qualifications.

## Evidence

- Actual ai395 source reconstruction: 1,715 files, 29,557,310 bytes; source/interface controls 24/24.
- Final source/link/toolchain controls: 33/33, zero skips, 0.313 seconds.
- Original workspace: 28 declared packages; executor and adapter compiled/linked in 14.516 seconds with the fixed toolchain. Both library profiles were dev opt-level 0, debuginfo 2, assertions/checks enabled. **Original adapter and qualification corpus were not executed.**
- Final ordinary Node observation: one admitted/activated block, one logical transaction, one M06 AfterApply, one duplicate with no new credit, generation 0 to 1 and identical retained packet/working state after reopen. The continuous first-request-through-commit-and-readback interval was 159.266901 ms. This was one fixed single-host development sample, using dev opt-level 0 and debuginfo 0.
- Final durable job `1a291919a78-774e-af65`: exit 0, complete and durable output. Raw commands, Cargo JSON and Node NDJSON are retained in the evidence archive. Previous failures and the fenced unknown launch retain their original identities.

## HOLD / remaining scope

This does not establish whole CI acceptance, HIA original equivalence, network TPS, multi-node consensus, production activation, or a combined latest HIA candidate. The original executor was compiled only. The maintained base remains separate from HIA tip `1b16fb6d7b5b7d80ddbf0781bdf625ee925980a7`. The workflow change was reviewed as source but not executed here. No cryptographic strength, work-hardness, quantum or attack evaluation was performed.
