# Current consumer fixture repair, 2026-12-18

This evidence binds the existing V41 consumer route at source
`9677fd9e5ace9b533ae5e026f7563248e0e71157` and one explicit fixture repair.
The original push workflow [50274370711](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50274370711)
prepared the original graph, registry and compiler inputs in both jobs, then
stopped in the observation controls. Both original result records have an
empty context map: no current consumer suite ran in that observation.

The two original GitHub artifact ZIPs were downloaded through the artifact API
and checked against their original SHA-256 and size. Their identity, command
stream identities and failure results are retained in
[verified-v41-original-failure.json](verified-v41-original-failure.json).
The complete ZIPs remain in the private recovery checkpoint. Earlier failed
observations are not replaced by this repair.

The Linux socket-control fixture now creates its private temporary directory
under `/tmp`, independently of the longer prepared compiler `TMPDIR`. The
production 107-byte path budget and every original test method remain unchanged.
[fixture-source-integrity.json](fixture-source-integrity.json) binds the exact
before/after source and confirms all 15 original test-method ASTs are unchanged.
It also retains the initially detected extra newline in the downloaded scratch
copy; the authoritative comparison uses the original Git blob.

[fixture-validation.json](fixture-validation.json) binds the actual commands,
intervals and raw stream hashes. The complete original 15-test suite passes
under ordinary TMPDIR and again under an actual TMPDIR longer than 100 bytes.
The corresponding original streams are [ordinary.stderr](ordinary.stderr) and
[long-tmpdir.stderr](long-tmpdir.stderr); both stdout files are empty.

This closes the observed fixture environment blocker. It does not qualify the
15 current feature/backend contexts, original full M12/Node suites, Worker,
Release, Witness, model integration, consensus safety or production activation.
Those require actual execution and original interval evidence on the published
current source. Historical fixed graph selectors retain their original refusal
semantics; no source pin is repurposed as historical runtime qualification.
