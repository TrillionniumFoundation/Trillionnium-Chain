# Native pen replay on Linux

This opt-in diagnostic extends the private projection described in [README.md](README.md). It needs the same two pinned workspaces, local donor Git objects, 144-package integration lock and the learning-artifact **candidate** for durable withdrawal. The default integration manifest and the original two-weight tests stay unchanged.

Run the README setup through creation of the clean Chain archive, **skip** the two commands that run stage.py and copy its output, and finish the Hepta and owner archives. Use the clean Chain tree before applying any projection. Supply absolute paths to the reviewed native Rust loader, the local calibration sources, three model files and the fixed eight-example file. Set the four digest variables from a separately reviewed input record. They are lowercase SHA-256 hex. The example uses the shell variables from the README.

```sh
set -eu
umask 077
cd "$here"
bash scripts/project-preflight.sh
loader="$hepta/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs"
calibration="${PEN_POLICY_SOURCE:?path to the reviewed calibration folder}"
python3 -B tools/diagnostics/selected_outputs/native_pen.py "$chain" "$here" "$loader" "$calibration" "$root/native"
cp -R "$root/native/." "$chain/"
cd "$chain"
: "${PEN_MODEL:?}" "${PEN_CHILD:?}" "${PEN_LARGE:?}" "${PEN_EXAMPLES:?}"
: "${PEN_MODEL_SHA256:?}" "${PEN_CHILD_SHA256:?}" "${PEN_LARGE_SHA256:?}" "${PEN_EXAMPLES_SHA256:?}"
export PEN_MODEL PEN_CHILD PEN_LARGE PEN_EXAMPLES
export PEN_MODEL_SHA256 PEN_CHILD_SHA256 PEN_LARGE_SHA256 PEN_EXAMPLES_SHA256
manifest=integrations/hepta-selected-cell-current-source-v1/Cargo.toml
cargo +1.96.0 test --manifest-path "$manifest" --offline --locked --test native_pen -- pen_phase_calibrated_on_eleven_received_members --exact --nocapture --test-threads=1
cargo +1.96.0 clippy --manifest-path "$manifest" --offline --locked --test native_pen --no-deps -- -D warnings
```

The staging tool checks the loader, regenerates the 264-entry inputs, adds a separate target in the disposable tree and reports the identity of all 273 entries. The staging folder, copied loader and build artifacts must stay private. The model files are read at run time. There is no bundled loader, sample data, weight file, training command or automatic download.

## Input and operation contracts

All three models are HCSNPD01 files of 10,664 bytes. They have the same first 8,704 bytes and three distinct 1,960-byte readouts. PEN_MODEL is the parent. PEN_CHILD and PEN_LARGE are two independently supplied variants of that parent. PEN_EXAMPLES is the 500-byte HCPRAW01 eight-row fixture. This check compares the recovered outputs with direct loading on the same host. It does not score task quality.

The receiver opens a single local store again for every release. Each release is a new development registry generation, even for the last reuse of parent content. The model and environment descriptors are verified together. The two F32 tensors use a fixed header and shape. Each of the eleven members has one chunk. Every needed member uses a loopback listener. There is no public peer discovery.

| Operation | Content | New member downloads | Content bytes |
| --- | --- | ---: | ---: |
| 1 | Parent | 11 | 10,959 |
| 2 | First readout | 2 | 2,072 |
| 3 | Second readout | 2 | 2,072 |
| 12 | Same second readout in an independent empty store | 11 | 10,959 |
| 4 | Republish parent | 0 | 0 |

Check for one passed test, five PEN_WIRE and five PEN_REPLAY records, and one REVOCATION record with count 4 and generation 5. A download count of zero still involves registry and verification work. Application tx and rx exclude lower-layer overhead. For each replay, bare hashes eight concatenated records of a class byte, little-endian spike count (u16) and ten little-endian binary32 scores. Five PEN_TAIL lines give the policy digest and the hash of the 80 calibrated f64 scores in little-endian order. PEN_QUERIES accounts for three admissions, two registry reads per member and four final checks. The independent read must match operation 3. Operation 4 must match operation 1.

All four artifact IDs share the same dataset. The final step reuses the original authorized withdrawal and restart checks against the persisted records. This verifies local status readback. It does not erase cached files, prove distributed availability or grant production authority.

## In-flight selections

All four releases use a single process-local selector. Each model is constructed from the recovered sealed body and readout. The external harness checks the registry generation, predecessor, model and environment before the selector receives a value. An independent cold read is a control and is never installed.

