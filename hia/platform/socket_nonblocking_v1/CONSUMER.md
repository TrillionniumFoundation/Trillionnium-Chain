# Ordinary Node borrowed socket nonblocking consumer (selected, Linux x86-64)

The independently selected hia-socket-nonblocking-native Cargo feature and
TRNM_SOCKET_NONBLOCKING_PROFILE=selfhost environment profile enable only the
ordinary ingress listener's nonblocking-true setup and accepted socket's
nonblocking-false setup. Both default original Rust calls remain in the
ordinary helper bodies; the caller locations and surrounding gates, metrics,
clone and nodelay order stay unchanged. Public V2/V3 nonblocking server
lifecycles, PQ/TLS routes, authentication, resource budgets, connect/bind/listen
creation and accept ownership are not altered.

The selected safe Rust API borrows a typed TcpListener/TcpStream descriptor;
the HIA owner selects exactly one ioctl syscall/FIONBIO/int Boolean, and
translates the raw result to IO success or exact errno, including unretried
EINTR. The Rust bridge checks exact input/output/state extents, read-only
input and guard regions, and the allowed request before performing the
minimal syscall transport. Contract corruption returns InvalidData with a
fixed diagnostic, never default Rust fallback; no descriptor closes.

The separate namespaced static archive contains the exact previously
qualified E3 step object (before symbol rename) and one minimal ioctl
transport object. Its producer checks the actual original object SHA,
global symbols, exact archive member list and all caller/build/source hashes.
The build gate refuses feature without profile, profile without feature,
wrong explicit target and changed source/archive. The separate TCP payload
archive and its public write profile remain byte-identical; shared caller
and build inputs nevertheless require regenerating its source manifest.
This production consumer selection is x64 only: independent AArch64
standalone mapped-syscall QEMU evidence must not imply ARM Rust activation.

Actual M04 tests exercise real IPv4/IPv6 sockets, cloned descriptor flags,
read/write and address/timeouts, raw errno and malformed native results.
Ordinary Node route tests exercise the selected/default helper used at
the two original callsites. Whole Node runtime, other target activation,
production and retirement remain separate qualifications. Any combined
publication must rebind the complete final actual sources and M15 archive
dependencies; no prior receipt is relabeled.
