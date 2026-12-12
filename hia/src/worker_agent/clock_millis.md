# Worker epoch-to-millisecond conversion

This genuine HIA kernel implements the value part of the active Worker
`main.rs::now_ms` on GNU/Linux x86-64. Its input is one successful normalized
`CLOCK_REALTIME` timespec: signed 64-bit seconds and nanoseconds in
`0..999999999`. Negative epoch values produce zero. Nonnegative values produce
the exact unsigned 128-bit `seconds * 1000 + nanoseconds / 1000000`.

The six-scalar `f0(readbuf, mutbuf, mutbuf) -> u32` ABI accepts exactly 16 input
bytes, little-endian seconds and nanoseconds. Success writes 16 little-endian
bytes containing the full u128 result. The output suffix, all input bytes and
the complete unused scratch span are unchanged. All spans are valid, ordinary,
disjoint caller-owned buffers. There is no runtime allocation or imported helper.

| Status | Meaning |
| --- | --- |
| 0 | Complete timestamp published |
| 100 | Input does not contain exactly one 16-byte timespec |
| 101 | Output capacity below 16 bytes |
| 102 | Nanoseconds are negative or at least one billion |

Input framing precedes nanosecond admission, then output admission. Every
refusal leaves output and scratch unchanged. Normalized timespec admission is
a private precondition; invalid kernel timespecs are outside the original
operating-system contract. There is no small-seconds restriction or floating
point conversion. Two 32-bit limbs and explicit carries retain every bit of
the multiplication and addition, including values above u64 milliseconds.

Time acquisition, the operating-system ABI, genuine HIA linking and explicit
OS-error handling are described by the [clock owner](../../platform/worker_clock/README.md).
The original returns zero for a time before the epoch. Failure to acquire the
clock is an original Rust panic, and is not equivalent to that successful zero.
This component does not establish panic/unwind, cross-target or Worker retirement.
