# Standalone borrowed socket fixed timeout (Linux x86-64 LP64)

This owner is separate from the selected absolute M04 framed transfer deadline.
It targets Rust 1.95.0's original Unix `Socket::set_timeout` used by both
`TcpStream::set_read_timeout` and `set_write_timeout`. Exact std fragments
and original ordinary ingress fixed-5-second call contexts are retained.
No ordinary consumer, feature, registry activation, default change or
production authority is introduced.

The HIA entry input is seven little-endian u64 fields:
phase (0 request or 1 result), kind (0 read, 1 write), present (0/1),
Duration seconds, canonical subsecond nanoseconds, complete raw kernel
result bits, reserved zero. Input geometry exactly56; output capacity at
least64. Absent duration requires zero sec/nanos, present nanos <=999999999.
Phase0 requires raw result zero. For present zero duration it emits
[4,0,0,0,0,0,0,0] (original invalid input, no syscall); phase1 for this
no-syscall case refuses. For valid None it emits zero timeval. For Some
nonzero seconds clamp to signed 64-bit time_t::MAX, nanoseconds truncate
to microseconds as original Rust, and only an all-zero nonzero timeval
is promoted to one microsecond. Request emits
[1,54,1,20-or-21,seconds,microseconds,16,0] (Linux setsockopt,
SOL_SOCKET, SO_RCVTIMEO or SO_SNDTIMEO, LP64 timeval).
Phase1 maps nonnegative C-int results to [2,0,0,0,0,0,0,0] and natural
kernel -4095..-1 raw errno to [3,errno,0,0,0,0,0,0]. Malformed inputs or
geometry refuse atomically; scratch and output suffix remain unchanged.

Minimal x86-64 borrowed-fd syscall transport validates request shape,
stores signed timeval fields in live stack memory, invokes one setsockopt,
returns complete signed raw result and never opens/closes/duplicates/retries
or transfers a descriptor. No retry on EINTR; returned errno mapping is
checked separately, not an induced kernel interruption. The typed adapter retains the exact original static invalid-input error
representation for zero duration: after HIA emits the no-call decision,
the original typed Rust zero branch materializes its private static error
(before touching the borrowed descriptor). The typed differential checks
kind, raw errno, display, Debug, get_ref/into_inner and the trace proves
no timeout syscall for this case. No valid duration or kernel error uses
this retained branch, and there is no native syscall fallback. Other
kernel failures use the original raw OS errno mapping.

Actual original std and selected HIA fixtures use IPv4/IPv6 loopback,
read/write timeout kind independence, cloned descriptor option sharing,
real kernel getter rounding, None/zero/submicro/overflow, addresses,
nonblocking/descriptor flags, data and ownership. Raw fault diagnostics
use valid borrowed regular file or known invalid fd only, not invalid
typed TcpStream ownership. Real bounded read expiry and subsequent data
preserve original semantics. Guarded transition checks cover the full
errno domain and malformed inputs/geometry, a trace checks exact
original/HIA setsockopt calls and zero-duration no-call refusal.
Standalone Linux x86-64 direct and selfhost are distinct actual lanes;
no ARM or ordinary Node qualification claimed.
