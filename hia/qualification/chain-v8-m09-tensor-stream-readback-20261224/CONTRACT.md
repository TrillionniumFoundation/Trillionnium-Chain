# M09 standalone tensor stream digest readback

The original private Rust tensor layout source remains unchanged and owns all
contract binding, roster and range verification, real Read+Seek, deadlines,
EOF, cache/resident ownership, cold loader and admission.  The new leaf
only hashes the same synthetic bytes in a caller-held, test-only state.  Its
64 GiB declared-size ceiling is the original Cell limit; each nonempty
update is bounded to 64 KiB.  The full 64 GiB input was not read: the ceiling
was tested at initialization.  A valid >4 MiB two-tensor fixture and an
altered same-length fixture were passed to the actual original layout
observer in its isolated, pinned Rust build.  Native Direct and Selfhost
machines returned the exact successful digest; the original rejection
remains authoritative.

The timing comparison uses the same synthetic payload, 67 exact update
windows, same Cursor seek/read/EOF/deadline controls, actual locked
sha2 0.10.9 default+asm and in-process native ABI.  It includes native state,
tag/frame copying and per-update checks and uses 15 rotated-order repetitions,
but excludes full original layout/owner work and compiler or process-launch
overhead.  The native implementations are much slower than the Rust digest
reference.  This is not an ordinary/default caller or a performance pass.
No duplicate production observer or replacement is authorized by this leaf.

Reproduce the original-reference test via
`python -m unittest -v hia.tests.test_da_cell_tensor_stream_readback`
and the timing harness via
`python -m hia.tests.benchmark_da_cell_tensor_stream`
using the pinned upstream HIA compiler and Rust toolchain.  The public
observation records synthetic hashes and numeric timings only; no raw
payload, private host details, original evidence, or runtime credentials.
