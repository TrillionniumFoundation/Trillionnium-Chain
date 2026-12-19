# Clock-dependent Ack append

The native private entry composes actual GNU/Linux clock acquisition, genuine
HIA u128 time conversion, genuine HIA AckRecord serialization, and the unchanged
native ordinary journal append owner. It retains the original active
`main.rs::append_ack` ordering: time, record serialization, then journal effects.
The caller's timestamp fields are ignored and replaced only in a private copy.
Caller record bytes remain unchanged. Time conversion and JSON policy are HIA;
allocation, native calls and lifetime are explicitly reviewed platform ISA.

[worker_journal_ack_append.h](worker_journal_ack_append.h) describes the borrowed
path, complete WJACKR01 packet and 160-byte result. All supplied spans must be
live, valid and disjoint. The result contains twenty little-endian u64 words:

| Words | Meaning |
| --- | --- |
| 0 | WJAAO01 followed by NUL |
| 1 | Phase: 0 private framing, 1 clock, 2 encode, 3 append |
| 2 | Complete JSON byte length, without LF |
| 3 | HIA encoding status |
| 4–11 | Complete [clock result](../worker_clock/worker_clock.h) |
| 12–19 | Complete original [append result](../worker_journal_append/worker_journal_append.h) |

Initial pointer/extent refusals preserve the result. A private packet shorter
than its header is rejected before clock acquisition. Other private-record
admission occurs inside the actual HIA encoder after the clock. Invalid private
packets are outside the original typed argument domain and are tested separately.
Encoding allocates a checked worst-case output span and performs complete HIA
measurement/emission. No journal cap is imposed before ordinary append admission:
malformed history, record count and filesystem errors keep their original order.

The unchanged original panics if clock acquisition fails. The private native
entry returns its explicit nonzero clock error before allocation or filesystem
effects. Qualification records original panics separately from native errors,
checks no file effects in either case, and checks successful recovery. It does
not classify the outcomes as equal or close panic/unwind equivalence. Allocation
panic, process-level unwinding, independent loader, other targets and Worker/Node
activation also remain separate obligations.

The build checks complete instruction bytes from the admitted append owner and
three genuine HIA objects. Its platform ELF profile permits exactly the two
clock imports and the sole declared public function. The observer library is
linked only into qualification clients; it supplies timespecs at the actual
clock ABI and computes no milliseconds or operation result. Real-clock mode
forwards to the kernel. No observer is linked into the runtime product.

Shared linking uses a separately constructed projection of the original append
platform object. Only its `normal_linux_x64.inc` executable entry/transport is
omitted. The original standalone owner remains unchanged. The projection keeps
the exact 2,681-byte transaction prefix, all 16 resolved relocations, the retained
symbols and the complete embedded reader. A distinct `WJASIMG1` HIA constructor
actually emits this fixed object, with complete caller-buffer refusal checks.
The build then independently resolves and reads back every retained instruction
byte in the final shared object. The excluded 527-byte executable suffix is not
part of the Ack transaction and its startup import is not added to the shared
ELF profile. Platform ISA construction remains distinct from HIA business logic.

The seven-method suite compares the complete unchanged Rust `append_ack`,
`now_ms`, `append_json_line` and ordinary journal functions. It includes 117
ordinary option/time/string requests, four C11/C++17 public clients, full
64 MiB boundaries, malformed/count-limited history, original filesystem errors,
lock deadlines, explicit clock faults, private framing and live real time.
Before/after full file bytes, requests, replies, tool and dependency identities
are retained. Actual test receipts determine qualification; construction alone
does not establish semantic success.

For fixed-time comparisons, the observer captures the real operation's clock
call count immediately after `append_ack`. A second unchanged `now_ms` call and
observational serialization expose the expected size afterward; they cannot
perform or alter the append. Their additional clock call is excluded from the
already captured operation count. The complete Rust driver remains source-bound.

```sh
HIA_WORKER_JOURNAL_ACK_APPEND_EVIDENCE=/absolute/new/observations \
  python3 -B -m unittest -v hia.tests.test_worker_journal_ack_append
```

## Static archive and ordinary executable callers

[static_build.py](static_build.py) freshly executes the existing native build,
then packages its six exact objects with deterministic GNU `ar`. The archive
contains the Ack adapter, admitted shared append projection, append HIA policy,
Ack HIA encoder, clock adapter, and HIA time converter. The aggregate unresolved
imports are exactly `clock_gettime` and `__errno_location`. The ordinary
standalone append transport and its startup import are not included.

The producer reads back every archive member and repeats archive creation to
check identical bytes. Four C11/C++17 callers at O0/O2 link that archive with the
existing reader section script. Their final PIE files are checked for all six
complete text sections after their actual relocations, including the original
2,681-byte append prefix and all 16 retained relocations. The complete embedded
reader, 49,152-byte RX extent, adjoining 4,096-byte RW cache, segment permissions,
GNU RELRO, immediate import binding and non-executable stack are checked in each
actual executable.

[static_consumer.c](static_consumer.c) uses the real clock and ordinary owned
files. It checks complete output bytes for absent, empty and populated options,
full task IDs, string escaping and Unicode; validates caller-input and result
canaries; observes lock release after success and malformed-history refusal;
and retains the files. No clock observer or native shared library is linked into
these executable callers.

```sh
bash scripts/project-preflight.sh
python3 -B -m hia.platform.worker_journal_ack_append.static_build \
  --output /absolute/new/ack-static-consumers
```

The output includes `libtrnm_worker_ack_append_hia.a`, the exact linker script,
hex storage, a current-source manifest, complete command streams and final ELF
readback observations. This finite packaging gate does not substitute for the
complete original Rust suite, connect the Worker caller, or establish Rust
panic/unwind and diagnostic-type equivalence. The concrete remaining caller
boundary is described in [rust_boundary_requirements.md](rust_boundary_requirements.md).
