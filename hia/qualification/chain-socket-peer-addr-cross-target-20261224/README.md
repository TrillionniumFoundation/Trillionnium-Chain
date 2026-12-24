# Standalone borrowed peer-address cross-target execution

This bounded experiment additionally executes the already retained exact
peer-address HIA source on Linux x86-64 and under AArch64 QEMU user mode.
It is not a physical ARM result, nor a stock compiler, selected Chain
consumer, whole Node or production qualification. No production pin or
existing source was changed.

The AArch64 transport explicitly maps semantic action 52 to Linux syscall
205; actual compiler C assertions bind the native syscall and LP64 sockaddr
and socklen layouts. The raw borrowed descriptor and guarded address and
length buffers remain under the original Rust fixture's ownership. No
retry or ownership change is introduced. A direct adversarial action 205
at the semantic boundary causes SIGTRAP before any getpeername.

The exact peer-address Core and original Rust fixtures were not changed.
Both experimental targets ran all six original differential tests,
including IPv4/IPv6, both endpoints, clone/drop/half-close, real descriptor
and socket faults, unsupported family, guarded returned storage and
socklen, and independent address and all-errno controls. Separate syscall
traces each show four real getpeername calls in two descriptor pairs, all
successful. QEMU traces omit decoded sockaddr and returned length;
the original Rust harness independently verifies exact typed addresses
and canaries. No real getpeername EINTR was induced; it is a synthetic
no-retry control only.

Each target also completed all 14,281 frozen guarded observation records
(5,369,656 bytes), byte-identical to the original stock Direct/E3 common
raw digest and to each other, plus four external ABI refusal controls and
readonly input. The archive retains one identical complete raw stream,
both exact HIA objects/IR/receipts, original test and replay ELFs,
external controls, compact logs, the normative source and both transport
and ABI-check objects. Private raw kernel traces are not included; their
hashes and scoped normalized results are retained. The previous
standalone report and archive hashes are explicitly bound.

Actual x64 and ARM source and stdlib inputs were checked against the
pinned upstream file inventory, Rust 1.95 target libraries, historical
Node caller and exact std fragments. This is a source-bound exploratory
LLVM profile, not authorization to change existing compiler gates.
