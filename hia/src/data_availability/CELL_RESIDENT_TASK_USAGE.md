# Resident task usage

CRU1 ports the original resident working-set accounting for one or two
already validated model/environment closure views. References are charged
per closure before walking its chunk rows. Payload and unique chunks are
charged once per live immutable allocation across the entire task, even
when referenced by different files or closures. A byte limit or overflow
returns 11; an earlier reference limit returns 10.

The private carrier is CRU1, little-endian u64 maximum references and bytes,
then two u8 closure row counts, then their contiguous rows in existing
closure/file/chunk order. The first count is positive, the second zero
means no second closure, and the total is at most 128. Each row is an
opaque alias byte (1–128) and a positive little-endian u64 byte length.
The original owner derives equal aliases from equal live allocations:
caller-supplied aliases do not become storage identity or authority.
An occupied alias has the same owned extent on every reference. Raw
pointers and chunk contents never enter the frame.

Success writes four little-endian u64 values: unique payload bytes, total
references, unique chunks, and closure count. Minimum output/scratch are
32/128 bytes; status 102 means short capacity and 256 malformed shape.
The scratch table stores only temporary alias occupancy. Failed calls
leave output unchanged; suffixes outside the 32/128 prefixes stay unchanged.

Qualification observes the unchanged original accounting inside a disposable
source-bound Cargo compilation. In the actual original subsequent-task
test, two owners reopen their original SQLite choices after Adopt/Defer,
admit the known resident working sets, and run the original guarded
consumers over different actual bytes. The alternate requested candidate
still cannot invoke the defer owner's callback. Original real deduplication
and budget-refusal test cases also compare to both pinned native images.
The bounded HIA comparison does not move scheduling, cancellation, cache
preparation, SQLite ownership, inference, independent evaluation, or FinalUse.
