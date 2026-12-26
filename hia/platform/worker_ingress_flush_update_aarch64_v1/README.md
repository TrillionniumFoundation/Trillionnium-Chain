# Linux AArch64 ingress flush update

This module builds the original pure ingress update HIA program as a one-member static archive. The public symbol is `trnm_worker_ingress_flush_update_hia_v1`. It uses the existing synchronous six-word pointer/length ABI: immutable request bytes, mutable response bytes, and mutable work bytes, each with its actual slice length. The result is the original Core status, or an explicit nonzero entry guard status. The caller owns all three regions for the duration of the call.

The complete original HIA source, generated authoring receipt, Core program, and all nonentry machine code remain bound to their original identities. The explicit ARM authoring view replaces only the old x64 compiler-admission call; it leaves that original source and contract unchanged. Build and validation require the separately locked ARM compiler path.

`borrowed_operations.py` emits both update and encoder objects. Only the update object enters `ingress-update.a`; the encoder is a qualification dependency for the original update-to-JSON comparisons. `build.py` independently re-emits both objects, compares their complete receipts under the recorded output-path projection, localizes the update's internal exports, and creates a deterministic archive. Its two callable shared images are qualification artifacts.

Every object instruction and relocation is checked against the final linked image. The unchanged shared validator checks the entire instruction range and each PLT entry against a unique, file-backed, read/execute PT_LOAD. Consumers are ordinary Linux AArch64 PIE executables with libc, a non-executable stack, eager linking, and RELRO. No Python or HIA compiler is required by the production callable.

The source-owned build is invoked as a Python module with explicit `--compiler`, `--emission`, and fresh external `--output` paths. An emission result is not a semantic qualification result.

For Cargo, `cargo.py` repeats the complete original package build and emits the archive encoding, full source manifest, and typed binding. The explicit `TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE=aarch64-direct` selection requires a native little-endian 64-bit Linux AArch64 host and target and the Worker's `worker-task-state-candidate` feature. The loader checks every bound source and archive byte before staging, then checks the entire source interval again. Default and `selfhost` selection retain their original routes.

The Rust consumer inspector compares its complete runtime library table to a separately authenticated, same-source default Rust Cargo image. All original text, relocation, unique RX mapping, stack, RELRO, and eager-linking checks remain in force. The original C consumer inspector retains its libc-only contract. The production archive still contains only the pure update; it does not implement flush transport or journal ownership, and this module alone does not qualify a complete Worker.
