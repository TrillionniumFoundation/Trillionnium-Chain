# V47 recovery digest entries

The two HIA entries retain the existing V3 recovery context and checkpoint
domains and stored representation. `trnm_g47_recovery_context` hashes the
100-byte Borsh configuration and 32-byte journal identity. The checkpoint entry
adds one to the supplied event count, rejects `u64::MAX`, and hashes the context,
big-endian sequence and event root. The Rust boundary only transports typed
bytes and errors; the independently callable original Rust functions remain
available for comparison.

`native-abi.json` binds both roles, their complete source composition, exact
Core identities, function inventories and fixed buffer contracts. The producer
checks all JSON types, fields and component order. The existing
`test_source_integrity.py` exercises 817 rejected invocations without compiling
or running a modified native program.

## Native behavior

Run `qualify.py` with a fresh external output directory and the pinned E3
compiler. Both Direct and Selfhost are emitted and executed against independent
Python `hashlib` results. The driver checks each input bit, sequence byte-order
boundaries, overflow, exact request length, short buffers and untouched tails.
It reports original Rust execution as false; the real Rust consumer comparison
must run separately.

## Actual Cargo consumer readback

After compiling and executing a consumer with
`hia-generation-checked-bulk-fold-native`, use its actual executable and the
`OUT_DIR` printed by Cargo for `trnm-generation-prepare-boundary`. That directory
contains `recovery-context-v47` and `recovery-checkpoint-v47`. Preserve the exact
consumer hash with the execution record, then invoke:

```sh
python3 -B hia/platform/generation_recovery_digests_v47/readback.py \
  --cargo-out-dir /absolute/cargo/build/trnm-generation-prepare-boundary-hash/out \
  --consumer /absolute/cargo/debug/deps/actual-consumer-executable \
  --output /absolute/fresh-v47-readback \
  --backend direct
```

Set `HIA_TOOLCHAIN_ROOT` to the clean revision in `hia/toolchain.lock.json`.
For Selfhost, select `--backend selfhost` and supply `--compiler` and
`--compiler-sha256` for that backend's actual pinned compiler. An ambient backend
selector must agree with the explicit selection. The output must be fresh and
outside both the repository and the actual Cargo artifact directory.
For a byte-identical retained copy of a Cargo artifact directory, pass the copy
as `--cargo-out-dir` and its original absolute producer location separately as
`--recorded-cargo-out-dir`. This compares the original receipt paths without
rewriting its bytes or accessing the former location. The caller retains the
copy's identity with its build record; object and archive bytes are still
independently reproduced in full.

The reader independently emits both source/Core programs again, compares the
complete producer receipts with only output paths relocated, and checks the
raw objects, normalized objects and deterministic archives byte for byte. It
parses each archive's member roster and symbol index. It then inspects the
unstripped x86-64 PIE consumer and binds both complete object text sections and
every admitted relocation to the consumer's actual function and libc targets.
Additional V47 symbols, missing entries, changed code or retargeted calls fail.
A shared compatibility library cannot stand in for the consumer executable.

Every successful pair readback also executes 22 rejection controls over copies
of the observed data: missing source identity, altered Core, changed Boolean
type, rewritten raw-object hash, changed normalized code, changed/extra/truncated
archive members, and changed final code, entry addresses and relocation targets.
When a Selfhost object resolves all calls during emission and has no link-time
relocations, its static call displacements are compared with the entire text;
the third ELF control changes the text tail instead of inventing a relocation.
The controls never execute the altered objects or images, and never overwrite
the actual Cargo outputs. `result.json` retains the observations, complete
identities, independent emission, rejection reasons and any failure.

The reader reports `consumer_executed_by_this_reader: false` and
`rust_rebuilt: false`. Its ELF hash must match the executable in the caller's
actual Rust test record. Full M12 execution, all current consumer contexts and
whole-chain release remain separate acceptance requirements.