At a switch the harness pauses a real inference after four rows and runs a complete eight-row inference on the newly installed generation. It resumes the old batch after the new one finishes. Four SELECT_NEW records and three SELECT_HELD records must match the corresponding direct-load bytes, including the calibrated scores. Each combined record appends ten little-endian f64 values to the 43-byte raw result, for 984 bytes over eight rows. A fourth batch is paused during local closure. A new request is denied, the paused output is suppressed, and the harness waits for the readers to leave before submitting the durable withdrawal. It checks local closure again after the registry is reopened. A fresh registry reader checks the persisted state before and after withdrawal. External admission remains a separate requirement.

The selector is for immutable in-memory payloads, a single ordered publisher and pure scoring callbacks. Do not put external effects in the callback. A failed registry transaction leaves the local gate closed. It cannot retract a result whose release decision already preceded closure. A receiver would need separate delivery and acknowledgement semantics. The reader limit bounds simultaneously admitted calls. It does not bound preloading memory, outputs retained by a caller or deallocation time.

### Invariants and evidence

The mutex orders installation, admission, output decision, closure and reader departure. Before the first install there is no active entry. Each successful install advances the generation by exactly one and replaces the active pointer without writing to any prior payload. A reader increments the count and clones exactly one pointer in a single critical section. All scoring uses that same immutable payload until the guard releases it. No switch changes the reserved generation. The guard decrements the count once. Closure is terminal, so a later admission or output decision observes the closed flag. After closure the count cannot increase. A true drain result means the count reached zero. No progress guarantee is made for a callback that does not return.

Run these checks from this folder on a disposable machine with the pinned toolchain.

```sh
set -eu
umask 077
scratch=$(mktemp -d)
for level in 0 3
do
    rustc +1.96.0 --edition=2024 --test -C "opt-level=$level" -D warnings selection_tests.rs -o "$scratch/check$level"
    "$scratch/check$level" --test-threads=3
done
python3 -ISBO selection_model.py
```

The separate Python model counts interleavings of a five-event writer and three named readers with three events each. Rejected requests carry two padding events for a fixed schedule space. With two permits the exact count is 14! / (5! × 6³) = 3,363,360 schedules. Counts in the output are event multiplicities, not observed traffic proportions. The model checks capacity, generation range, terminal drainage and one outcome per request. It abstracts away mutex implementation, payload lifetime details, scheduling fairness, I/O and timeouts. The finite enumeration and the Rust tests provide separate evidence. Neither establishes a formal refinement from the compiled program to the model.

## Fresh-process readback

The native integration command runs a child case in a fresh copy of the test executable. It runs after the fourth publication and again after closing the withdrawal service, before retrying. A pipe supplies 264 bytes comprising public fixture verification settings and a signed anchor. The parent compares both decoded objects against the originals. The child starts with a cleared environment plus the registry directory. It receives no model paths, training samples or private signing material from the parent.

The child uses the original existing-registry reader and checks the current receipt against the supplied anchor. It reads the states of the four predetermined artifact IDs. The parent checks both the process status and the expected counts. The PROCESS_CHECK records must report four eligible and zero revoked at generation four, then zero eligible and four revoked at generation five. The parent explicitly invokes the otherwise ignored child case.

Both readers use the same host and filesystem. This private test pipe is specific to the development fixture. Distributed storage, independent trust and production authorization remain outside this experiment.

## Local calibration sources

Use the two reviewed Rust files in tools/hcsn/pen_native_readout_20261228 of the local Hepta calibration revision 581b8c1dbc8d009fbebefb61403438c3ec002f81. The staging command checks both files by SHA-256. Supply the absolute folder path via PEN_POLICY_SOURCE. The files stay in the private projection. The original loader and the withdrawal service retain the versions from the earlier setup instructions.

The extra member is a model configuration file named zzz-tail.htc. It contains the fixed HTC1 version and options, followed by the complete model digest. It travels through the ordinary member path. The receiver reads it from the sealed bundle after reconstructing the raw model. The loaded model and its matching policy share the same reader generation. A separately coded direct-load calculation uses descending rank order and piecewise clipping to check all output bytes. The fixed transformation preserves the raw winner. These are development fixtures. Independent approval of the policy and predictive benefit are outside this test.

Adding this member raises the per-release registry query count from 27 to 29, including full cache hits. The original 10-member control remains available in the parent revision. This separate-file design trades one additional changed member for explicit binding to the entire model.
