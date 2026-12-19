# Coordinate authentication research record

This directory presents one completed, bounded reference execution for authenticating arbitrary original-coordinate vectors under the six fixed C4 selectors. It contains the exact executed source bytes, the complete original result, the original execution contract, the final conditional layout discussion, and a complete public representation of all fifteen original archive members.

No model, C4 codec, network node or production repair path was executed in this reference. It does not establish that the six arbitrary columns form a legal codeword.

## Observed execution

The original process exited with code 0 and empty stderr. Its fixed source was unchanged before and after execution. All 90 valid proofs reconstructed their expected fixture roots; 90 fixed changed-leaf controls and 90 fixed changed-context controls were rejected. The original limits remained 10 CPU seconds, 20 wall seconds, 128 MiB address space and 2 MiB per file.

The complete result is retained inside the public archive as execution-r1/result.json: 102820 bytes, SHA256 387639b18725dca4be6cae6a997cc0e3ec3c9b5dd9eef2289bce65caa874f6a2. Its 90 rows, timing fields, read/hash counts and false qualification flags are original bytes. No replacement scores, roots or observations were generated during publication preparation.

The [complete result page](RESULTS_ZH.md) explains the denominators. The measured work interval ends before result serialization and excludes earlier process startup; cumulative process CPU has a different interval. Neither is network throughput or full production latency.

## Files and source identity

- [Fixed reference source](cell_c4_coordinate_merkle_reference_v1.py): exact 14008-byte executed source, SHA256 abae3f36282420e1e25983f6e0b15ac5f9b54b88c60f545b848fb9ec80eea420.
- [Original execution contract](EXECUTION_CONTRACT.md): exact historical pre-execution text. Its statement that execution was pending describes that earlier point, not the current result.
- [Final layout v3](AUTHENTICATION_LAYOUT_V3_ZH.md): the separately versioned 15556-byte conditional discussion, SHA256 33640c3c31f479d933a206d440f39dd9aff4361bfece6fb49a7595cade2c2153. The original 8756-byte v1 remains unchanged inside the archive.
- [Public record archive](original-records-public.tar.xz), [member representation manifest](REPRESENTATION_MANIFEST.json) and [source bindings](SOURCE_MANIFEST.json): all fifteen original members remain mapped one-to-one.
- [Independent original-record review](original-independent-review.json) and [root readback](root-readback-review.json): presentations of the original read-only reviews. Their internal execution label is normalized as declared in SOURCE_MANIFEST.json; no result or qualification field is changed.
- [Layout v3 text review](layout-v3-text-review.json): conditional 16 KiB mapping and execution-scope review without a new reference run.

The original private archive is 28840 bytes, SHA256 3394eb2fdc561a2b93157ec2d1dc0d0d44f01c825faa11bd3d791a11c542a2fd. It is retained separately. This public archive is a distinct artifact, with its own hash in SOURCE_MANIFEST.json.

## Complete public representation

Twelve original archive members are byte-identical. Three peripheral members have only declared substitutions: the exact operator working-directory prefix, the concrete interpreter path, and the internal execution label. The representation manifest records each original and public path, byte count, SHA256 and rule count. Private marker values are identified by their hashes rather than repeated in the public explanation.

The transformed members are command-intent.json, command-terminal.json and MEMBER_MANIFEST.json. The original member roster only changes its opaque execution label; the hashes stored inside that roster continue to identify original private bytes. Use REPRESENTATION_MANIFEST.json for the presented member hashes. No member is dropped. The public archive adds that representation manifest as member sixteen.

The rewritten command paths are presentation placeholders and were not executed. The interpreter binary hash still identifies the original interpreter; it does not describe a new binary at the placeholder path. Both copies of the Python reference, its source approval, the execution contract, stdout/stderr, the complete result, the historical design and the original arithmetic review remain exact bytes.

The two separate readback JSON files use the same declared execution-label normalization and retain dual hashes. This preparation only compared existing bytes, assembled the public archive and verified its readback. It did not import or run the reference, add local controls, execute a codec or rerun a model.

## Conditions still required

Each helper's proof has 16, 8, 4, 2, 1 or 16 auxiliary hashes, depending on the selector. Five helpers use 2560, 1280, 640, 320, 160 or 2560 proof bytes. Full digest caching costs 12096 bytes for six 63-node trees, before container, manifest or persistent-storage overhead. Initial construction reads all 192g arbitrary data bytes; that preparation is separate from the later selected-coordinate reads.

The 37.01171875% example at g=4096 is conditional byte arithmetic. Additional manifest, authorization, framing, retry and recovery bytes remain E; the conservative positive-wire condition is E<194048 bytes. The g=1 and g=2 cases do not demonstrate whole-protocol savings.

The final layout also distinguishes existing BEP52 16 KiB leaves from the new coordinate tree. Under its stated aligned contiguous g=4096 mapping, sending entire existing leaves to authenticate bit0, bit1 or parity subsets requires 32g bytes per helper, or 160g across five helpers. The 80g claim does not transfer to that mapping. This is a conditional layout calculation, not a new network measurement.

Legal C4 admission, authorized manifest roots, timely independent helpers, complete Cell reconstruction, strong-hash checks, CAS publication and readback, physical I/O, WAN, long-term data availability and ordinary Hepta FinalUse remain separate obligations. Production, WAN, DA and FinalUse qualifications remain false. The original thirteen open obligations and eighteen unknown parameters are not closed by this evidence.

See the [development plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md). Publication does not modify the default protocol, codec, runtime profile or deployed node.
