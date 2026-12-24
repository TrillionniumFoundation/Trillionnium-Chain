# Standalone experimental native TCP frame boundary

Source reference: Trillionnium-Chain feature/chain-hia-native at
4e6de45cde63be5df266388683c2470d046eb5bd.

The exact original functions and existing slow partial read test are retained as
source snapshots. The qualification program requires the exact original ingress
file SHA-256 and independently extracts both snapshots from it. The original
functions execute without editing their bodies; the harness defines only the
local Result and ensure interface against which they compile.

* HIA owns frame length validity (1 through 2,097,152), progression,
  timeout conversion (seconds saturation and microsecond truncation/minimum),
  raw errno handling, interrupted I/O retry, EOF, and final deadline outcome.
* The input contains eight little-endian 64-bit fields: operation (0 length,
  1 start, 2 clock, 3 setsockopt result, 4 data I/O result, 5 final clock),
  remaining amount, signed raw result as bits, seconds, nanoseconds,
  final-check boolean, mode (0 read/1 write), and reserved zero.
* Output is four LE 64-bit fields: action, argument one, argument two,
  reserved zero. The action IDs are 1 clock, 2 read timeout, 3 recv,
  4 advance(count), 5 done, 6 EOF, 7 deadline, 8 errno, 9 frame limit,
  10 valid length, 11 final clock, 12 write timeout, 13 send.
* Linux x86-64 syscall transport invokes setsockopt (read or write timeout),
  recvfrom without flags, or sendto with MSG_NOSIGNAL. It never opens,
  closes, duplicates, reconnects or transfers ownership of the borrowed socket.
  The Rust harness holds the TcpStream and safe slices, performs the opaque
  original Rust Instant clock observation, allocates the frame and encodes or
  decodes its four-byte big-endian prefix. No raw errno or policy retry occurs
  in that transport; HIA requests every action. Rust rejects inconsistent ABI
  results rather than supplying a second implementation.
* Read prefix and body each get a final deadline observation as the original
  does; write prefix does not, body does. The deadline remains the original
  absolute monotonic Instant, not a new timeout budget. Every retry checks
  remaining time again. Kernel timeout errors, including EAGAIN, are retained
  instead of being reclassified as FRAME_DEADLINE.
* Ten Linux localhost tests per backend include exact original slow-partial
  fixture unchanged against both implementations, true EINTR using a delivered
  test-process signal, real partial read/write, write limit ordering, frame EOF,
  max frame and descriptor reuse, blocking raw EAGAIN, EPIPE under default
  SIGPIPE disposition, and malformed transition geometry. No service is
  contacted or externally exposed. Signals apply only to the serial tests.

Qualification: use the existing pinned HIA_TOOLCHAIN_ROOT and explicit exact
native compiler and Rust 1.95.0; run qualify.py with fresh --out outside the
checkout, --compiler and --rustc paths. Direct and selfhost artifacts are
generated independently; either failure refuses qualification. No fallback.

This package is standalone only. No ordinary ingress consumer, Cargo feature,
publication/archive producer, release selection, production activation, Node
integration, retirement, other operating system, or whole-chain completion is
asserted. The harness error enum is a test shim, not a production error API.
The proof establishes interface/ordering parity under the tested natural and
boundary cases, not identical nanosecond scheduling or latency. The remaining
production bridge must retain original boxed io::Error and exact FRAME strings,
use a namespaced static symbol and private guarded input/output buffers, bind
exact source/toolchain/archive identity, and preserve the original disabled-
production and default Rust profile. No shared registry entry is activated by
this isolated candidate.
