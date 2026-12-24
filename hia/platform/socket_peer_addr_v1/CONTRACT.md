# Borrowed TCP peer address (standalone Linux x86-64)

Original ordinary Node ingress at
231b894dd400b9af36d91995f0051f07fb228567, line 1127, obtains the current
TCP peer address before reconnecting under the existing absolute
deadline. This candidate does not alter that original connect,
deadline, retry, authentication, or caller ownership.

Pinned Rust 1.95 TcpStream peer_addr delegates to sockname, which zeroes
a 128-byte sockaddr_storage, supplies a native 32-bit socklen_t,
performs one getpeername, applies cvt (not cvt_r), and converts the valid
C address. The original Node caller and exact eight Rust fragments are
retained with original full-file SHA-256 identity and re-extraction
verifier. The Linux ABI static assertions bind actual structure sizes,
alignment, offsets, families, and syscall ordinal.

## HIA transition

Input is exactly 160 bytes: four LEu64 fields (phase 0=request,
1=result; raw signed syscall result as bits; returned socklen; reserved
zero) followed by 128 captured native sockaddr storage bytes.
Output capacity must be at least 64 bytes. HIA requests
[1,52,128,4,0,0,0,0] after a phase-0 zero-result/zero-length input.
Phase 1 maps raw -4095..-1 to [3,errno,0,0,0,0,0,0] **before** examining
the address or returned length. No retry, including EINTR. C-int
nonnegative results enter address conversion; larger raw/bad ranges,
malformed phase/reserved geometry and invalid known-family short
lengths are atomic contract refusals.

The successful output is:
- IPv4 [2,4,port,address_octets_as_LEu32,0,0,0,0].
- IPv6 [2,6,port,first_8_octets_as_LEu64,last_8_as_LEu64,flowinfo,scope_id,0].
- Unsupported family [4,0,0,0,0,0,0,0].

Port is decoded from big-endian network bytes. IP octets retain byte
order. Flowinfo and scope_id are decoded from native little-endian
fields exactly as the pinned Rust conversion uses them, with no
additional network-order conversion. Known-family minimum lengths are
16/28, bounded by actual 128-byte backing. Short known-family input is
outside original unsafe C address validity and is refused without
imitating a panic. Unknown families are InvalidInput for raw diagnostic
tests; the ordinary typed TCP domain is IPv4/IPv6, and no unsupported
family is claimed to be valid typed TcpStream. Raw unsupported-family
diagnostics preserve kind and message, not the private std const_error
object's inner representation.

The minimal assembly transport checks the exact semantic syscall 52,
receives the borrowed descriptor and independently guarded storage/
socklen pointers, and executes exactly one getpeername, no retry,
descriptor opening/closing/duplication, or address interpretation.
The Rust standalone harness verifies the complete requested and
returned action and constructs SocketAddr from HIA-decoded fields,
retaining raw OS errno. It compares original typed std peer_addr on
owned real sockets; invalid-FD and non-TCP tests use raw libc fixture
diagnostics without constructing invalid typed owners.

Actual native tests cover IPv4/IPv6 both ends, original typed equality,
clone lifetime, half-close and surviving data, closed FD EBADF, listening
and unconnected sockets ENOTCONN, regular file ENOTSOCK, and connected
Unix-domain unsupported family. Actual guarded raw storage and socklen
canaries, independent address byte-order/flowinfo/scope and all 4095
errno values are tested. A standalone deterministic replay compares
raw guarded outputs on stock Direct and E3; the four packed ABI pointer
guards run on Direct only, never on the private Selfhost contract.

No ordinary Node consumer, producer pin, production or TLS migration,
physical ARM, cross-target selection, or retirement is asserted.
