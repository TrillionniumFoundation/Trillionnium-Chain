# Ordinary Node borrowed TCP_NODELAY consumer (selected, Linux x86-64)

The explicit Cargo feature `hia-socket-nodelay-native` and
`TRNM_SOCKET_NODELAY_PROFILE=selfhost` are required together. The default
ordinary Node retains the original Rust standard-library call. The gate is
separate from TCP framing and FIONBIO and refuses unsupported host/target,
wrong or mismatched profiles, altered sources or archives without fallback.

All four original ordinary call sites retain their call order: initial
admission negotiation, reconnect, admitted accepted socket, and direct
request setup. Only the original set_nodelay(true) action is replaced when
selected. Public V2/V3 server, connect/accept ownership, authentication,
admission/resource policy, TLS, consensus, and production flags are untouched.

The selected safe typed borrowed TcpStream adapter validates the complete
native 32-byte input/56-byte output protocol, guarded input/scratch/suffix,
exact [1,54,6,1,boolean,4,0] request, and complete raw kernel result. A minimal
Linux x86-64 C-int setsockopt transport borrows the fd, performs one syscall,
does not retry (including EINTR), and does not open/close/duplicate/transfer
ownership. Natural errno maps to original raw OS errors. Malformed native
contract fails closed. The standalone qualified step and original source
identities remain unchanged; the ordinary archive is separately source-bound.

No ordinary AArch64 selection is enabled by standalone QEMU validation.
No production activation, full owner migration or full chain qualification
is asserted by this narrow selected profile.
