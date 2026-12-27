# Native Cargo profile alternative

The [first compiler-only plan](PLAN.md) stopped before either timing pair. The build system rejected its external compiler diagnostic, as required by the original SQLite I/O fence. Preserve the [rejection record](rejected.json). No rejected artifact may be linked or used to time a Node.

Use fresh independent targets and the original native Cargo toolchain for both new arms. There is one permitted difference, the built-in test-profile package option libsqlite3-sys.opt-level=2. The pinned crate's Rust bindings, its build script and the bundled C engine all fall within that package. This is a package measurement. Any attribution exclusively to C requires a separate experiment.

Require both original Cargo witness decisions to be positive. Require identical companion archives, including the layout witness, and the same exact SQLite version, source, reported compile options and threading configuration. Check that the archive member containing the SQLite object is the very same object included in the Rust rlib. Keep feature sets, assertions, overflow checks, directly linked profiles and all other packages fixed. Reject an incomplete or off-profile build before running a Node.

Retain all decisions from the first plan for the order, small sample, exact semantics, callback checks, strict memory criteria, process measurement, 5% combined owner or 3% child CPU gate, reversed 320-block comparison, deadlines and denominator. Retain both arms together on failed readback. Neither the rejected build nor the earlier Rust trial is a timing control.
