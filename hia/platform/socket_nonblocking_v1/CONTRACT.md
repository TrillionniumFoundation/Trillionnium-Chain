# Borrowed socket nonblocking setup (standalone Linux x86-64)

Source reference: ordinary Node ingress at 30b7b5c5ef52f0721d93d7d4fc81be537d00e1c9.
The two exact original call contexts are retained in ingress-callers-original.txt.
Listener nonblocking true follows original budget gates and precedes cloning;
accepted stream nonblocking false follows original connection metrics and
precedes optional nodelay. Neither surrounding call order nor owner is changed.
The pinned Rust 1.95.0 standard Linux socket implementation uses exactly one
ioctl(FIONBIO, int pointer), followed by cvt/map(drop). Its exact original source
is retained; the compiled original std TcpListener/TcpStream API runs as oracle.

The HIA source owns operation 16 (ioctl), request 0x5421 FIONBIO and integer
Boolean value, and maps every natural result to success or raw errno. There is
no retry (including a reported EINTR), fallback, descriptor opening, closing,
duplication, binding, connecting, listening or accepting. The assembly is a
minimal synchronous syscall transport using a stack c_int; it contains no
error or retry decisions. The standalone Rust harness checks disjoint ABI
input/output/scratch guards and the requested syscall frame, and supplies only
borrowed typed TcpListener/TcpStream file descriptors. Nonnegative raw results
represent successful C int return; Linux -4095..-1 are exact errno;
other results and malformed geometry refuse the native contract.

Actual IPv4 AND IPv6 localhost listener/accept and stream tests compare both
Rust and native sides: O_NONBLOCK alone changes, cloned descriptors share
description flags, FD flags/addresses/read+write timeouts/nodelay remain
unchanged, nonblocking read/accept return actual EAGAIN, blocking read resumes
on real peer data, and sockets remain usable after borrowing. Invalid fd
diagnostics use the same original libc ioctl/cvt implementation and exact
EBADF. Actual trace shows exactly one ioctl for each original and selected
true/false request, no extra ioctl/retry. The deterministic EINTR observation
test proves error mapping, not a naturally interrupted FIONBIO syscall.
C header static assertions bind syscall/request/flag values on Linux x86-64.

Qualification runs both direct machine and pinned E3 selfhost objects and
the actual Rust oracle; explicit --original-ingress is the exact Git source
file at the specified commit. It verifies that source digest and pinned
Rust std source before running. Trace logs and raw paths stay external.
Standalone only: no ordinary, public, PQ, TLS or production consumer is
selected, and no connect/bind/accept owner or authenticated resource budget
is changed. Any real integration requires its own guarded error adapter,
source-bound build artifact, actual full Node qualification and producer
rebind. No whole-chain, retirement or production claim.
