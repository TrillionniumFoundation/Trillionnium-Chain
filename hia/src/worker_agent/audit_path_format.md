# Ordinary Worker audit path format

The existing import-free HIA program audit_path_format.hepta now supplies the
actual detect_audit_export_format decision under the explicit ordinary Worker
decisions profile. Its original Rust body remains the default and independently
retained test oracle.

The complete raw Unix path is borrowed with its usize extent. HIA reproduces
Path::extension and ASCII-insensitive md/markdown matching, including repeated
separators, trailing dot components, leading-dot names, invalid UTF-8 before a
valid extension, and lexical NUL bytes. No filesystem operation or new path
length limit is introduced. A nonmatching or absent extension returns JSONL.

The production boundary matches the pinned Selfhost contract exactly:
f0(readbuf, mutbuf, mutbuf) returns u32. A Core result outside 0/1 is an
explicit contract error, as is a changed sentinel in either unused mutable
buffer. No native error is repaired by an original Rust fallback. The direct
backend uses a different checked byte wrapper with a packed status; that
wrapper is not the ABI of the production Selfhost object. The independent
mock fixture tests 2 valid results, 4 invalid u32 values and 4 buffer mutations;
its 10 calls test the Rust boundary and do not execute HIA.

Only the existing export-format decision changes. The caller still reads and
converts the journal, creates its output File, selects the format, writes the
complete output and then publishes the existing index files in the same order.
The selected ordinary executable must contain the complete unchanged HIA code.
The previous 29 archive objects retain their exact bytes; the classifier is the
thirtieth object.

## Verification

The original two-backend lexical differential remains
hia.tests.test_worker_audit_path_format. Three selected ordinary Worker tests
cover raw Unix byte cases, paths beyond one MiB, and actual export/index files.
The unchanged historical reader is frozen as the thirteenth-parent capsule.
A strict additional inverse removes only the declared routing, retained-body
rename and new tests, then recovers the exact prior 154511-byte audit module
and the original 21031-byte oracle. The prior 91 source guards retain their
complete original test bodies and nested fixture boundaries.

Run from the repository with the pinned HIA and Rust environment:

    bash scripts/project-preflight.sh
    python3 -B -m unittest hia.tests.test_worker_audit_path_format_original -v
    python3 -B -m unittest hia.tests.test_worker_audit_path_format -v

Complete ordinary Worker qualification uses the existing
hia.platform.worker_decisions.qualify entry after source-bound publication.
Source controls, native lexical execution and whole Worker execution remain
separate observations. Package retirement, whole-node integration, cross-target
activation and original service-budget qualification remain open.
