# Isolated coordinate-authentication execution contract

Frozen source: cell_c4_coordinate_merkle_reference_v1.py, 14008 bytes, SHA256 abae3f36282420e1e25983f6e0b15ac5f9b54b88c60f545b848fb9ec80eea420.

The source has been written and parsed as Python syntax only. It has not yet been executed. Execution awaits the parent review of these exact bytes.

The one planned run uses Python isolated mode and disables bytecode output. Its output directory must be absent. The process enforces 10 CPU seconds, 20 wall seconds, 128 MiB address space and 2 MiB per output file; inherited tighter limits remain tighter. No resource ceiling is raised after failure. No network, model, finite-field codec, production source or node is used.

For each g in {1,2,4096}, six independent arbitrary 32-coordinate columns are created. Their leaves have an acyclic pre-root fixture context; full 63-digest trees are constructed and stored. For each of six fixed selectors, five helpers provide the prescribed 16 coordinates and the cached canonical frontier. All 90 root reconstructions must pass. Each proof then has exactly one finite changed-leaf control and one changed-context control, giving 90 expected rejections of each kind.

Tree construction reads all six arbitrary columns and is counted separately. Proof production uses a selected-coordinate code-path guard and the complete cached digest trees. That guard is not a security sandbox or physical disk measurement. Verification uses recursively derived positions, while production derives the frontier bottom up. The root is trusted fixture input; authorization of a real manifest is outside the experiment.

The requested 12096 bytes describe the serialized 6×63×32 digest bytes, excluding Python containers, fixtures, manifest copies and files. Summary CPU/RSS concern the full reference process and do not constitute per-phase throughput. The program records the source before and after, complete case identities, payload/proof digests, all three counts, resource ceilings and explicit false qualifications. Full payloads are reproducible from fixed source; they are not model weights.

The result is only finite authentication of arbitrary original coordinates. It cannot establish C4 encoding correctness, MDS recovery, authorization provenance, collision resistance, quantum security, network performance, ordinary Cell repair, DA, FinalUse or production qualification. The separate original codec experiment and this reference retain distinct identities.

Planned command, after independent review:

python3 -I -B cell_c4_coordinate_merkle_reference_v1.py --output execution-r1 --expected-source-sha256 abae3f36282420e1e25983f6e0b15ac5f9b54b88c60f545b848fb9ec80eea420

A controller must retain original stdout, stderr, exit status and source identities. A result file alone does not override a nonzero or unknown process termination.
