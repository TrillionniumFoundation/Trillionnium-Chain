# Ordinary Cargo profile for AArch64 Node initialization

The `hia-node-init-io-native` feature accepts an explicit `TRNM_NODE_INIT_IO_PROFILE=aarch64-direct` selection on a native `aarch64-unknown-linux-gnu` host and target. It connects the existing I/O, cleanup, directory synchronization, pathname, guard, marker and schema interfaces through the public `trnm-sqlite-io-boundary` crate.

```sh
TRNM_NODE_INIT_IO_PROFILE=aarch64-direct cargo run --locked --offline \
  -p trnm-sqlite-io-boundary --features hia-node-init-io-native \
  --example node_init_roundtrip
```

Run the command from the `trillionnium` workspace with its locked dependencies available. The example creates its own temporary directory, encodes and writes an owner marker, validates observed metadata and marker contents, compares schema observations, synchronizes the directory, and removes the marker through the selected interfaces.

## Selection and binding

The build loads three independently generated archives: six I/O and cleanup objects, eight pure-validator objects and three directory-sync objects. Their combined executable text is 136,208 bytes with 335 CALL26 relocations. Each archive retains its original HIA program bytes and its reviewed target ABI and syscall transport.

Before linking, the loader checks the explicit native host, target, endianness, word size, profile names, object counts, complete sorted source rosters, source lengths, permissions and SHA-256 digests. It validates all manifest and archive bytes, then stages content-addressed archives in Cargo's output directory. It repeats source and metadata checks after staging and refuses differing existing output archives.

The seven AArch64 Rust interfaces are selected by a build-script cfg after successful validation. The existing `selfhost` profile continues to select the original x86_64 interfaces and archives. An absent feature and absent profile leave both native routes disabled; a missing feature, missing profile, unknown profile or incompatible target fails selection.

The I/O producer binds this loader, the shared module dispatch, this profile description and the ordinary example. Its generated metadata must be regenerated when those inputs change. The separate validator and directory-sync source rosters are also checked against the actual repository before their archived objects are admitted.

## Qualification scope

This profile composes seven initialization modules in an ordinary Cargo build. The direct AArch64 compiler route does not claim compiler self-hosting. Full Node process qualification, remaining Worker components and chain-wide migration gates retain their own original requirements. Qualification artifacts record the actual commands and loaded images separately from this source contract.
