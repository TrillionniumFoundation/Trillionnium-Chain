# Source-bound path primitive archive

The selfhost archive contains seven HIA programs and five syscall transports,
in fixed order: readlink step/transport, raw getcwd step/transport,
effective-access step/transport, the pure canonicalize suffix decision,
the canonicalize state machine, generic cwd step/transport, and the private
generic cwd directory iterator step/transport. Each object must equal the
independently exercised leaf's pinned bytes. The archive contains fifteen
public entries and five private HIA step symbols.

The generic cwd syscall transport exposes nine fixed calls and has three
PC32 references to local pathname constants; it makes no HIA call. The private
iterator transport retains one HIA PLT32 call and is consumed by the same
node_getcwd_fallback Rust bridge. There is no node_getcwd_entries Rust module.

This component publishes no C oracle or Rust implementation of path decisions.
The C suffix and pinned glibc generic cwd oracles are retained solely as
validation sources. Existing Node initialization, directory synchronization,
database and owner metadata archives remain separate.

## Build and source binding

static_build.py requires the pinned native compiler, each leaf source, the
existing static-build utilities, and the complete supplied caller source set.
It emits one deterministic twelve-member archive, a hexadecimal encoding, a
manifest and a Rust binding. It verifies the public/private symbol inventory,
the seven HIA call relocations, the three local pathname relocations, every
archive member's byte readback, and unchanged source/compiler/native-tool
identities. All original eight object pins and call checks remain in force.

build_node_path_primitives.rs uses the existing closed-path and bounded-read
helpers. It checks the generated binding, every captured source, and both
archive representations before staging. It rechecks sources, manifest and
encoding after staging and emits one Cargo static-link directive. The archive
shim and its build_node_init_io caller retain their exact predecessor bytes.

The new module is selected only by the existing hia-node-init-io-native
feature together with node_init_io_hia. Selecting the feature without the
source-qualified build configuration retains the original compile error.
Default module exports remain unselected.

## Integration ordering

Install the three generated node_path_primitives metadata files before the
first complete source census or Cargo build, because Rust include! resolves
the binding at build-script compilation time. The combined owner and path
integration still has fifteen generated metadata files. The full census
captures the seven leaf directories, this builder directory and every Rust
build/source input while excluding those fifteen generated files from
self-referential source binding.

Rebuild all predecessor source-bound archives against the final same source
tree. An isolated fixture archive is not eligible as a production binding.
The combined native member count is forty-seven: twenty-nine initialization,
two directory-sync, two database metadata, two owner metadata and twelve path
members. The future actual-parent pipeline must execute the original native,
Node and Worker qualifications and publication gates.

## Scope

Raw getcwd exposes syscall 79 semantics, including a NUL-inclusive count.
The separate fixed-buffer generic cwd backend owns glibc-compatible parent
traversal in HIA, returns ERANGE when its caller's span is short, and leaves
capacity growth to the resolver. It preserves raw pathname bytes, descriptor
ownership, errno precedence and cleanup order without changing process cwd.

The canonicalize state machine owns component scanning, link expansion,
three-buffer growth and errno order. Its explicit generic cwd callback composes
with node_getcwd_fallback::getcwd_fallback; the ordinary Node caller chooses
that pair through its existing ordinary-mode selector. The private iterator
preserves dot records for the outer HIA's rewind/error semantics.

The source inventory includes the separately qualified ordinary caller and
the tested fallback. An archive/Cargo fixture proves their build interface;
it does not establish full Node or Worker qualification or a published parent.
