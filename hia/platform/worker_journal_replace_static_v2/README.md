# Static whole-CAS replacement v2

`build.py` packages the actual [replacement v2](../worker_journal_replace_v2/README.md)
owner, writer, encoder and digest objects. Only declared internal symbol and
section names change. Every section property, symbol offset, instruction byte,
constant and relocation is checked across that namespace change. Public v2 ABI
names remain intact; `_start` and the private writer start receive unique names.

The `wjr2_*` and `.wjr2_*` namespace coexists with the private-v6 and ingress-v3
static owners. The lock and writer share their exact File image and writable
cache; the raw reader retains its separate File image and cache. Writer constants
and initial entropy state have distinct named sections. No File/cache domain is
silently merged with a different component.

The library API is `build(output) -> (archive_path, manifest)`, `sources()`, and
`inspect_consumer(binary, native_dir, expected_needed=..., expected_runpaths=())`.
The manifest records the actual object/member identities, public and internal
globals, unresolved platform imports, archive, linker script, source interval,
and measured counts. Archive extraction and repeat construction must reproduce
every member and the complete deterministic archive.

The final PIE inspector independently relocates all complete native text, resolves
each platform branch through its real GNU/LLD PLT/GOT relocation, checks every
constant and initial writable-state byte, and proves both exact embedded-image
layouts with their RX/RW mappings. It checks the final dependency/search-path
profile, eager binding, GNU RELRO and non-executable stack. Native owner symbols
must stay outside the dynamic symbol table.

```sh
python3 -B -m hia.platform.worker_journal_replace_static_v2.qualify --output /tmp/replace-static-v2-evidence
```

This gate builds fresh native products and the unchanged locked Rust comparator,
retains all original whole-CAS functional/capacity comparisons, and compiles four
ordinary C11/C++17 static PIE callers with actual UTF-8 failure ownership checks.
It does not substitute an inspection receipt for ordinary Worker execution,
activate production, retire Rust, or claim that libc and the entire executable
are statically linked.
