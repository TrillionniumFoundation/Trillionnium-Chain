# Worker shell-program lexical classification (candidate)

`shell_program_classification.hepta` implements the exact Linux
`Path::file_name` and ASCII-only interpreter-name rejection policy used by
the three current ordinary Worker Rust classifier bodies. The byte input is
the complete UTF-8 `&str` as used by the actual callers; the native verdict is
0 for allowed or 1 for forbidden. The output and scratch buffers are not
written. Path separators are lexical, trailing dot components and slashes
are ignored as under the Rust Unix path contract, and the exact eleven
existing forbidden names are matched without changing policy.

This is a candidate lexical kernel, not yet an ordinary selected Worker
consumer, syscall boundary, policy expansion, or cross-platform claim.
In particular the original Windows basename semantics are not claimed
by this Linux x86-64 qualification. The tests compile the actual three
retained Rust function bodies, verify their exact source hashes and check
both native compiler backends over known cases, randomized valid UTF-8
lexical paths, and exhaustive ASCII case variants of each rejected name.
No test executes a shell, no fallback masks native failures, and the
borrowed input and sentinel buffers must remain byte-for-byte unchanged.

Run the real pinned native differential:

    bash scripts/project-preflight.sh
    python3 -B -m unittest hia.tests.test_worker_shell_program -v

The next separate acceptance step is source-bound ordinary Worker archive
integration and strict original dispatcher/control tests. Global
`system-io`, `node-integration`, `cross-target`, `retirement`, and production
activation gates are unchanged.
