# Public raw client writes (development, separately selected M04 transport)

Two exact preexisting client_write functions in public_v2 and public_v3 at
30b7b5c5ef52f0721d93d7d4fc81be537d00e1c9 have identical source SHA-256
07c6af8e35f76c9580d469efbfb249d0de5262e93443fb830b5a0692c0d2e518.
Default Rust function bodies are retained unchanged. The existing explicit
hia-tcp-frame-native / TRNM_TCP_FRAME_PROFILE=selfhost profile selects
a raw, borrowed M04 write adapter using the already qualified HIA transfer
state machine. This adapter never adds a frame header or 2 MiB frame limit:
the public caller owns raw encoded bytes and its own limits. Empty data still
gets the final absolute Instant observation; an expired deadline wins before
any write. No server, cancellation, listener, connection owner, TLS, PQ
authentication, public admission or production change is included.

The actual selected Node mapping preserves PUBLIC_CLIENT_DEADLINE and
PUBLIC_EOF (zero progress), and the original boxed std::io::Error for raw OS
failures including EPIPE and EAGAIN. Kernel timeout errors are not relabeled.
A malformed native ABI is an explicit contract error, not a Rust fallback.
The selected adapter uses guarded disjoint FFI buffers and the same borrowed
descriptor; the HIA state owner requests each timeout/send/progress/final
observation. No close or socket ownership transfer.

qualify_public_client_write.py verifies original full Git file and function
bytes, current default bodies, and exact actual selected routing, builds the
actual selected M04 Cargo library, links a standalone harness to that library,
and compares both original Rust functions with the selected wrapper over
real localhost. It verifies >2 MiB uncapped raw delivery/reuse, empty/expired
ordering, actual EPIPE under default SIGPIPE disposition, partial nonblocking
send with peer byte readback, absolute slow deadline, and signal interruption
under the same deadline. strace verifies an actual interrupted send in
each original and selected route, with payload contents excluded. A nonempty
TCP send's natural closed peer is EPIPE, not zero; the actual linked HIA
zero-progress transition and exact PUBLIC_EOF mapper are tested separately,
along with malformed capacity/progress and setsockopt-vs-send EINTR handling.
Both default/selected paths contain unchanged public client guards, not a
new authority or consumer activation claim.

The selected M04 archive and source-bound manifest must be freshly emitted
after adding these source paths and all changed caller/build inputs.
The M15 dual publication must explicitly rebind all ordinary consumer and
tooling inputs when this independent slice joins the reviewed combined
candidate; old M15 qualification and other producer reports are not
relabelled. Node route tests are separate from the actual M04 result. No
whole Node, full-chain, retirement, production or TLS qualification is asserted.
