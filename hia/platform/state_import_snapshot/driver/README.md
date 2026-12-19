# SQLite snapshot mechanical driver

These seven sources were initially delivered as a source-only draft; the driver
was not assembled, linked or executed during that authoring pass. Current build
and runtime results are established by the independent source-bound receipts
described in the [snapshot component](../README.md). A copy of these sources
alone makes no runtime comparison or physical qualification claim.

The implementation follows the existing TaskKernel mechanical object/emitter
structure: review readable assembly, preserve its actual assembled object,
compile a HIA object emitter with the pinned compiler, retain its actual output,
and require byte-for-byte equality before linking that emitted object.
Python is confined to source generation, build capture and byte comparison.

## Runtime boundary

The driver owns one production provider context, three separate fixed 1 MiB
buffers (SQL state, SQL work, provider response), a separate row arena, a separate
row output mapping, and captured immutable inputs. The provider must be the
existing native HIA provider and native witness linked to pinned SQLite 3.54.1.
The old project C provider is an independent oracle and cannot enter this link.

The only private step signatures are:

~~~c
uint32_t trnm_snapshot_coordinator_step(
    const unsigned char *input, uint64_t input_len,
    unsigned char *sql_state, uint64_t state_len,
    unsigned char *sql_work, uint64_t work_len);

uint32_t trnm_snapshot_rows_step(
    const unsigned char *input, uint64_t input_len,
    unsigned char *row_output, uint64_t output_capacity,
    unsigned char *row_arena, uint64_t arena_capacity);
~~~

The existing provider returns uint64_t. HIA returns uint32_t; dispatch compares
eax, never an unspecified upper half of rax.

Every database operation, SQL string, path decision, row command, transfer
ticket, hash, row count, metadata check, seal and result span is chosen by HIA.
The carrier neither constructs an SVP command nor inspects a row business status.

The public request extent is at most 640 bytes: the original 128-byte expected
digest prefix plus the existing 512-byte checked-path bound. Ready queries are
24 bytes and close input is empty. The driver checks only this maximum before
locking or allocating; it leaves the owner unchanged on that mechanical refusal.
HIA still validates exact grammar, state, path and business conditions. This
request bound adds no row, value or output limit.

## Exact private continuation layout

The SQLite request layout is unchanged: operation at SQL state +8, request length
at +16, request bytes at +256. Both scan buffers remain exactly 1 MiB.

| SQL state offset | Owner |
| ---: | --- |
| 900000 | HIA coordinator mode |
| 900008 | Hidden HIA row handle |
| 900016 | Native row transfer ticket |
| 900024 | Received bytes |
| 900032 | Declared value bytes |
| 900040 | Row count |
| 900048 | Internal row command length |
| 900056 | Saved SQL continuation status |
| 900064 | HIA coordinator action |
| 900072 | Published source: 0 SQL state, 1 row output |
| 900080 | Published byte offset |
| 900088 | Published byte length |
| 900096 | Last actual row reply sequence |
| 900104 | Expected chunk receive count |
| 900112 | HIA seal verification flag |
| 900120 | Requested row index |
| 900256 | Internal SVP command bytes, without the outer 8-byte pipe prefix |

The driver reads only the request span, internal row command span and final
publication descriptor. The other coordinator fields are opaque to it.

| Native return | Mechanical action |
| ---: | --- |
| 198 | Call the unchanged provider with the exact declared request; pass its actual response back |
| 199 | Copy the exact row command to a distinct private input and call the exact row image |
| 201 | Clear provider-response scratch, call actual provider_reset, return its actual resource count as 8 LE bytes |
| 0 | Bounds-check the HIA publication descriptor and return an independent owned copy |
| 100 | Permanent HIA refusal; reset provider, erase private bytes and return no result |
| Other | Mechanical failure; permanently invalidate, reset and erase |

A native row return of 1 uses the existing response length at arena +96. It must
be at least 64 and fit the real row-output mapping. The complete unmodified frame
is then the next coordinator input. Native row returns 2 and 3 request heap and
output growth at arena +80 and +88 respectively. Only that mapping is grown, and
only the same captured row call is retried. The already consumed SQL step and
provider operation are never repeated.

