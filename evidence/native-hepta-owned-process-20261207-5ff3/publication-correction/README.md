# Publication completeness correction

The original manifests recorded actual files and their hashes, but ordinary
git add honored the repository's .log ignore rule. The Stage 4/5a/5b local
evidence trees therefore omitted respectively 15, 12 and 30 raw log files.
This was detected before remote publication by comparing every original
manifest entry against the actual Git tree.

All 57 files remained on the durable execution host. Every byte, length,
SHA256 and Git blob was verified against the original immutable manifest.
This correction explicitly stages only those missing paths plus this dated
publication record. No test, failure, command, source or prior receipt was
regenerated or rewritten. The original manifests are unchanged.

The included original-local-history.bundle preserves the six original local
source/evidence commits through 100022d8, with e3dced9803 as its prerequisite.
It intentionally predates this correction. Its SHA256 is
5320dbf4b2d7c5b1a1493e80df48320c74e20e5cf94c1c7519d189f3e8e98726;
its length is 209260 bytes. It does not claim the old evidence commits already
contained the logs added here.

Both durable-host and cloud normal Git pushes were refused because no GitHub
username was available with terminal prompts disabled. No credentials were
requested or changed. Publication therefore uses the existing GitHub connector.
Its create_commit operation does not expose original author/committer dates,
so remote commit IDs differ; exact local-to-remote tree mappings are recorded
separately after creation. Actual tested source commit IDs are preserved in
the original receipts and Git bundle, never relabeled as directly executed
remote commits.

The separately transcribed root review clarifies that a same-UID pre-exec JSON
record is not an independent attestation and cannot grant a fresh prediction
or any useful-work authority. Original kernel-process and measurement scope
limits remain in force.
