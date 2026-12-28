# Native pen replay on Linux

This opt-in diagnostic extends the private projection described in [README.md](README.md). It needs the same two pinned workspaces, local donor Git objects, 144-package integration lock and the learning-artifact **candidate** for durable withdrawal. The default integration manifest and the original two-weight tests stay unchanged.

Run the README setup through creation of the clean Chain archive, **skip** the two commands that run stage.py and copy its output, and finish the Hepta and owner archives. Use the clean Chain tree before applying any projection. Supply absolute paths to the reviewed native Rust loader, three model files and the fixed eight-example file. Set the four digest variables from a separately reviewed input record. They are lowercase SHA-256 hex. The example uses the shell variables from the README.

```sh
set -eu
umask 077
cd "$here"
bash scripts/project-preflight.sh
loader="$hepta/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs"
python3 -B tools/diagnostics/selected_outputs/native_pen.py "$chain" "$here" "$loader" "$root/native"
cp -R "$root/native/." "$chain/"
cd "$chain"
: "${PEN_MODEL:?}" "${PEN_CHILD:?}" "${PEN_LARGE:?}" "${PEN_EXAMPLES:?}"
: "${PEN_MODEL_SHA256:?}" "${PEN_CHILD_SHA256:?}" "${PEN_LARGE_SHA256:?}" "${PEN_EXAMPLES_SHA256:?}"
export PEN_MODEL PEN_CHILD PEN_LARGE PEN_EXAMPLES
export PEN_MODEL_SHA256 PEN_CHILD_SHA256 PEN_LARGE_SHA256 PEN_EXAMPLES_SHA256
manifest=integrations/hepta-selected-cell-current-source-v1/Cargo.toml
cargo +1.96.0 test --manifest-path "$manifest" --offline --locked --test native_pen -- pen_phase_native_on_ten_received_members --exact --nocapture --test-threads=1
cargo +1.96.0 clippy --manifest-path "$manifest" --offline --locked --test native_pen --no-deps -- -D warnings
```

The staging tool checks the loader, regenerates the 264-entry inputs, adds a separate target in the disposable tree and reports the identity of all 268 entries. The staging folder, copied loader and build artifacts must stay private. The model files are read at run time. There is no bundled loader, sample data, weight file, training command or automatic download.

## Input and operation contracts

All three models are HCSNPD01 files of 10,664 bytes. They have the same first 8,704 bytes and three distinct 1,960-byte readouts. PEN_MODEL is the parent. PEN_CHILD and PEN_LARGE are two independently supplied variants of that parent. PEN_EXAMPLES is the 500-byte HCPRAW01 eight-row fixture. This check compares the recovered outputs with direct loading on the same host. It does not score task quality.

The receiver opens a single local store again for every release. Each release is a new development registry generation, even for the last reuse of parent content. The model and environment descriptors are verified together. The two F32 tensors use a fixed header and shape. Each of the ten members has one chunk. Every needed member uses a loopback listener. There is no public peer discovery.

| Operation | Content | New member downloads | Content bytes |
| --- | --- | ---: | ---: |
| 1 | Parent | 10 | 10,919 |
| 2 | First readout | 1 | 2,032 |
| 3 | Second readout | 1 | 2,032 |
| 12 | Same second readout in an independent empty store | 10 | 10,919 |
| 4 | Republish parent | 0 | 0 |

Check for one passed test, five PEN_WIRE and five PEN_REPLAY records, and one REVOCATION record with count 4 and generation 5. A download count of zero still involves registry and verification work. Application tx and rx exclude lower-layer overhead. For each replay, bare hashes eight concatenated records of a class byte, little-endian spike count (u16) and ten little-endian binary32 scores. The independent read must match operation 3. Operation 4 must match operation 1.

All four artifact IDs share the same dataset. The final step reuses the original authorized withdrawal and restart checks against the persisted records. This verifies local status readback. It does not erase cached files, supervise running inference, prove distributed availability or grant production authority.