A row return of 4 follows its distinct existing close ABI. Its arena is already
zero, so the driver never reads a response length from that arena. It first
clears the fixed provider-response buffer, copies the actual 64-byte close frame
into it, erases the entire row-output mapping, clears the captured row input, and
delivers that preserved frame to HIA. The coordinator then chooses reset and
publishes a fresh SQL-state close response. It cannot use source 1 to republish
the erased close frame.

A row return of 6 is a fatal invariant failure. It does not become an accepted
row or a fabricated domain response.

## Ownership and cleanup

The row arena starts at 65,536 bytes and row output at 4,096 bytes. Both are
separate anonymous read/write mappings. Growth doubles with checked carry/sign,
uses the existing mremap(MREMAP_MAYMOVE) model, and preserves offset-based arena
ownership. Newly extended anonymous pages are zero-filled by the kernel.
A failed growth returns a physical failure and cleans the private owner.

The successful result is an independent malloc allocation with a private
eight-byte length prefix. result_free erases the prefix and payload before free.
Results may outlive the context. Large row replies are copied directly from row
output to this result; they are not staged through either 1 MiB SQL buffer.

The caller exclusively borrows a live context for each operation. It must not
invoke or free the same context concurrently, modify input during capture, alias
writable result slots, or destroy an object while borrowing its bytes. These are
the same ordinary private FFI obligations as the existing Task owner.

The driver serializes provider access with the real enter/leave functions. A
terminal refusal, unknown dispatch, provider sentinel or allocation failure
publishes no pointer, resets retained foreign resources, zeroes SQL buffers and
row mappings, releases both captured inputs, and permanently invalidates the
context. A permanently invalidated context cannot execute HIA again.

The free function asks a live coordinator to close with empty input. Empty close
is defined as idempotent by the coordinator. The driver frees any returned owned
result and then physically destroys the provider and all private allocations.
This void destructor is not a successful-close certificate. Call invoke with an
empty input and inspect the HIA response when observable close success matters.

Provider lifecycle was checked by static inspection of the existing source-bound
native object. free(NULL) returns directly. enter/leave call pthread lock/unlock
at provider +8 and return their actual int. reset does not acquire a second lock:
it finalizes retained statements first, then closes databases/descriptors and
returns the count removed. The driver calls reset only with a complete live
provider context; constructor cleanup uses the documented null-safe free.

## Build integration for the component author

The files are ready for normal compilation after source review. No build command
was executed while creating this draft.

1. Capture these seven source files together with the coordinator, row closure,
   shared includes, provider receipt and all normal compiler binding inputs.
2. Use the existing SourceBuild interface and pinned compiler. Initialize its
   pinned builder and assembly checker, then call build_driver.compile_driver.
3. The helper assembles adapter_linux_x64.S using the exact compiler recorded in
   the qualified provider build. It removes only verified empty assembler
   data/bss/comment sections and records the actual original object.
4. The pure driver_emitter source generator creates a HIA emitter. Every emitted
   object byte is explicit in the generated source. The standard 128-function,
   8,192-operation and per-function limits remain unchanged.
5. The build-time HIA emitter's actual output must exactly equal the reviewed
   assembly object. The helper also checks exact imports, exports, hidden symbols
   and ordinary call relocations. No snapshot driver code is executed by it.
6. Compile the two independently source-bound HIA images as ELF objects and rename
   their f0 symbols to trnm_snapshot_coordinator_step and trnm_snapshot_rows_step.
   Link those objects, the actual HIA-emitted driver object, the typed public
   owner and exactly one qualified provider.so.
7. Hide the four mechanical driver symbols and both raw HIA entries. The supplied
   assembly already marks them STV_HIDDEN. Merge driver_private.map into the
   typed public export map, which must enumerate only the intended public API.

The enclosing build must preserve the actual provider link, source-before/
source-after fence, exact public exports and the actual compiler/emitter streams.
The helper is a component build record, not a replacement for those gates.

## Status

Implemented as source text: private ABI, native mechanical carrier, exact
dispatch/growth/cleanup behavior, independent result ownership, pure HIA emitter
source generator, and source-fenced build helper.

Pending: normal assembly/Core/native compilation, final typed wrapper/export
integration, runtime behavior comparison, and all unchanged required gates.
No denied control was attempted, no gate was weakened, and no historical PASS
is imported as evidence for this new component.

