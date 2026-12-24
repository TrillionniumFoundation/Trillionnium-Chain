# Actual selected public V2/V3 raw client-write comparison

Both original client_write functions from 30b7b5c5 were retained byte-exact.
The separately selected M04 library was actually built and linked. The
actual selected adapter (not a prototype) and both original functions
passed the nine local socket tests. A separate trace of each real blocked
send confirms zero-progress interruption and retry: V2, V3 and selected all
produce an interrupted send and EINTR signal-return observation. The first
trace attempt correctly refused qualification because a signal interrupted
after positive progress; the subsequent stable saturated-window fixture
produced the actual no-progress interruption without changing runtime code.

Uncapped raw delivery above 2 MiB, exact deadline/empty/error priority,
nonblocking partial peer readback, EAGAIN/EPIPE, no SIGPIPE, and actual
HIA zero-progress-to-PUBLIC_EOF mapping were observed. Natural closed
TCP peer returns EPIPE; a zero-byte nonempty send is tested at the HIA
observation boundary rather than manufactured as a natural OS event.
The same actual native archive bytes remain selected, with source bindings
expanded to both public client callers and qualification sources.

This is M04 runtime evidence with exact actual Node adapter source;
not a full ordinary Node runtime, TLS, nonblocking server lifecycle,
whole-chain, retirement or production qualification. Raw trace records
and receipts are retained externally, with only hashes/counts here.
