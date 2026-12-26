# Ordinary Node borrowed TCP frame composition

This candidate connects the exact 4fa93f305488edd3adb7192d3d4683c93f53e6af ingress
functions to the retained tcp_frame_io_v1 HIA state machine. The original HIA
step bytes are reused. Its four-field action protocol, 2 MiB frame bound,
absolute Instant budget, timeout saturation, sub-microsecond minimum, raw
errno, EINTR, EOF and final-check decisions are unchanged.

The selected boundary borrows a TcpStream and safe byte slices. It does not
open, duplicate, close, reconnect, seek or take ownership of the descriptor.
The three assembly functions each issue one Linux x86-64 syscall only.
The step symbol is renamed in the object, and the three transport symbols
are separately namespaced. Rust retains the original Vec allocation, prefix
encoding and decoding and opaque Instant clock observations.

The unsafe calls live inside the existing explicit I/O boundary crate; the
Node crate retains forbid(unsafe_code). Its small adapter maps Deadline, Eof
and Limit through the original FRAME strings and passes the actual io::Error
directly into the original Node Error conversion. It never turns a kernel
timeout/EAGAIN into a FRAME_DEADLINE or into a string-only test error.

Feature hia-tcp-frame-io-native selects the boundary only when
TRNM_TCP_FRAME_IO_PROFILE=selfhost admits the exact native host/target,
source map, source modes, manifest and static archive. The default feature
list remains empty. Selecting the feature without its qualified profile
fails to compile; setting the profile without the feature is rejected.
No release or production activation is implied.

The generated binding is compiled by the Cargo build script. All three
tcp_frame_io metadata files must be built from the actual current source
map and installed before any Cargo/source-include census, including the
unselected Rust configuration. Existing archive guards and the actual full
Node/Worker qualification remain required. A fixture build is not a Git
parent admission or a replacement for those gates.

The sole production call-site edits are gated versions of read_exact_deadline,
read_frame_deadline and write_frame_deadline. The original function bodies,
5 second wrapper budgets, small protected-prefix admission limits and all
fallible callers retain their order. Authentication, request semantics,
challenge verification and cryptographic policy are unchanged.
research_targets = [].
