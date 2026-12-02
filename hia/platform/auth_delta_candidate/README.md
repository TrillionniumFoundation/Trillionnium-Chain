# Fixed Auth Delta candidate build

This opt-in packaging lane produces exactly two independently pinned HIA
pieces, ADF and DTR2, from each qualification stock backend. It checks the
source and composed closure, current clean Git tree, frozen Rust source tree,
exact final image bytes, x86-64 shared ELF layout and imports/exports,
and writes a source-bound receipt. No other image or symbol is selected.

```sh
python3 -B -m hia.platform.auth_delta_candidate.build build /tmp/new-private-auth-pair
python3 -B -m hia.platform.auth_delta_candidate.build verify /tmp/new-private-auth-pair
python3 -B -m hia.platform.auth_delta_candidate.check -v
```

Use the existing exact Hepta checkout and pinned Selfhost compiler
environment. The output directory must not exist before building. Build and
verify the same clean source checkout. These are link-testable artifacts;
the builder never loads them, does not build or run Rust Node, and grants no
SQLite/Node ownership, runtime activation or production authority. The
previous original signed-transaction qualification is identified separately
in the manifest; this package is not a rerun of that behavior.
