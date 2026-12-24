# Borrowed TCP_NODELAY setup (standalone)

Original Node ingress source at 231b894dd400b9af36d91995f0051f07fb228567
has four ordinary TCP_NODELAY call sites: admission negotiation initial and
reconnect, conditional accepted stream setup, and direct request setup.
The original fifth call is a test. All five exact contexts are retained
without altering their surrounding owner call ordering. The pinned Rust
1.95.0 standard library uses setsockopt(IPPROTO_TCP,TCP_NODELAY,c_int),
passes exactly sizeof(c_int) and uses cvt (not cvt_r); the original
set_nodelay, generic setsockopt and Unix cvt source fragments are retained.
verify_original.py binds the original Git ingress bytes and three exact
stdlib source identities and fragments.

The HIA f0 input is four LEu64 fields: phase (0 request or 1 result),
Boolean flag (0/1), complete raw syscall result (as bits), reserved zero.
Input extent is exactly 32. Output capacity must be at least 56 bytes.
Output has seven LEu64 fields:
action, semantic syscall identifier or errno, level, option, value,
option length, reserved. Phase 0 requires zero raw result and emits
[1,54,6,1,flag,4,0]. Phase 1 maps natural nonnegative C-int results to
[2,0,0,0,0,0,0], Linux raw -4095..-1 to [3,errno,0,0,0,0,0].
Other results and malformed geometry refuse atomically; input precedes
capacity in the existing explicit check order. Only the 56-byte output
prefix changes; scratch and suffix remain intact. No retry, including EINTR.

Linux x86-64 and experimental AArch64 shims validate the exact request
shape and use a stack c_int, with native syscall ordinals 54 and 208
respectively. They act on a borrowed FD and return the complete signed
raw result; they do not create, connect, close, duplicate or transfer
ownership of any socket and do not retry or map errors. The standalone
Rust adapter checks the exact emitted action and reconstructs the
original std-compatible raw error.

The standalone differential fixture observes original Rust TcpStream
API and HIA-selected interface on actual IPv4 and IPv6 loopback,
including cloned descriptor-description option sharing, preserved flags,
timeouts and addresses, close of one cloned FD, remaining clone data and
EOF behavior, and exact EBADF on genuinely closed descriptors. Real
regular file ENOTSOCK, UDP ENOPROTOOPT and Unix-domain socket error
diagnostics are compared to the same underlying libc setsockopt/cvt
behavior. The raw diagnostic controls do not construct invalid typed
TcpStream owners. An independent guarded corpus covers all 4095 natural
errno values for both flags, C-int boundaries, malformed phase and
geometry, unchanged input/scratch/suffix, and external ABI guard refusal.

The AArch64 experiment is QEMU Linux-user on x86-64, not native physical
ARM qualification. Real kernel interruption of TCP_NODELAY is not
induced; returned EINTR behavior is an independent transition control.
No ordinary Node consumer, TLS, production feature/default, native
archive producer, registry activation or retirement is implemented here.
