# Standalone borrowed socket nonblocking native re-execution

Exact original ordinary ingress callers at 30b7b5c5 and pinned Rust 1.95
Linux socket implementation are source-bound. Actual direct and selfhost
native artifacts each passed five localhost tests, including IPv4 and IPv6
listener/nonblocking accept, stream blocking/nonblocking read transitions,
borrowed clone flags, preserved address/timeout/TCP_NODELAY and exact EBADF.
Each actual trace confirms one FIONBIO syscall per original and native
Boolean request (four total, two true and two false), no retry. EINTR
mapping is a deterministic raw observation, not a claimed naturally
interrupted FIONBIO syscall.

The HIA guard and actual C ABI assertions verify the operation/request/value
and bounded response semantics. Raw traces and receipts retained externally;
hashes and counts only. No caller activation, connect/bind/accept ownership,
TLS or production/whole-chain qualification is asserted.
