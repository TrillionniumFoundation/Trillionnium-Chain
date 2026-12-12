# Worker real-clock owner

The private GNU/Linux x86-64 owner calls `clock_gettime(CLOCK_REALTIME)` once,
then invokes the separately compiled genuine HIA
[epoch conversion](../../src/worker_agent/clock_millis.md). The complete
`main.rs::now_ms` body is preserved in an independently compiled Rust observer.
Runtime clock acquisition and ABI dispatch are explicitly reviewed platform
ISA; the HIA object constructor does not prove the syscall or libc boundary.

[worker_clock.h](worker_clock.h) specifies the 64-byte result and status.
Success carries the actual raw timespec and complete u128 milliseconds. The
owner uses no global mutable state. An OS error is returned as an explicit
nonzero status with its errno; it never publishes a successful zero timestamp.
The original Rust function panics on failed clock acquisition, so this private
refusal is an observational error boundary, **not panic/unwind equivalence**.
An integrating owner must retain that distinction.

The [platform ELF profile](elf_profile.py) preserves every pinned Hepta ELF
check and adds only `clock_gettime` and `__errno_location` to the reviewed import
set. The final product further requires exactly those two imports and the sole
declared public export. The genuine HIA object retains its own original profile.
Actual linked instruction bytes must equal the original separately compiled
conversion text, with only the public symbol name changed by the checked rename.

Qualification links a separately captured clock-observation library into normal
C11/C++17 clients and the Rust original observer. It supplies explicit normalized
timespecs at the actual clock ABI and counts calls. It computes no milliseconds.
Unselected clocks and real-clock observations forward to the real kernel. The
qualification library is not linked into the runtime product. Full signed-second
boundaries, decimal carries, millisecond truncation, pre-epoch values, errno
refusals, genuine native backends, live real time and ordinary callers are checked.

Clock errors are observed in the unmodified original body with `catch_unwind`
in the observer. Panic output is retained. This does not replace the original
body or justify a successful fallback. Complete source identities, build
receipts, actual requests/responses, original Rust/tool identities and failed
attempts remain distinct from full Worker and cross-target acceptance.

```sh
HIA_WORKER_CLOCK_EVIDENCE=/absolute/new/observations \
  python3 -B -m unittest -v hia.tests.test_worker_clock
```
