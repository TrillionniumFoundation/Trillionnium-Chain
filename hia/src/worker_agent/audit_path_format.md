# Worker audit output-format selection

`audit_path_format.hepta` migrates the active Worker's deterministic
[output-format classifier](../../../trillionnium/crates/trnm-worker-agent/src/audit_export_format.rs)
to HIA on the pinned Linux native profile. Input is the exact Unix
`OsStr` byte sequence for the path, not a C string or a normalized Unicode
path. `f0` uses the standard three-borrowed-buffer entry and returns
`0` for JSONL or `1` for Markdown. Both mutable spans stay untouched.

Interpret only the final Rust-style filename component, ignoring trailing
slashes and single-dot components; a terminal parent component has no
filename. The last dot of that filename starts the extension unless it is
also the first byte. Only the two exact ASCII case-insensitive extensions
`md` or `markdown` select Markdown. Invalid UTF-8 in the basename before
the suffix does not change a valid extension's classification. No paths
are opened; this is not a path-safety or filesystem normalization check.
The backward scan is bounded by the borrowed input length.

```sh
python3 -B -m unittest -v hia.tests.test_worker_audit_path_format
```

The fixture extracts the current Rust classification function unchanged,
compiles it with the pinned Rust compiler, and compares both stock HIA
backends against it on raw Unix path bytes and targeted edge cases.
The retained Rust CLI, export dispatch, index path and filesystem writes
remain unchanged; there is no fallback or package retirement claim.
