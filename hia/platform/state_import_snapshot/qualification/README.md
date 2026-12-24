# Qualification-only held-WAL observation

These files are not part of the production library. The private test library
links the exact captured coordinator, rows and mechanical public-driver object
from a fresh production build. Its only additional object wraps the unresolved
`trnm_task_provider` call using the linker's `--wrap` facility. One exact native
production SQLite provider still performs every operation.

The wrapper saves the original six arguments, invokes a void observer, calls
the actual provider once, saves its actual u64 return, invokes the observer
again, and returns that same value. The observer cannot return a replacement
provider result. It receives a response pointer only when the actual required
length is readable within the original output capacity and is not a bridge
sentinel. The original return and capacity are recorded independently.

The observer records actual request/response bytes. It recognizes the exact
captured SQL text and waits only at the first row PREPARE after the native
reader's real BEGIN and metadata query have completed. A separate process then
runs the unchanged original Rust `advance` operation against that database.
On the successful path its actual commit releases the reader. A failure path
also releases the waiter for cleanup and records FAIL. The test compares every
retained native row and metadata byte with the original predecessor export and
then opens a new native owner and compares it with the committed successor.

This is ordinary concurrency observation with a test-only scheduling point.
It adds no production pause entry, caller-provided provider response, syscall
fault injection, tracing or accepted-result flag. A timeout or callback error
is a failed observation. The callback and waiter have bounded lifetimes, and
the worker runs in a separate process under an outer deadline.
The worker starts in its own new session. If its deadline expires, the parent
cleans only that owned process group, including an in-flight original Rust
child, within a three-second cleanup budget. Actual partial streams, leader
exit status and whether the owned group is absent are recorded. An incomplete
cleanup cannot produce a passing observation.

The observer library has a different identity from the production library and
one explicit extra setter export. Its receipt binds the identical three native
business/carrier object inputs and the actual provider, and identifies the new
qualification-only wrapper separately. A successful held-WAL result qualifies
only that concurrency control. Full physical, node and Rust retirement gates
remain false; the unchanged row-stream strict gate is still required.
